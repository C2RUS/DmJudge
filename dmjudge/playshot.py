"""영역 보정에 쓸 게임 화면 찍기 (수정판에서 추가한 기능, 원본 DmJudge에는 없음)

게임에서 빠져나오면 바로 일시정지되므로, 버튼을 누른 순간이 아니라 게임이 맨 앞에 있는 동안 화면을 계속 봐 두고
게임에서 빠져나온 뒤에 그중 기어가 보인 마지막 화면을 쓴다. 창 제목·위치와 화면만 봄.
"""
from __future__ import annotations

import tkinter as tk

import cv2

from .config import log_error
from .look import pal

EVERY = 250                                      # 화면을 보는 간격 (ms)


class Shot:
    """img: 화면 전체, rect: 게임 화면이 차지하는 곳(모르면 None), pos·geom: 알아본 기어 위치와 그 영역 (못 알아봤으면 None)"""

    def __init__(self, img, rect=None, pos=None, geom=None):
        self.img, self.rect, self.pos, self.geom = img, rect, pos, geom


def in_game():
    """지금 키보드를 받는 창이 게임인지"""
    import ctypes
    from .gamewin import TITLE
    u = ctypes.WinDLL("user32")
    u.GetForegroundWindow.restype = ctypes.c_void_p
    u.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    b = ctypes.create_unicode_buffer(256)
    u.GetWindowTextW(u.GetForegroundWindow(), b, 256)
    return b.value.strip() == TITLE


def _color_page(img, rect):
    from .calibrate import read_note_colors
    x0, y0, x1, y1 = rect or (0, 0, img.shape[1], img.shape[0])
    return read_note_colors(img[max(0, y0):y1, max(0, x0):x1]) is not None


def find_gear(img, rect=None):
    """플레이 화면이면 (기어 위치, 영역), 아니면 None. 세 자리의 판정선 높이에 가로 띠가 있는지 봄"""
    from .autoset import POS, geometry_at, view_of
    from .judge_line import DOWN, UP, line_center
    h, w = img.shape[:2]
    vw = view_of(w, h, rect)
    k = vw[2] * 0.75                             # line_center는 1440p 픽셀 기준
    if k <= 0:
        return None
    for pos, cx in POS:
        g = geometry_at(vw, cx)
        m = (g["x1"] - g["x0"]) * 0.06
        y0, y1 = int(g["judge_y"] - UP * k), int(g["judge_y"] + DOWN * k)
        x0, x1 = int(g["x0"] + m), int(g["x1"] - m)
        if y0 < 0 or x0 < 0 or y1 > h or x1 > w:
            continue
        c = img[y0:y1, x0:x1]
        if abs(k - 1.0) > 0.01:
            c = cv2.resize(c, (int((x1 - x0) / k), UP + DOWN), interpolation=cv2.INTER_AREA if k > 1 else cv2.INTER_LINEAR)
        if line_center(c) is not None:
            if pos == "오른쪽" and _color_page(img, rect):
                return None                      # 노트 색 고르는 화면의 미리보기 기어: 실제 자리와 다름
            return pos, g
    return None


class Watch:
    """게임이 맨 앞인 동안의 화면을 모음. look(): 'wait' 게임으로 가기 전 / 'in' 게임 안 / 'ok' 찍고 나옴 / 'none' 나왔는데 플레이 화면이 없음"""

    def __init__(self, grab=None, front=in_game, info=None):
        from .capture import gdi_grab_screen
        from .gamewin import game_info
        self.grab, self.front, self.info = grab or gdi_grab_screen, front, info or game_info
        self.best = self.last = self.prev = None
        self.seen = False

    def look(self):
        if not self.front():
            self.prev = None
            return "ok" if self.best else "none" if self.seen else "wait"
        self.seen = True
        gi = self.info()
        if not gi or not gi["main"] or gi["min"]:
            return "in"
        img = self.grab()
        if img is None or not self.front():      # 찍는 사이에 빠져나왔으면 버림
            return "in"
        f = find_gear(img, gi["rect"])
        if f and self.prev == f[0]:              # 두 번 이어서 보여야 함 (화면이 넘어가는 순간은 빼려고)
            self.best = Shot(img, gi["rect"], *f)
        self.prev = f[0] if f else None
        self.last = Shot(img, gi["rect"])
        return "in"


def take(app):
    """안내 창을 띄우고 기다림. 반환: Shot 또는 None (취소)"""
    root, w = app.root, Watch()
    got, done = [None], tk.IntVar(root, 0)
    t = tk.Toplevel(root, bg=pal.CARD, padx=22, pady=18)
    t.title("영역 보정")
    t.resizable(False, False)
    t.geometry("+%d+%d" % (root.winfo_x() + 40, root.winfo_y() + 80))
    FT = "Malgun Gothic"
    tk.Label(t, text="게임으로 돌아가서 곡을 틀어 주세요", bg=pal.CARD, fg=pal.FG, font=(FT, 13, "bold"), anchor="w").pack(fill="x")
    lb = tk.Label(t, bg=pal.CARD, fg=pal.FG, font=(FT, 10), justify="left", anchor="w", wraplength=430,
                  text="1. 아무 곡이나 시작하고 기어가 보이는 채로 2~3초 두세요.\n"
                       "2. 알트탭으로 빠져나오세요. 일시정지돼도 괜찮아요.\n\n"
                       "플레이 화면을 저절로 골라서 다음 단계로 넘어가요.")
    lb.pack(fill="x", pady=(8, 14))
    r = tk.Frame(t, bg=pal.CARD)
    r.pack(fill="x")

    def end(shot):
        got[0] = shot
        done.set(1)

    def use_now():
        """못 알아보는 기어: 게임에서 마지막으로 본 화면. 게임에 간 적이 없으면 지금 화면"""
        if w.last:
            return end(w.last)
        t.withdraw()
        root.after(300, lambda: end(Shot(w.grab(), (w.info() or {}).get("rect"))))
    app._btn(r, "취소", lambda: end(None)).pack(side="left")
    b = app._btn(r, "지금 화면으로 하기", use_now)
    b.pack(side="left", padx=8)
    t.protocol("WM_DELETE_WINDOW", lambda: end(None))

    def tick():
        if done.get():
            return
        try:
            s = w.look()
            if s == "ok":
                return end(w.best)
            if s == "none":
                lb.configure(text="플레이 화면을 아직 못 찍었어요. 곡을 틀고 기어가 보이는 채로 2~3초 둔 다음 나와 주세요.\n\n"
                                  "그렇게 했는데도 이 글이 나오면 아래 버튼을 눌러, 게임에서 마지막으로 본 화면으로 맞추세요.")
                b.configure(text="마지막 게임 화면으로 하기")
        except Exception:
            log_error("영역 보정 화면 찍기")
        root.after(EVERY, tick)
    root.after(EVERY, tick)
    root.wait_variable(done)
    t.destroy()
    root.update_idletasks()
    return got[0] if got[0] is not None and got[0].img is not None else None
