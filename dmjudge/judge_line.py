"""빨간 선(판정선 위치)을 손으로 옮기기 (수정판에서 추가한 기능, 원본 DmJudge에는 없음)

튜토리얼 '확인' 화면과 설정 탭(화면·키)의 카드. 게임 화면에서 판정선 둘레만 크게 보여 주고, 버튼으로 0.5·1·5픽셀씩 옮긴다.
판정선이 또렷이 보인 마지막 화면을 붙들어 두므로, 곡을 틀었다가 돌아와서 맞춰도 된다.
판정선 그림의 가운데에 저절로 맞추지는 않는다: 노트 타격 이펙트는 기어와 상관없이 같은 높이(1440p에서 1005)에 나오는데
그림은 기어마다 다를 수 있음 (Boom!은 997). 그래서 기본값을 그대로 쓰고, 옮기는 것은 손으로만 한다.
cfg["judge_hand"]: 손으로 맞춘 값 (자동 맞추기가 덮어쓰지 않게), cfg["judge_base"]: 처음 옮기기 전의 값
"""
from __future__ import annotations

import tkinter as tk

import numpy as np

from .config import log_error
from .look import pal

ZOOM, VIEW_W, UP, DOWN = 3, 180, 62, 48          # 3배로 확대, 가로 180px, 기본 위치에서 위·아래로 보는 범위(px)


def moved(geom, jy):
    """판정선만 jy로 옮긴 영역 값 (추적 한계선은 원래와 같은 비율로 따라감)"""
    g = dict(geom)
    g["judge_y"] = round(float(jy), 2)
    g["occl_y"] = round(g["judge_y"] - (g["judge_y"] - g["top"]) * 0.17, 2)
    return g


def is_hand(cfg):
    """지금 영역이 손으로 맞춘 판정선인지"""
    g, h = cfg.get("geometry"), cfg.get("judge_hand")
    return bool(g and h is not None and abs(float(g["judge_y"]) - float(h)) < 0.05)


def line_ok(rec, cfg):
    """그 곡을 칠 때의 판정선이 지금과 같은지. 다른 위치로 잰 곡을 섞으면 영점 추천이 어긋남"""
    base, g = cfg.get("judge_base"), cfg.get("geometry")
    if base is None or not g:
        return True
    return abs(float(rec.get("jy") or base) - float(g["judge_y"])) < 0.3


def line_center(im, near=UP, reach=14):
    """잘라 낸 그림에서 판정선 가운데 줄 (없으면 None). 판정선이 보이는 화면인지 가릴 때만 씀"""
    c = _by_row(im, near, reach)
    if c is None:
        c = _by_vote(im, near, reach)
    return _by_mean(im, near, reach) if c is None else c


def _by_mean(im, near, reach):
    """밧줄·물결처럼 줄마다 무늬가 어긋나는 판정선: 가로로 평균 낸 밝기에서, 위아래가 뚜렷이 어두운 띠"""
    v = im.max(2).astype(np.float32).mean(1)
    a, b = max(0, near - reach), min(len(v), near + reach + 1)
    m = a + int(v[a:b].argmax())
    if v[m] < 80 or m in (a, b - 1):             # 가장 밝은 곳이 끝에 걸림 = 띠가 범위 밖 (아래 장식 등)
        return None
    s = e = m
    while s > 0 and v[s - 1] > v[m] * 0.5:
        s -= 1
    while e < len(v) - 1 and v[e + 1] > v[m] * 0.5:
        e += 1
    c = (s + e) / 2.0
    if not 6 <= e - s + 1 <= 45 or s < 4 or e > len(v) - 5 or abs(c - near) > reach:
        return None
    if v[max(0, s - 4):s].min() > v[m] * 0.45 or v[e + 1:e + 5].min() > v[m] * 0.45:
        return None
    return c


def _pick(on):
    """밝은 줄 묶음 중 판정선 하나 (시작, 끝+1). 얇은 줄 둘이면 속이 빈 테두리로 보고 합침, 얇은 줄이 더 많으면 None"""
    d = np.flatnonzero(np.diff(np.concatenate([[0], np.asarray(on, np.int8), [0]])))
    runs = list(zip(d[::2].tolist(), d[1::2].tolist()))
    if not runs:
        return None
    s, e = max(runs, key=lambda r: r[1] - r[0])
    if len(runs) > 1 and e - s <= 8:
        if len(runs) != 2 or abs((runs[0][1] - runs[0][0]) - (runs[1][1] - runs[1][0])) > 2:
            return None
        return runs[0][0], runs[1][1]
    return s, e


def _by_vote(im, near, reach, need=0.4):
    """판정선에 그림·무늬가 있거나 좌우로 색이 변할 때: 세로줄마다 밝은 띠의 위·아래 끝을 재고, 40% 넘는 줄이
    같은 자리(±1px)를 가리킬 때만 그 가운데. 그림이 가린 줄은 다른 답을 내므로 저절로 빠짐"""
    v = im.max(2).astype(np.float32)
    h, w = v.shape
    votes = []
    for x in range(0, w, 2):
        c = v[:, x]
        bg = float(min(np.median(c[:8]), np.median(c[-8:])))
        m = max(0, near - reach) + int(c[max(0, near - reach):near + reach + 1].argmax())
        if c[m] < 80 or c[m] - bg < 50:
            continue
        on = c > bg + (c[m] - bg) * 0.7
        p = _pick(on)
        if p and 3 <= p[1] - p[0] <= 45 and p[0] > 0 and p[1] < h:
            votes.append((p[0], p[1] - 1))
    if not votes:
        return None
    a = np.array(votes, np.float32)
    near_by = (np.abs(a[:, None] - a[None]).max(2) <= 1)
    k = int(near_by.sum(1).argmax())
    if near_by[k].sum() < need * len(range(0, w, 2)):
        return None
    c = float(np.median(a[near_by[k]].sum(1) / 2.0))
    return c if abs(c - near) <= reach else None


def _by_row(im, near, reach):
    """잘라 낸 그림에서 판정선 가운데 줄 (없으면 None). 색은 안 가림: 레인 폭 전체가 같은 색으로 밝고, 위아래보다 뚜렷이
    밝은 가로 띠. near: 있을 만한 줄, reach: 거기서 이만큼(px)까지만 봄"""
    a = im.astype(np.float32)
    med = np.median(a, 1)                                        # 줄마다 대표 색
    same = (np.abs(a - med[:, None]).max(2) < 40).mean(1)         # 그 색과 비슷한 칸의 비율
    v = med.max(1)
    lo, hi = max(0, near - reach), min(len(v), near + reach + 1)
    ok = same > 0.8
    if not ok[lo:hi].any():
        return None
    top = float(v[lo:hi][ok[lo:hi]].max())
    if top < 90 or top - min(np.median(v[:8]), np.median(v[-8:])) < 50:
        return None                                              # 어둡거나, 화면 전체가 밝은 것(메뉴 등)
    on = ok & (v > top * 0.8)
    p = _pick(on)
    if p is None:
        return None
    s, e = p
    c = (s + e - 1) / 2.0
    if not 3 <= e - s <= 45 or s == 0 or e == len(on) or abs(c - near) > reach:
        return None
    return c


def game_at(points):
    """화면의 이 점들에 보이는 창이 모두 게임인지 (다른 창이 덮고 있으면 False). 창 제목만 봄"""
    import ctypes
    from ctypes import wintypes as wt
    from .gamewin import TITLE
    u = ctypes.WinDLL("user32")
    u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [wt.POINT], wt.HWND
    u.GetAncestor.argtypes, u.GetAncestor.restype = [wt.HWND, wt.UINT], wt.HWND
    u.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    for x, y in points:
        h = u.WindowFromPoint(wt.POINT(int(x), int(y)))
        b = ctypes.create_unicode_buffer(256)
        if h:
            u.GetWindowTextW(u.GetAncestor(h, 2), b, 256)
        if b.value.strip() != TITLE:
            return False
    return True


def grab(x, y, w, h):
    """주 모니터의 한 부분을 BGR로 (GDI, 그 부분만 복사)"""
    import ctypes
    from ctypes import wintypes as wt
    u, g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    vp = ctypes.c_void_p
    u.GetDC.restype, u.GetDC.argtypes = vp, [vp]
    u.ReleaseDC.argtypes = [vp, vp]
    g.CreateCompatibleDC.restype, g.CreateCompatibleDC.argtypes = vp, [vp]
    g.CreateCompatibleBitmap.restype, g.CreateCompatibleBitmap.argtypes = vp, [vp, ctypes.c_int, ctypes.c_int]
    g.SelectObject.restype, g.SelectObject.argtypes = vp, [vp, vp]
    g.BitBlt.argtypes = [vp] + [ctypes.c_int] * 4 + [vp, ctypes.c_int, ctypes.c_int, wt.DWORD]
    g.GetDIBits.argtypes = [vp, vp, wt.UINT, wt.UINT, vp, vp, wt.UINT]
    g.DeleteObject.argtypes = g.DeleteDC.argtypes = [vp]
    head = np.array([40, w, -h, 1 | 32 << 16, 0, 0, 0, 0, 0, 0], np.int32)
    out = np.zeros((h, w, 4), np.uint8)
    sc = u.GetDC(None)
    dc = g.CreateCompatibleDC(sc)
    bm = g.CreateCompatibleBitmap(sc, w, h)
    old = g.SelectObject(dc, bm)
    try:
        g.BitBlt(dc, 0, 0, w, h, sc, x, y, 0x00CC0020)
        g.SelectObject(dc, old)
        g.GetDIBits(dc, bm, 0, h, out.ctypes.data, head.ctypes.data, 0)
    finally:
        g.DeleteObject(bm)
        g.DeleteDC(dc)
        u.ReleaseDC(None, sc)
    return out[:, :, :3].copy()


class LineCard:
    def __init__(self, tut):
        self.tut, self.cfg = tut, tut.cfg
        g = self.cfg["geometry"]
        self.jy = float(g["judge_y"])
        self.base = float(self.cfg.get("judge_base") or self.jy)
        self.im = None
        self.clear = False                       # 붙들어 둔 화면에 판정선이 또렷한지
        self.hold = False                        # [화면 멈추기]
        c = self.card = tut.card("빨간 선 직접 옮기기", "보통은 처음 위치 그대로 두면 돼요. 판정선 그림은 기어마다 높이가 조금 다를 수 있어서, 그림 가운데와 안 맞아도 괜찮아요.")
        self.pic = tk.Label(c, bg="#0f1116", fg=pal.DIM, bd=0, text="게임에서 곡을 틀면 여기에 판정선이 보여요")
        self.pic.pack(anchor="w", pady=(0, 6))
        from .ui import WrapFrame
        w = WrapFrame(c, bg=c["bg"])
        w.pack(fill="x")
        for t, d in (("▲ 5", -5), ("▲ 1", -1), ("▲ 0.5", -.5), ("▼ 0.5", .5), ("▼ 1", 1), ("▼ 5", 5)):
            w.add(tut.app._btn(w, t, lambda d=d: self.to(self.jy + d)), 0, 4)
        w.add(tut.app._btn(w, "처음 위치로", lambda: self.to(self.base), primary=True), 0, 4)
        self.btn_hold = tut.app._btn(w, "화면 멈추기", self.flip_hold)
        w.add(self.btn_hold, 0, 4)
        self.lbl = tut.text(c, "", 9)
        self.say()
        self.tick()

    def flip_hold(self):
        """자동으로 못 찾는 모양의 판정선: 보이는 순간에 멈춰 두고 손으로 맞춤"""
        self.hold = not self.hold
        self.btn_hold.configure(text="다시 보기" if self.hold else "화면 멈추기")
        if not self.hold:
            self.clear = False

    def y0(self):
        return int(self.base) - UP

    def tick(self):
        """0.4초마다 판정선 둘레만 봄 (치는 중에는 쉼)"""
        t = self.tut
        if t.step != "check" or not self.pic.winfo_exists():
            return
        self.sync()
        if not self.pic.winfo_viewable():        # 다른 탭을 보는 중
            t.later("line", 700, self.tick)
            return
        if not self.hold and not t.ses.in_song():
            try:
                g = self.cfg["geometry"]
                x0, x1 = int(g["x0"]), int(g["x1"])
                y0, k = self.y0(), (x1 - x0) // 10
                if game_at([(x, y) for x in (x0 + k, (x0 + x1) // 2, x1 - k) for y in (y0 + 2, y0 + UP + DOWN - 2)]):
                    self.see(grab(x0, y0, x1 - x0, UP + DOWN))
            except Exception:
                log_error("판정선 보기")
        t.later("line", 400, self.tick)

    def sync(self):
        """영역 보정이나 다른 화면의 같은 카드에서 판정선이 바뀌었으면 따라감 (여기서 옮겨 저장을 기다리는 중이면 그대로)"""
        jy = float(self.cfg["geometry"]["judge_y"])
        if "line_save" in self.tut.jobs or abs(jy - self.jy) < 0.01:
            return
        self.jy = jy
        self.base = float(self.cfg.get("judge_base") or jy)
        if abs(self.base - jy) > 40.0:           # 해상도가 바뀜
            self.base = jy
        self.im, self.clear = None, False
        self.say()

    def see(self, im):
        w = im.shape[1]
        y = line_center(im[:, int(w * .06):int(w * .94)])
        if y is None and self.clear:
            return                               # 판정선이 안 보이는 화면(곡 고르기 등): 또렷했던 화면을 그대로 둠
        if y is not None:
            self.clear = True
        self.im = im
        self.draw()

    def draw(self):
        if self.im is None:
            return
        import cv2
        w = self.im.shape[1]
        a = max(0, (w - VIEW_W) // 2)
        d = cv2.resize(self.im[:, a:a + VIEW_W], None, fx=ZOOM, fy=ZOOM, interpolation=cv2.INTER_NEAREST)
        y = int(round((self.jy - self.y0() + 0.5) * ZOOM))
        if 0 <= y < d.shape[0]:
            cv2.line(d, (0, y), (d.shape[1], y), (40, 40, 255), 1)
        d = np.ascontiguousarray(d[:, :, ::-1])
        self.ph = tk.PhotoImage(master=self.tut.app.root, data=b"P6 %d %d 255 " % (d.shape[1], d.shape[0]) + d.tobytes(), format="PPM")
        self.pic.configure(image=self.ph)

    def say(self, extra=""):
        d = self.jy - self.base
        t = "빨간 선: %.1f픽셀" % self.jy + (" (처음보다 %s로 %.1f)" % ("위" if d < 0 else "아래", abs(d)) if abs(d) >= .05 else " (처음 위치)")
        self.lbl.configure(text=t + extra)

    def to(self, jy):
        self.jy = round(min(max(float(jy), self.base - 40.0), self.base + 40.0), 2)
        self.draw()
        self.say()
        self.tut.later("line_save", 700, self.save)      # 여러 번 누르는 동안은 기다렸다가 한 번만 저장

    def save(self):
        t, g = self.tut, self.cfg["geometry"]
        if abs(float(g["judge_y"]) - self.jy) < 0.01:
            return
        if t.ses.in_song():                      # 캡처를 다시 켜면 치던 판의 앞부분이 빠짐
            self.say(" · 곡이 끝나면 저장해요")
            t.later("line_save", 1500, self.save)
            return
        self.cfg.setdefault("judge_base", self.base)
        self.cfg["judge_hand"] = self.jy
        t.ctrl.set_geometry(moved(g, self.jy), self.cfg.get("gear_pos"))
        t.ses.update_zero()
        self.say(" · 저장했어요. 다음 판부터 이 위치로 재요.")


class SetHost:
    """설정 탭에서 LineCard를 쓰기 위한 자리 (튜토리얼이 하던 일만 대신함)"""
    step = "check"

    def __init__(self, app, parent):
        self.app, self.cfg, self.ctrl, self.body = app, app.cfg, app.ctrl, tk.Frame(parent, bg=parent["bg"])
        self.body.pack(fill="x")
        self.jobs, self.line = {}, None
        self.start()

    @property
    def ses(self):
        return self.app.ses

    def start(self):
        """영역이 아직 없으면 생길 때까지 기다림"""
        if self.cfg.get("geometry"):
            self.line = LineCard(self)
        else:
            self.later("start", 1500, self.start)

    def card(self, *a, **k):
        return self.app._card(self.body, *a, **k)

    def text(self, p, t, size=10, fg=None, **k):
        w = self.app._para(p, t, size, fg=fg or pal.FG, **k)
        w.pack(fill="x", pady=1)
        return w

    def later(self, name, ms, f):
        j = self.jobs.pop(name, None)
        if j is not None:
            self.app.root.after_cancel(j)

        def run():
            self.jobs.pop(name, None)
            if self.body.winfo_exists():
                f()
        self.jobs[name] = self.app.root.after(ms, run)
