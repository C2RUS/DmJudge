"""리플레이: 화면에서 복원한 채보 위에 내가 실제로 누른 키를 겹쳐, 게임처럼 위에서 아래로 떨어뜨려 보여 주는 창.

- 노트와 짝은 오답노트(coach)가 곡 끝에 정리한 결과를 그대로 쓴다 → 두 화면의 숫자가 서로 맞는다.
- 창을 열어 재생할 때만 돈다. 곡을 치기 시작하면 스스로 멈춘다 (0순위 = 플레이 중 인디케이터).
- 채보 쪽 롱노트는 끝나는 시각이 기록에 없어 시작만 그린다. 길이는 내 입력(누른 시간)으로 본다.
"""
from __future__ import annotations

import bisect
import math
import time
import tkinter as tk
from tkinter import messagebox, ttk

import numpy as np

from .analysis import signed
from .look import FONT, Btn, pal, toggle_kw, window

JUDGES = (("노멀", 125.0 / 3.0), ("하드", 125.0 / 6.0), ("맥스", 125.0 / 12.0))      # 게임이 정한 100% 범위
RESTART_GAP = 2500.0          # session._trim_song과 같은 값: 이보다 길게 끊긴 곳만 '다시 시작한 자리' 후보


# ---------------------------------------------------------------- 자료 만들기 (화면과 무관)
class Data:
    """리플레이 한 곡. 시각은 모두 초 (0 = 첫 노트 1초 전)
    lanes: 일반 레인 이름들, notes: [(시각, 채널, 롱?, 오차 ms 또는 None)] 판정 중심 기준,
    bars: [(누름, 뗌, 채널, 오차 또는 None)] 누른 순서"""


def _cut_restart(N, total):
    """재시작 앞부분이 한 곡으로 묶인 기록: 길게 끊긴 자리에서 잘라 게임 노트 수에 훨씬 가까워지면 거기부터"""
    n = len(N)
    if not total or n <= total:
        return 0
    cand = [i for i in range(1, n) if N[i]["t"] - N[i - 1]["t"] > RESTART_GAP]
    if not cand:
        return 0
    i = min(cand, key=lambda i: abs(n - i - total))
    return i if abs(n - i - total) < 0.25 * (n - total) else 0


def build(rep, keys, cfg, js_calib, name=""):
    """rep: coach 보고서, keys: [(ms, 키, 누름?)], js_calib: 판정 타이밍 + 영점 → Data"""
    mode = rep["mode"]
    km = ((cfg.get("modes") or {}).get(mode) or {}).get("keymap") or {}
    k2c = {str(k).upper(): ch for ch, ks in km.items() for k in ([ks] if isinstance(ks, str) else ks)}
    g = rep.get("game")
    g = [int(v) for v in g] if isinstance(g, (list, tuple)) and len(g) == 12 else None
    # 보고서의 노트: t = 첫 노트(rep["t0"]) 기준 ms, er = 판정 기준 오차 원래 값(짝 없으면 None)
    N = [{"t": rep["t0"] + x["t"], "ch": x["ch"], "long": "long" in x["tags"], "e": x.get("er", x["e"])}
         for x in rep["notes"]]
    N.sort(key=lambda x: x["t"])
    cut = _cut_restart(N, sum(g) if g else 0)
    N = N[cut:]
    t0 = N[0]["t"] - js_calib - 1000.0
    d = Data()
    d.name, d.mode, d.game, d.cut = name, mode, g, cut
    d.notes = [((x["t"] - js_calib - t0) / 1000.0, x["ch"], x["long"], x["e"]) for x in N]
    d.dur = max(x[0] for x in d.notes) + 1.0
    press = {}
    for x in N:
        if x["e"] is not None:                       # 누른 시각 = 도달 + 화면 기준 오차
            press.setdefault(x["ch"], []).append((x["t"] + x["e"] - js_calib, x["e"]))
    for v in press.values():
        v.sort()

    def err_of(ch, t):
        v = press.get(ch)
        if not v:
            return None
        i = bisect.bisect_left(v, (t - 0.5,))
        return v[i][1] if i < len(v) and v[i][0] <= t + 0.5 else None

    held, bars = {}, []
    for t, k, dn in sorted(keys, key=lambda r: r[0]):
        ch = k2c.get(str(k).upper())
        s = (t - t0) / 1000.0
        if ch is None or s > d.dur:
            continue
        if dn:
            held[k] = (s, ch, err_of(ch, t))
        elif k in held:
            a, c, e = held.pop(k)
            bars.append((a, s, c, e))
    bars += [(a, d.dur, c, e) for a, c, e in held.values()]
    d.bars = sorted((b for b in bars if b[1] >= 0.0), key=lambda b: b[0])
    d.lanes = ["L%d" % (i + 1) for i in range({"4B": 4, "5B": 5, "6B": 6, "8B": 6}.get(mode, 6))]
    seen = {x[1] for x in d.notes} | {b[2] for b in d.bars}
    d.wide = [c for c in ("SL", "SR", "TL", "TR") if c in seen or c in km]
    # 100% 범위: 게임 결과가 있으면 그 100% 개수와 가장 잘 맞는 판정, 없으면 기록에 적힌 설정
    w = float(cfg.get("window_ms") or JUDGES[0][1])
    if g:
        e = np.array([abs(x[3]) for x in d.notes if x[3] is not None])
        w = min((j[1] for j in JUDGES), key=lambda v: abs(int((e <= v).sum()) - g[0]))
    d.win = w
    return d


def from_song(sg, cfg, name="", report=None):
    """[기록 불러오기]의 곡 하나 → Data (못 만들면 None). report: 보고서를 주는 함수 (이미 만든 것이 있을 때)"""
    from . import coach
    rep = report() if report else coach.from_song(sg, cfg)
    if not rep:
        return None
    return build(rep, sg.get("keys") or [], cfg, float(sg.get("js", 0.0)) + float(sg.get("calib", 0.0)), name)


def from_session(ses):
    """방금 끝난 곡 → Data (못 만들면 None)"""
    from . import coach
    rep, start = ses.coach_ready() or coach.from_session(ses)      # 곡이 끝났을 때 만들어 둔 보고서가 있으면 그것으로
    return build(*session_src(ses, rep, start), "방금 친 곡") if rep else None


def session_src(ses, rep, start):
    """방금 끝난 곡의 보고서 + 그 곡에서 누른 키 → build에 넣을 것 (다음 곡을 쳐도 이 곡을 볼 수 있게 미리 잡아 둠)"""
    ts = [rep["t0"] + x["t"] for x in rep["notes"]]
    keys = [(float(r[4]), r[2], bool(int(r[3]))) for r in list(ses.raw[-150000:])
            if len(r) > 4 and r[1] == "key" and start - 2000.0 <= float(r[4]) <= max(ts) + 2000.0]
    js = float(ses.cfg.get("judge_setting_ms", 0)) + float(ses.cfg.get("calib_ms", 0.0))
    return rep, keys, ses.cfg, js


def _note_color(ch, n):
    """채널의 노트 색 (채보 노트와 긴 누름 속에 같이 씀). n: 일반 레인 수. 일반 레인은 게임처럼 흰색·파란색"""
    return {"S": pal.SIDE, "T": pal.TRIG}.get(ch[0]) or (pal.NOTE2 if ch in BLUE.get(n, ()) else pal.NOTE)


def _mmss(t):
    return "%d:%04.1f" % (t // 60, t % 60)


def _mix(c, bg, k):
    """색 c를 바탕색 bg 위에 k만큼 비치게 섞은 색"""
    return "#%02x%02x%02x" % tuple(round(int(c[i:i + 2], 16) * k + int(bg[i:i + 2], 16) * (1 - k)) for i in (1, 3, 5))


# ---------------------------------------------------------------- 클랩음
SR = 22050


def _clap(freq, seed):
    """박수 소리: 짧은 잡음 세 번 + 꼬리"""
    n = int(SR * 0.13)
    x = np.random.default_rng(seed).standard_normal(n)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    x = np.fft.irfft(np.fft.rfft(x) * np.exp(-0.5 * ((f - freq) / (freq * 0.35)) ** 2), n)
    t = np.arange(n) / SR
    env = np.zeros(n)
    for o in (0.0, 0.011, 0.022):
        env = np.maximum(env, np.where(t >= o, np.exp(-(t - o) / (0.007 if o < 0.02 else 0.028)), 0.0))
    x *= env
    return (x / np.abs(x).max() * 15000).astype(np.int32)


def _tone(kind, hz, seed=0):
    """소리 하나 (첫 소리가 바로 나게 앞은 1~2ms만 부드럽게). hz: 음높이 (드럼·틱은 종류마다 정해진 값을 줌)"""
    noise = np.random.default_rng(seed).standard_normal
    sec, amp = {"틱": (0.04, 13000), "우드블록": (0.12, 14000), "킥": (0.22, 17000), "스네어": (0.18, 13000), "하이햇": (0.07, 8000),
                "피아노": (0.9, 12000), "오르골": (0.9, 11000), "마림바": (0.45, 14000), "8비트": (0.16, 6500)}[kind]
    t = np.arange(int(SR * sec)) / SR
    sin = lambda f, ph=0.0: np.sin(2 * np.pi * f * t + ph)
    if kind == "피아노":                                      # 배음마다 조금씩 높고(현의 뻣뻣함) 높은 배음일수록 빨리 사라짐
        x = np.zeros(len(t))
        for k in range(1, 11):
            f = hz * k * (1 + 0.0004 * k * k) ** 0.5
            if f < SR * 0.45:
                a = k ** -1.25 * np.exp(-t * (2.6 + 1.5 * k) * (hz / 262.0) ** 0.5)
                x += a * (sin(f) + 0.6 * sin(f * 1.0008, 0.7))
        x += 0.25 * noise(len(t)) * np.exp(-t / 0.004)          # 해머가 때리는 소리
    elif kind == "오르골":
        x = sin(hz * 2) * np.exp(-t / 0.28) + 0.35 * sin(hz * 5.4) * np.exp(-t / 0.05) + 0.2 * sin(hz * 4) * np.exp(-t / 0.15)
    elif kind == "마림바":
        x = sin(hz) * np.exp(-t / 0.13) + 0.35 * sin(hz * 3.93) * np.exp(-t / 0.03) + 0.1 * sin(hz * 9.2) * np.exp(-t / 0.01)
    elif kind == "8비트":
        x = np.where((t * hz) % 1.0 < 0.25, 1.0, -0.33) * np.exp(-t / 0.07)
    elif kind == "우드블록":
        x = sin(hz) * np.exp(-t / 0.016) + 0.5 * sin(hz * 1.52) * np.exp(-t / 0.01)
    elif kind == "킥":
        x = np.sin(2 * np.pi * (hz * t + 5.0 * (1 - np.exp(-t / 0.03)))) * np.exp(-t / 0.07) + 0.15 * noise(len(t)) * np.exp(-t / 0.003)
    elif kind == "스네어":
        x = 0.6 * noise(len(t)) * np.exp(-t / 0.045) + sin(hz) * np.exp(-t / 0.03)
    else:                                                       # 틱·하이햇: 높은 잡음만
        x = np.diff(noise(len(t) + 2), 2) * np.exp(-t / (0.004 if kind == "틱" else 0.018))
    x *= np.minimum(1.0, t / 0.0015) * np.minimum(1.0, (t[-1] - t) / 0.01)
    return (x / np.abs(x).max() * amp).astype(np.int32)


KINDS = ("박수", "틱", "우드블록", "드럼 비트", "피아노", "오르골", "마림바", "8비트")
PITCHED = KINDS[4:]                                             # 음계를 고를 수 있는 것
SCALES = {"도레미": (0, 2, 4, 5, 7, 9, 11), "단음계": (0, 2, 3, 5, 7, 8, 10), "펜타토닉": (0, 2, 4, 7, 9), "블루스": (0, 3, 5, 6, 7, 10),
          "도미솔도": (0, 4, 7), "반음씩": tuple(range(12))}
SHAPES = ("올라가기", "내려가기", "왕복")


def loop_steps(scale, shape, n):
    """n개마다 되풀이되는 음들 (도 = 0, 반음 단위). 음계를 다 쓰면 한 옥타브 위로 이어짐"""
    sc = SCALES[scale]
    f = lambda i: sc[i % len(sc)] + 12 * (i // len(sc))
    if shape == "왕복":                                         # 올라갔다가 내려와 처음 음으로 이어짐
        return [f(min(i, n - i)) for i in range(n)]
    return [f(n - 1 - i if shape == "내려가기" else i) for i in range(n)]


def make_sounds(kind, scale, shape, n):
    """→ (채보 소리들, 내 입력 소리들). 노트 순서대로 돌려 가며 냄. 내 입력은 같은 음의 한 옥타브 아래"""
    if kind == "박수":
        return [_clap(2200.0, 1)], [_clap(1100.0, 2)]
    if kind == "틱":
        return [_tone("틱", 0, 1)], [_tone("우드블록", 700.0)]
    if kind == "우드블록":
        return [_tone(kind, 1150.0)], [_tone(kind, 760.0)]
    if kind == "드럼 비트":
        k, h, s = _tone("킥", 52.0, 1), _tone("하이햇", 0, 2), _tone("스네어", 190.0, 3)
        return [k, h, s, h], [_tone("우드블록", 760.0)]
    return tuple([_tone(kind, b * 2 ** (x / 12.0)) for x in loop_steps(scale, shape, n)] for b in (261.63, 130.81))


def beat_index(ts):
    """노트마다 몇 번째 소리인지 (8ms 안에 같이 나오는 노트는 한 번으로 셈)"""
    ts = np.asarray(ts, float)
    out, k, last = np.zeros(len(ts), int), -1, -1.0
    for i, t in enumerate(ts):
        if t - last >= 0.008:
            k, last = k + 1, t
        out[i] = k
    return out


def mix(tracks, start, dur, speed, vol):
    """tracks: [(시각 배열(초), 몇 번째 소리인지, 소리들)] → start부터 끝까지의 16비트 소리. 8ms 안에 겹친 노트는 소리 하나로"""
    out = np.zeros(int((dur - start) / speed * SR) + SR // 4, np.int16)
    for ts, idx, snds in tracks:
        snds, last = [(x * vol).astype(np.int32) for x in snds], -1.0
        for j in range(bisect.bisect_left(ts, start), len(ts)):
            t = ts[j]
            if t - last < 0.008:
                continue
            last, s = t, snds[idx[j] % len(snds)]
            i = int((t - start) / speed * SR)
            seg = out[i:i + len(s)]
            if len(seg):
                seg[:] = np.clip(seg.astype(np.int32) + s[:len(seg)], -32768, 32767)
    return out


class Player:
    """윈도우 기본 소리 출력(winmm)으로 한 덩어리를 재생하고 지금 몇 초째인지 알려 준다. 안 되면 조용히 넘어감"""

    def __init__(self):
        self.h = self.hdr = self.buf = None
        try:
            import ctypes
            from ctypes import wintypes as wt

            class FMT(ctypes.Structure):
                _pack_ = 1
                _fields_ = [("tag", wt.WORD), ("ch", wt.WORD), ("sr", wt.DWORD), ("bps", wt.DWORD),
                            ("align", wt.WORD), ("bits", wt.WORD), ("cb", wt.WORD)]

            class HDR(ctypes.Structure):
                _fields_ = [("data", ctypes.c_void_p), ("len", wt.DWORD), ("rec", wt.DWORD), ("user", ctypes.c_size_t),
                            ("flags", wt.DWORD), ("loops", wt.DWORD), ("next", ctypes.c_void_p), ("res", ctypes.c_size_t)]

            class MMT(ctypes.Structure):
                _fields_ = [("type", wt.UINT), ("v", wt.DWORD), ("pad", wt.DWORD)]
            self.ct, self.FMT, self.HDR, self.MMT = ctypes, FMT, HDR, MMT
            w = self.w = ctypes.WinDLL("winmm")
            P = ctypes.c_void_p
            w.waveOutOpen.argtypes = [ctypes.POINTER(P), wt.UINT, ctypes.POINTER(FMT), P, P, wt.DWORD]
            for f in (w.waveOutPrepareHeader, w.waveOutWrite, w.waveOutUnprepareHeader):
                f.argtypes = [P, ctypes.POINTER(HDR), wt.UINT]
            w.waveOutGetPosition.argtypes = [P, ctypes.POINTER(MMT), wt.UINT]
            w.waveOutReset.argtypes = w.waveOutClose.argtypes = [P]
        except Exception:
            self.w = None

    def play(self, pcm):
        self.stop()
        if self.w is None:
            return False
        ct = self.ct
        h, fmt = ct.c_void_p(), self.FMT(1, 1, SR, SR * 2, 2, 16, 0)
        if self.w.waveOutOpen(ct.byref(h), 0xFFFFFFFF, ct.byref(fmt), None, None, 0):
            return False                                   # 소리 장치 없음
        self.h, self.buf = h, pcm                          # 재생이 끝날 때까지 메모리를 붙잡아 둔다
        self.hdr = self.HDR(data=pcm.ctypes.data, len=pcm.nbytes)
        n = ct.sizeof(self.HDR)
        if self.w.waveOutPrepareHeader(h, ct.byref(self.hdr), n) or self.w.waveOutWrite(h, ct.byref(self.hdr), n):
            self.stop()
            return False
        return True

    def pos(self):
        """재생 시작 뒤 실제로 나간 소리 길이(초). 모르면 None"""
        if self.h is None:
            return None
        m = self.MMT(type=2)                               # TIME_SAMPLES
        if self.w.waveOutGetPosition(self.h, self.ct.byref(m), self.ct.sizeof(m)) or m.type != 2:
            return None
        return m.v / SR

    def stop(self):
        if self.h is not None:
            self.w.waveOutReset(self.h)
            self.w.waveOutUnprepareHeader(self.h, self.ct.byref(self.hdr), self.ct.sizeof(self.HDR))
            self.w.waveOutClose(self.h)
            self.h = self.hdr = self.buf = None


# ---------------------------------------------------------------- 창
CBG = "#05080b"            # 노트 색은 [설정]의 '노트 색' (look.NOTES)
BLUE = {4: ("L2", "L3"), 5: ("L2", "L4"), 6: ("L2", "L5")}      # 파란 노트가 내려오는 레인
WHITE, BAD, HIT = "#ffffff", "#b57bff", "#ffe600"      # HIT(노랑) = 100% 안에 친 입력의 테두리. FAST/SLOW 색은 인디케이터 설정을 따름. BAD(보라) = 놓친 노트
SOUNDS = ("채보", "내 입력", "둘 다", "끔")
SPD = 25, 200, 5, 1            # 속도 %: 범위, 화살표 한 번에 바뀌는 양, 직접 적을 때의 단위
FALL = 1.0, 9.9, 0.1, 0.1      # 노트 배속 (게임의 SPEED와 같은 숫자)
# 게임 노트는 1080p에서 SPEED × 0.28 px/ms로 내려오고 화면 위에서 판정선까지 753.5px (12-23~24 영상 16개에서 SPEED 글자와 같이 잼:
# 6.0 → 1.680, 6.1 → 1.708, 6.2 → 1.736, 6.3 → 1.764. 곡·버튼과 상관없음) → 떨어지는 시간(초) = 2.691 / SPEED
FALL_SEC = 753.5 / 0.28 / 1000.0
# 게임 화면(1080p)에서 잰 크기(px). 기어 크기 100%면 이 크기 그대로 그리고, 창을 늘려도 바뀌지 않음 (위쪽이 더 보일 뿐)
JUDGE_Y, GEAR_W = 753.5, 480.0                       # 화면 위 ~ 판정선, 레인 전체 폭
NOTE_H = {"L": 31, "T": 26, "S": 22}                 # 노트 두께: 일반, 트리거, 사이드
LINE_H = 24                                          # 판정선 두께
SIDE_W = 300                                         # 오른쪽 옵션 칸의 폭
SHAPE_N = ("네모", "동그라미")
FS_LB = {"off": "끔", "fs": "FAST/SLOW 범위 밖", "win": "100% 범위 밖", "normal": "노멀 100% 밖", "hard": "하드 100% 밖", "max": "맥스 100% 밖"}
MS_LB = {"off": "끔", "all": "모든 노트", "up": "모든 노트 (엄격한 색)", "fs": "FAST/SLOW 범위 밖", "win": "100% 범위 밖",
         "normal": "노멀 100% 밖", "hard": "하드 100% 밖", "max": "맥스 100% 밖"}
TF_LB = {"end": "끝에서만", "mid": "보통", "linear": "뜨자마자 서서히"}


def key_of(labels, v):
    return next((k for k, x in labels.items() if x == v), next(iter(labels)))


def _path(w, h, m, rnd):
    """폭 w, 높이 h인 노트를 m만큼 안으로 줄인 모양의 점들 (처음 점으로 돌아옴). rnd = 양 끝이 둥근 모양, 폭과 높이가 비슷하면 동그라미"""
    w2, h2 = w - 2 * m, h - 2 * m
    if w2 <= 0 or h2 <= 0:
        return None
    if not rnd:
        v = [(0, 0), (w2, 0), (w2, h2), (0, h2), (0, 0)]
    else:
        rx, ry = (w2 / 2.0, h2 / 2.0) if abs(w - h) < 6 else (min(w2, h2) / 2.0,) * 2      # 내 입력 테두리는 노트보다 위아래로 2px씩 큼
        v = []
        for k, (cx, cy) in enumerate(((w2 - rx, h2 - ry), (rx, h2 - ry), (rx, ry), (w2 - rx, ry))):
            v += [(cx + rx * math.cos(q), cy + ry * math.sin(q)) for q in ((k + i / 8.0) * math.pi / 2.0 for i in range(9))]
        v.append(v[0])
    return np.array(v) + m


class Shapes:
    """한 장에 그릴 모양을 모아 같은 층·같은 색끼리 다각형 하나로 그림. Tk는 그림 개수만큼 느려져서, 노트마다 따로 그리면 장수가 떨어진다.
    다각형은 겹친 곳이 비므로(짝수·홀수 채우기) 테두리는 바깥·안쪽 모양을 겹쳐 만들고, 서로 겹치는 노트는 다른 다각형으로 나눈다"""

    def __init__(self):
        self.tpl = {}

    def begin(self, low, rnd):
        self.g, self.low, self.rnd = {}, low, rnd            # low: 이 아래(버튼 자리)로는 그리지 않음
        if len(self.tpl) > 600:
            self.tpl.clear()

    def add(self, z, col, ch, x0, y0, x1, y1, *ins):
        """ins: 안으로 줄이는 크기들. 하나면 채운 모양, 둘이면 그 사이만 칠한 테두리"""
        if y0 >= self.low or y1 < -10:
            return
        bs = self.g.setdefault((z, col), [])
        for b in bs:
            if all(y1 < u or v < y0 for c, u, v in b[1] if c == ch or c[0] != ch[0]):
                break
        else:
            b = ([], [])
            bs.append(b)
        b[1].append((ch, y0 - 4, y1 + 4))
        rnd = self.rnd and ch[0] == "L"                      # 사이드·트리거는 늘 네모
        k = round(x1 - x0, 1), round(y1 - y0, 1), ins, rnd
        q = self.tpl.get(k)
        if q is None:
            v = [x for x in (_path(k[0], k[1], m, rnd) for m in ins) if x is not None]
            q = self.tpl[k] = np.concatenate([y for x in v for y in (x, v[0][:1])])
        q = q + (x0, y0)
        if y0 < 0 or y1 + 4 > self.low:
            np.clip(q[:, 1], -20, self.low, out=q[:, 1])
        b[0].append(q)
        b[0].append(b[0][0][:1])                             # 첫 점에 들렀다 감 → 오간 길이 겹쳐 안 보임

    def ring(self, z, col, ch, x0, y0, x1, y1, w):
        """두께 w인 테두리. 흰 노트 위에서도 보이게 검은 줄을 밑에 깖"""
        self.add(z, "#000000", ch, x0, y0, x1, y1, -w / 2.0, 4 + w / 2.0)
        self.add(z + 1, col, ch, x0, y0, x1, y1, 2 - w / 2.0, 2 + w / 2.0)

    def draw(self, cv, lo, hi, tags):
        for (z, col), bs in sorted(self.g.items()):
            if lo <= z < hi:
                for pts, _ in bs:
                    if pts:
                        cv.create_polygon(np.rint(np.concatenate(pts)).astype(int).ravel().tolist(), fill=col, width=0, tags=tags)


class NumBox:
    """화살표·휠·직접 적기로 바꾸는 숫자 칸. val = 지금 값"""

    def __init__(self, parent, rng, val, width, cb, after, FONT):
        self.lo, self.hi, self.inc, self.unit = rng
        self.cb = cb
        self.fmt = "%.1f" if self.unit < 1 else "%d"
        self.val = self._fit(val)
        self.var = tk.StringVar(value=self.fmt % self.val)
        b = self.box = tk.Spinbox(parent, from_=self.lo, to=self.hi, increment=self.inc, textvariable=self.var, width=width,
                                  justify="center", command=(parent.register(self.step), "%d"), bg=pal.FIELD, fg=pal.FG,
                                  buttonbackground=pal.BTN, insertbackground=pal.FG, relief="flat", font=(FONT, 9), takefocus=0,
                                  disabledbackground=pal.BG, disabledforeground=pal.OFF)
        b.bind("<Up>", lambda e: (self.step("up"), "break")[1])
        b.bind("<Down>", lambda e: (self.step("down"), "break")[1])
        b.bind("<MouseWheel>", lambda e: (self.step("up" if e.delta > 0 else "down"), "break")[1])
        b.bind("<Return>", lambda e: (self.commit(), after(), "break")[2])
        b.bind("<FocusOut>", lambda e: self.commit())

    def _fit(self, v):
        v = round(max(self.lo, min(self.hi, float(v))) / self.unit) * self.unit
        return round(v, 1) if self.unit < 1 else int(v)

    def commit(self):
        """적은 숫자를 값으로 (범위 밖은 가까운 끝으로, 숫자가 아니면 되돌림)"""
        try:
            v = self._fit(self.var.get().strip().rstrip("%"))
        except (ValueError, OverflowError):
            v = self.val
        self.var.set(self.fmt % v)
        if v != self.val:
            self.val = v
            self.cb()

    def step(self, d):
        """화살표·휠: 다음 자리로 (속도 83에서 올리면 85, 내리면 80)"""
        if str(self.box["state"]) == "disabled":
            return
        k = round(self.val / self.inc, 6)
        self.var.set(self.fmt % (((k // 1 + 1) if d == "up" else (-(-k // 1) - 1)) * self.inc))
        self.commit()


def screen_wait():
    """모니터가 다음 장을 그릴 때까지 기다리는 함수 (윈도우 화면 합성기). 못 쓰면 None"""
    try:
        import ctypes
        f = ctypes.WinDLL("dwmapi").DwmFlush
        return f if f() == 0 else None
    except Exception:
        return None


class ReplayWindow:
    WHEEL_PX = 50.0           # 휠 한 칸 = 화면에서 늘 같은 거리
    FRAME_MS = 8

    def __init__(self, app, data):
        self.app, self.d, self.FONT = app, data, FONT
        o = dict((app.cfg.get("ui") or {}).get("replay") or {})
        self.t = self.tgt = 0.0
        self.playing = self.gliding = False
        self.job = self.sjob = None
        self.player, self.sounds = Player(), None
        self._excl, self._excl_chk = False, -1e9
        self._txt_png = self._txt_img = None
        d = data
        self.nt = [x[0] for x in d.notes]
        self.bt = [b[0] for b in d.bars]
        # 몇 번째 소리인지: 곡 처음부터 센 값이라 어디서 재생해도 같은 노트는 같은 음. 내 입력은 짝지은 노트와 같은 음
        self.ni = beat_index(self.nt)
        at = np.array([b[0] - (b[3] or 0.0) / 1000.0 for b in d.bars])
        k = np.clip(np.searchsorted(self.nt, at), 1, max(1, len(self.nt) - 1))
        nt = np.array(self.nt + self.nt[-1:])
        self.bi = self.ni[np.minimum(np.where(at - nt[k - 1] <= nt[k] - at, k - 1, k), len(self.nt) - 1)]
        self.sec = None                       # 고른 구간 (시작, 끝) 초
        self.shp = Shapes()
        self.still, self.btns, self.lit = None, {}, set()
        self.warm = None
        self.jt = None, 0.0, None                            # 지금 떠 있는 ms 글자: (무엇, 만든 시각, 자리)
        self.k, self.shown_t = 1.0, ""
        self.vsync, self.pos_t, self.last_g = screen_wait(), 0.0, 0.0
        self.maxbar = max([b[1] - b[0] for b in d.bars] + [0.0])      # 화면 밖에서 시작한 긴 누름까지 찾으려고

        top = self.top = tk.Toplevel(app.root)
        top.title("리플레이 - %s" % (d.name or d.mode))
        top.configure(bg=pal.BG)
        window(top)
        sw, sh = top.winfo_screenwidth(), top.winfo_screenheight()
        gear = max(50, min(150, int(o.get("gear_pct", 120))))
        w, h = o.get("win_size") or (self._need_w(gear), 940)    # 창 크기는 지난번에 닫을 때 그대로
        top.geometry("%dx%d+40+10" % (min(sw - 60, int(w)), min(sh - 110, int(h))))
        top.minsize(300 + SIDE_W, 420)
        top.protocol("WM_DELETE_WINDOW", self.close)
        st = dict(bg=pal.BG, fg=pal.DIM, font=(FONT, 9))
        bt = dict(bg=pal.BTN, fg=pal.FG, activebackground=pal.BTN_ON, activeforeground=pal.FG, relief="flat",
                  font=(FONT, 9), padx=8, takefocus=0)
        # 옵션은 오른쪽 칸에. 창이 짧으면 휠로 넘겨 봄
        pc = self.pc = tk.Canvas(top, bg=pal.BG, width=SIDE_W, highlightthickness=0, takefocus=0)
        pc.pack(side="right", fill="y", padx=(0, 8), pady=8)
        box = self.box = tk.Frame(pc, bg=pal.BG)
        pc.create_window(0, 0, anchor="nw", window=box, width=SIDE_W)
        fit = lambda e: pc.configure(scrollregion=(0, 0, SIDE_W, max(box.winfo_reqheight(), pc.winfo_height())))
        box.bind("<Configure>", fit)
        pc.bind("<Configure>", fit)
        # 아래쪽 조작 줄들부터 자리를 잡아 창이 짧아도 늘 보이게
        low = self.low = tk.Frame(top, bg=pal.BG)
        low.pack(side="bottom", fill="x", padx=8, pady=(4, 8))
        r1 = tk.Frame(low, bg=pal.BG)
        r1.pack(fill="x")
        self.btn = Btn(r1, text="재생", width=6, command=self.toggle, **bt)
        self.btn.pack(side="left")
        self.lbl_t = tk.Label(r1, text="", width=13, anchor="e", bg=pal.BG, fg=pal.FG, font=(FONT, 9))
        self.lbl_t.pack(side="right")
        sc = dict(orient="horizontal", showvalue=0, bg=pal.KNOB, troughcolor=pal.TRACK, highlightthickness=0, bd=0,
                  activebackground=pal.OKC, sliderrelief="flat", takefocus=0)
        self.v_pos = tk.DoubleVar(value=0.0)
        self.pos = tk.Scale(r1, from_=0.0, to=d.dur, resolution=0.01, variable=self.v_pos,
                            command=self._on_seek, **sc)
        self.pos.pack(side="left", fill="x", expand=True, padx=8)
        self.strip = tk.Canvas(low, height=16, bg="#0c0f14", highlightthickness=0, takefocus=0, cursor="hand2")
        self.strip.pack(fill="x", pady=(4, 0))
        self.strip.bind("<Configure>", lambda e: self._draw_strip())
        self.strip.bind("<Button-1>", lambda e: self._on_strip(e, 0))
        self.strip.bind("<B1-Motion>", lambda e: self._on_strip(e, 1))
        self.strip.bind("<ButtonRelease-1>", lambda e: self._on_strip(e, 2))
        rs = self.rs = tk.Frame(low, bg=pal.BG)
        rs.pack(fill="x", pady=(4, 0))
        for txt, cb in (("여기부터", lambda: self.mark(0)), ("여기까지", lambda: self.mark(1)),
                        ("구간 지우기", lambda: self.set_section(None))):
            Btn(rs, text=txt, command=cb, **bt).pack(side="left", padx=(0, 4))
        self.v_loop = tk.IntVar(value=0)
        tk.Checkbutton(rs, text="반복", variable=self.v_loop, command=self._resound, **toggle_kw(rs)).pack(side="left", padx=4)
        self.lbl_sec = tk.Label(rs, text="", **st)
        self.lbl_sec.pack(side="left")
        self.nums = []                                       # 숫자 칸들 (재생을 누를 때 적어만 둔 값도 받게)
        num, combo, slider = self._num, self._combo, self._slider
        self._sec("재생")
        v = str(o.get("speed", 100))                         # 예전 설정은 "0.5배"처럼 저장돼 있음
        try:
            v = float(v[:-1]) * 100.0 if v.endswith("배") else float(v)
        except ValueError:
            v = 100.0
        self.n_spd, _ = num("속도", "%", SPD, v, lambda: (self._resound(), self.draw()))
        # 예전 설정은 떨어지는 시간(초)으로 저장돼 있음 → 같은 빠르기의 배속으로
        v = o.get("fall") or (FALL_SEC / float(o["span"]) if o.get("span") else 5.0)
        self.n_fall, self.lb_fall = num("노트 배속", "", FALL, v, self._on_fall)
        self._on_fall()
        js = list(JUDGES)
        if all(abs(j[1] - d.win) > 0.5 for j in js):
            js.append(("기록 설정", d.win))
        self.wins = {"%s ±%.2f" % j: j[1] for j in js}
        cur = min(self.wins, key=lambda k: abs(self.wins[k] - d.win))
        self.v_win, _ = combo("100% 범위", list(self.wins), cur, self._on_win)
        self.v_th = slider("단노트 기준", 60, 400, 10, float(o.get("tap_ms", 150)), "%.0fms", self.draw)
        self._sec("화면")
        self.n_gear, _ = num("기어 크기", "%", (50, 150, 5, 1), gear, self._on_gear)
        self.v_shp, _ = combo("노트 모양", SHAPE_N, o.get("note", SHAPE_N[0]), self.draw)
        self.n_nh, _ = num("노트 두께", "%", (50, 200, 5, 1), o.get("note_h", 100), self.draw)
        self._sec("소리")
        self.v_snd, _ = combo("클랩음", SOUNDS, o.get("sound", "채보"), self._resound)
        self.v_kind, _ = combo("소리 종류", KINDS, o.get("kind", KINDS[0]), self._on_kind)
        self.v_vol = slider("소리 크기", 0, 100, 5, float(o.get("vol", 50)), "%.0f%%", self._resound)
        self.v_scale, self.cb_scale = combo("음계", tuple(SCALES), o.get("scale", "도레미"), self._on_kind)
        self.v_shape, self.cb_shape = combo("음 순서", SHAPES, o.get("shape", SHAPES[0]), self._on_kind)
        self.n_loop, _ = num("음 반복", "개마다", (1, 16, 1, 1), o.get("loop", 8), self._on_kind)
        self._pitch_state()
        self.n_aud, _ = num("오디오 지연 보정", "ms (늦게 들리면 +)", (-300, 300, 1, 1), o.get("audio_ms", 0), self._resound)
        self._sec("FAST/SLOW · ms")
        i = dict(self._ind_def(), **(o.get("ind") or {}))
        self.v_txt, _ = combo("글자 표시", ("켬", "끔"), o.get("text", "켬"), self.draw)
        self.v_fsm, _ = combo("FAST/SLOW", FS_LB.values(), FS_LB.get(i["fs_mode"]), self.draw)
        self.v_msm, _ = combo("ms 숫자", MS_LB.values(), MS_LB.get(i["ms_mode"]), self.draw)
        self.fsw = {"100% 범위와 같게": None}
        self.fsw.update(("%s ±%.2f" % j, j[1]) for j in JUDGES)
        if i["fs"] is not None and all(abs(i["fs"] - j[1]) > 0.02 for j in JUDGES):
            self.fsw["직접 정한 값 ±%.2f" % i["fs"]] = i["fs"]
        self.v_fsw, _ = combo("FAST/SLOW 범위", self.fsw, self._fsw_key(i["fs"]), self.draw)
        self.n_fl, _ = num("남는 시간", "초", (0.3, 5.0, 0.1, 0.1), i["flash_sec"], self.draw)
        self.v_tf, _ = combo("연해짐", TF_LB.values(), TF_LB.get(i["text_fade"]), self.draw)
        self.n_ts, _ = num("크기", "%", (50, 250, 10, 1), i["size"], self.draw)
        self.n_ty, _ = num("높이", "판정선 위", (20, 740, 5, 1), i["y"], self.draw)
        self.n_tx, _ = num("좌우", "가운데 0", (-240, 240, 5, 1), i["x"], self.draw)
        self.v_swap = self._check("FAST/SLOW 색 반대로", i["swap"], self._on_swap)
        self.v_nms = self._check("레인마다 ms 숫자", o.get("lane_ms", 1), self.draw)
        Btn(box, text="디맥냥이 설정 가져오기", command=self._ind_copy, **bt).pack(anchor="w", pady=(4, 0))
        info = "%s · 복원한 노트 %d" % (d.mode, len(d.notes))
        if d.game:
            info += " / 게임 %d" % sum(d.game)
        if d.cut:
            info += "\n다시 시작하기 전 %d개는 뺐어요" % d.cut
        self.lbl_info = tk.Label(box, text=info, justify="left", wraplength=SIDE_W - 8, **st)
        self.lbl_info.pack(anchor="w", pady=(12, 0))
        lg = self.lg = tk.Frame(box, bg=pal.BG)
        lg.pack(fill="x", pady=(4, 0))
        self.lg_fs = {}
        for i, (key, col, txt) in enumerate((("", "#b39200" if pal.light else HIT, "100% 안·맞는 노트 없음"), ("fast", WHITE, "빨리(FAST)"),
                                             ("", BAD, "놓친 노트"), ("slow", WHITE, "늦게(SLOW)"))):
            f = tk.Frame(lg, bg=pal.BG)
            f.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 8))
            x = tk.Label(f, text="□", bg=pal.BG, fg=col, font=(FONT, 11, "bold"))
            x.pack(side="left")
            tk.Label(f, text=txt, **st).pack(side="left")
            if key:
                self.lg_fs[key] = x
        tk.Label(lg, text="채워진 노트 = 채보, 테두리 = 내 입력", **st).grid(row=2, column=0, columnspan=2, sticky="w")
        self._on_swap()
        self.live = tk.Label(top, text="", height=4, width=1, bg=pal.BG, fg=pal.FG, font=(FONT, 9), anchor="nw", justify="left", padx=8, pady=4)
        self.live.pack(side="bottom", fill="x", padx=8)
        self.cv = tk.Canvas(top, bg=CBG, highlightthickness=0, takefocus=1)
        self.keep, self.kept = tk.Canvas(top), set()         # 안 보이는 칸: 쓰는 글꼴을 붙잡아 둠 (_f)
        self.cv.pack(fill="both", expand=True, padx=8, pady=(8, 4))
        self.cv.bind("<Configure>", lambda e: self.draw())
        self.cv.bind("<Button-1>", lambda e: self.cv.focus_set())
        top.bind("<MouseWheel>", self._on_wheel)
        # 숫자 칸에 적는 중이면 그 칸이 쓰게 둠 (Backspace로 지우다가 처음으로 돌아가지 않게)
        hot = lambda ids, f: lambda e: None if isinstance(e.widget, tk.Spinbox) else (
            None if self._own_key(ids) else f(), "break")[1]
        top.bind("<space>", hot(("39",), self.toggle))
        top.bind("<Return>", hot(("1C", "1CE"), self.toggle))
        top.bind("<BackSpace>", hot(("0E",), self.restart))
        top.bind("<Right>", hot(("4D", "4DE"), lambda: self.nudge(240.0)))
        top.bind("<Left>", hot(("4B", "4BE"), lambda: self.nudge(-240.0)))
        # 분석기를 통째로 닫아도 소리가 쓰던 메모리보다 먼저 멈추게
        self.cv.bind("<Destroy>", lambda e: self.player.stop())
        self.cv.focus_set()
        self._on_win()

    # ------------------------------------------------------------ 오른쪽 옵션 칸
    def _sec(self, text, box=None):
        tk.Label(box or self.box, text=text, bg=pal.BG, fg=pal.FG, font=(FONT, 9, "bold")).pack(anchor="w", pady=(5, 0))

    def _row(self, text, box=None):
        f = tk.Frame(box or self.box, bg=pal.BG)
        f.pack(fill="x", pady=1)
        tk.Label(f, text=text, width=14, anchor="w", bg=pal.BG, fg=pal.DIM, font=(FONT, 9)).pack(side="left")
        return f

    def _combo(self, text, vals, val, cb):
        vals = list(vals)
        v = tk.StringVar(value=val if val in vals else vals[0])
        c = ttk.Combobox(self._row(text), textvariable=v, values=vals, state="readonly", width=20, font=(FONT, 9), takefocus=0)
        c.pack(side="left")
        c.bind("<<ComboboxSelected>>", lambda e: (self.cv.focus_set(), cb()))
        c.bind("<MouseWheel>", lambda e: (self._scroll(e), "break")[1])      # 칸을 넘기다가 값이 바뀌지 않게
        return v, c

    def _slider(self, text, lo, hi, res, val, fmt, cb):
        f = self._row(text)
        v = tk.DoubleVar(value=max(lo, min(hi, val)))
        lb = tk.Label(f, text=fmt % v.get(), width=6, anchor="w", bg=pal.BG, fg=pal.FG, font=(FONT, 9))
        tk.Scale(f, from_=lo, to=hi, resolution=res, variable=v, length=110, orient="horizontal", showvalue=0, bg=pal.KNOB,
                 troughcolor=pal.TRACK, highlightthickness=0, bd=0, activebackground=pal.OKC, sliderrelief="flat", takefocus=0,
                 command=lambda _: (lb.configure(text=fmt % v.get()), cb())).pack(side="left")
        lb.pack(side="left", padx=(4, 0))
        return v

    def _num(self, text, unit, rng, val, cb):
        f = self._row(text)
        x = NumBox(f, rng, val, 6, cb, self.cv_focus, FONT)
        x.box.pack(side="left")
        lb = tk.Label(f, text=unit, bg=pal.BG, fg=pal.DIM, font=(FONT, 9))
        lb.pack(side="left", padx=(4, 0))
        self.nums.append(x)
        return x, lb

    def _check(self, text, val, cb):
        v = tk.IntVar(value=1 if val else 0)
        tk.Checkbutton(self.box, text=text, variable=v, command=cb, **toggle_kw(self.box)).pack(anchor="w", pady=1)
        return v

    def _scroll(self, e):
        if self.box.winfo_reqheight() > self.pc.winfo_height():
            self.pc.yview_scroll(-1 if e.delta > 0 else 1, "units")

    @staticmethod
    def _need_w(gear):
        """기어가 다 들어가는 창 폭"""
        return int(GEAR_W * gear / 100.0) + 40 + SIDE_W

    def _on_gear(self):
        """기어 크기가 바뀜: 창이 좁으면 넓힘"""
        w = self._need_w(self.n_gear.val)
        if self.top.winfo_width() < w:
            self.top.geometry("%dx%d" % (w, self.top.winfo_height()))
        self.draw()

    def _ind_def(self):
        """디맥냥이 인디케이터의 글자 설정 → 이 창의 것 (자리는 게임 크기로 바꾼 판정선·가운데에서의 거리)"""
        from .capture import indicator_size
        from .ind_state import modes_of, opts_of
        c = self.app.cfg
        o, g = opts_of(c), c.get("geometry")
        fm, mm = modes_of(o)
        x, y = 0.0, JUDGE_Y * float(o["y_frac"])
        if g and o.get("x") is not None and o.get("y") is not None:
            _, h, up = indicator_size(o)
            q = JUDGE_Y / (g["judge_y"] - g["top"])
            x, y = (float(o["x"]) - (g["x0"] + g["x1"]) / 2.0) * q, (g["judge_y"] - float(o["y"]) + up - h / 2.0) * q
        fs, win = c.get("fs_ms"), float(c.get("window_ms") or self.d.win)
        return {"fs_mode": fm, "ms_mode": mm, "flash_sec": float(o["flash_sec"]), "size": float(o["text_scale"]) * 100.0,
                "text_fade": o.get("text_fade", "end"), "swap": bool(o.get("swap_colors")), "x": x, "y": y,
                "fs": None if fs in (None, "") or abs(float(fs) - win) < 0.01 else float(fs)}

    def _fsw_key(self, v):
        return next(k for k, x in self.fsw.items() if (x is None) == (v is None) and (v is None or abs(x - v) <= 0.02))

    def _ind_copy(self):
        """[디맥냥이 설정 가져오기]"""
        i = self._ind_def()
        if i["fs"] is not None and all(x is None or abs(x - i["fs"]) > 0.02 for x in self.fsw.values()):
            i["fs"] = min((x for x in self.fsw.values() if x is not None), key=lambda x: abs(x - i["fs"]))
        for v, x in ((self.v_fsm, FS_LB[i["fs_mode"]]), (self.v_msm, MS_LB[i["ms_mode"]]), (self.v_tf, TF_LB.get(i["text_fade"], "끝에서만")),
                     (self.v_fsw, self._fsw_key(i["fs"])), (self.v_swap, int(i["swap"]))):
            v.set(x)
        for n, x in ((self.n_fl, i["flash_sec"]), (self.n_ts, i["size"]), (self.n_ty, i["y"]), (self.n_tx, i["x"])):
            n.var.set(x)
            n.commit()
        self._on_swap()

    def _on_swap(self):
        from .ind_render import fs_color
        io = {"swap_colors": bool(self.v_swap.get())}
        self.fast, self.slow = ("#%02x%02x%02x" % tuple(fs_color(k, io)) for k in ("fast", "slow"))
        self.lg_fs["fast"].configure(fg=self.fast)
        self.lg_fs["slow"].configure(fg=self.slow)
        if hasattr(self, "cum"):                             # 창을 만드는 중이 아니면
            self._draw_strip()
            self.draw()

    # ------------------------------------------------------------ 조작
    def speed(self):
        return self.n_spd.val / 100.0

    def cv_focus(self):
        self.cv.focus_set()

    def _on_fall(self):
        """노트 배속이 바뀜: 화면 위에서 판정선까지 걸리는 시간도 옆에 보여 줌"""
        self.lb_fall.configure(text="%.2f초" % (FALL_SEC / self.n_fall.val))
        if hasattr(self, "cum"):                             # 창을 만드는 중이 아니면
            self.draw()

    def _pitch_state(self):
        on = self.v_kind.get() in PITCHED
        for c in (self.cb_scale, self.cb_shape):
            c.configure(state="readonly" if on else "disabled")
        self.n_loop.box.configure(state="normal" if on else "disabled")

    def _on_kind(self):
        """소리 종류·음계가 바뀜. 재생 중이 아니면 한 바퀴 들려줌"""
        self._pitch_state()
        self.sounds = None
        if self.playing:
            self._resound()
        elif self.v_vol.get() > 0 and not self.app.ses.in_song():
            self._make_sounds()
            n = max(4, len(self.sounds[0]))
            ts = [i * 0.14 for i in range(n)]
            self.player.play(mix([(ts, range(n), self.sounds[0])], 0.0, n * 0.14 + 0.6, 1.0, self.v_vol.get() / 100.0))

    def _make_sounds(self):
        if self.sounds is None:
            self.sounds = make_sounds(self.v_kind.get(), self.v_scale.get(), self.v_shape.get(), self.n_loop.val)

    def _on_win(self):
        """100% 범위가 바뀌면 노트마다 누적 개수를 다시 셈 (그릴 때는 자리만 찾으면 되게)"""
        self.win = self.wins[self.v_win.get()]
        e = np.array([np.nan if x[3] is None else x[3] for x in self.d.notes], float)
        ok = ~np.isnan(e)
        z = np.where(ok, e, 0.0)
        self.cum = [np.concatenate(([0], np.cumsum(a))) for a in
                    (ok & (np.abs(z) <= self.win), ok & (z < -self.win), ok & (z > self.win), ~ok, z)]
        self.cum_x = np.concatenate(([0], np.cumsum([b[3] is None for b in self.d.bars])))
        self._draw_strip()
        self.draw()

    # ------------------------------------------------------------ 구간
    def span_ab(self):
        return self.sec or (0.0, self.d.dur)

    def set_section(self, sec):
        """구간을 정하면 반복도 켠다. None = 곡 전체"""
        self.sec = sec
        self.v_loop.set(1 if sec else 0)
        self.lbl_sec.configure(text="%s ~ %s" % (_mmss(sec[0]), _mmss(sec[1])) if sec else "")
        self._draw_strip()
        self._sec_changed()

    def _sec_changed(self):
        self._resound()
        self.draw()

    def mark(self, k):
        """지금 자리를 구간의 시작(0) 또는 끝(1)으로"""
        t = max(self._left(), min(self.d.dur, self.t))
        a, b = self.span_ab()
        a, b = (t, b if b > t + 0.3 else self.d.dur) if k == 0 else (a if a < t - 0.3 else 0.0, t)
        if b - a > 0.3:
            self.set_section((a, b))

    def _on_strip(self, e, k):
        """띠를 끌면 그만큼이 구간, 그냥 누르면 그 자리로 이동"""
        W = max(1, self.strip.winfo_width())
        at = lambda x: max(0.0, min(1.0, x / W)) * self.d.dur
        if k == 0:
            self._drag = e.x
            return
        a, b = sorted((self._drag, e.x))
        if k == 1:
            self.strip.coords(self.s_sec, a, 0, b, 16)
        elif b - a >= 5 and at(b) - at(a) > 0.3:
            self.set_section((at(a), at(b)))
        else:
            self._draw_strip()
            self._go(at(e.x))

    def _draw_strip(self):
        """곡 전체 띠: 고른 구간과, 기록에서 범위를 벗어났거나 놓친 노트 자리"""
        cv, W = self.strip, self.strip.winfo_width()
        if W < 20 or not hasattr(self, "win"):
            return
        cv.delete("all")
        x = lambda t: t / self.d.dur * W
        a, b = self.sec or (0.0, 0.0)
        self.s_sec = cv.create_rectangle(x(a), 0, x(b), 16, fill="#3b4a2c", width=0)
        for s, ch, lg, e in self.d.notes:
            if e is None or abs(e) > self.win:
                cv.create_line(x(s), 3, x(s), 13, fill=BAD if e is None else self.fast if e < 0 else self.slow)
        self.s_cur = cv.create_line(x(self.t), 0, x(self.t), 16, fill="#ffffff", width=2)

    # ------------------------------------------------------------ 재생
    def _own_key(self, ids):
        """이 키를 조작 키로 쓰면 안 되는지"""
        return False

    def _left(self):
        """갈 수 있는 가장 앞 자리(초)"""
        return 0.0

    def _jump(self, t):
        self.t = self.tgt = t

    def restart(self):
        """구간(없으면 곡)의 처음으로"""
        self._go(self.span_ab()[0])

    def _go(self, t):
        self.gliding = False
        self._jump(t)
        self._resound()
        self._show_pos()
        self.draw()

    def _show_pos(self, now=None):
        """위치 막대와 띠. now: 재생 중이면 지금 시각 (눈에 안 띄는 움직임이라 1초에 12번만 고침)"""
        if now is not None and now - self.pos_t < 0.08:
            return
        self.pos_t = now or 0.0
        self.v_pos.set(max(0.0, self.t))
        if hasattr(self, "s_cur"):
            x = max(0.0, self.t) / self.d.dur * self.strip.winfo_width()
            self.strip.coords(self.s_cur, x, 0, x, 16)

    def _finish(self):
        """구간 끝: 반복이면 다시"""
        if self.v_loop.get():
            self._jump(self.span_ab()[0])
            self._start_sound()
        else:
            self.pause()

    def toggle(self):
        if self.playing:
            self.pause()
            return
        for x in self.nums:       # 적어만 두고 단추를 눌러도 되게
            x.commit()
        if self.app.ses.in_song():
            messagebox.showinfo("리플레이", "곡을 치는 중에는 재생하지 않아요. 곡이 끝난 뒤에 눌러 주세요.", parent=self.top)
            return
        self._ready(*self.span_ab())
        self._warm()
        self.playing, self.gliding = True, False
        self.btn.configure(text="멈춤")
        self._start_sound()
        self._schedule()

    def _ready(self, a, b):
        """재생을 시작할 자리"""
        if self.v_loop.get() and self.sec and not a <= self.t < b:
            self.t = a
        elif self.t >= self.d.dur - 0.01:
            self.t = 0.0

    def pause(self):
        self.playing = False
        self.player.stop()
        if self.sjob is not None:
            self.top.after_cancel(self.sjob)
            self.sjob = None
        self.tgt = self.t
        self.btn.configure(text="재생")
        self._exclude(False)

    def _start_sound(self):
        """지금 자리부터 소리를 새로 만들어 재생하고 시계를 맞춘다"""
        self.sjob = None
        self.player.stop()
        if not self.playing:
            return
        m, vol = self.v_snd.get(), self.v_vol.get() / 100.0
        self.audio = False
        if m != "끔" and vol > 0:
            self._make_sounds()
            end, tr = self._tracks(m)
            if self.t < end:
                # 소리가 늦게 들리는 만큼 앞선 자리의 소리를 냄 (화면 시계는 그대로)
                self.audio = self.player.play(mix(tr, self.t + self.n_aud.val / 1000.0 * self.speed(), end + 0.5 * self.speed(), self.speed(), vol))
        self.a_t, self.a_spd = self.t, self.speed()
        self.last = time.perf_counter()

    def _tracks(self, m):
        """(소리를 낼 끝 시각, [(시각들, 몇 번째 소리, 소리)])"""
        end = self.span_ab()[1] if self.v_loop.get() else self.d.dur
        cut = lambda v: v[:bisect.bisect_right(v, end)]
        return end, ([(cut(self.nt), self.ni, self.sounds[0])] if m != "내 입력" else []) + (
            [(cut(self.bt), self.bi, self.sounds[1])] if m != "채보" else [])

    def _resound(self):
        """속도·소리·자리가 바뀜: 잠깐 모았다가 한 번만 다시 (끄는 동안 계속 만들지 않게)"""
        if not self.playing:
            return
        self.player.stop()
        self.audio = False
        if self.sjob is not None:
            self.top.after_cancel(self.sjob)
        self.sjob = self.top.after(120, self._start_sound)

    def _on_seek(self, v):
        v = float(v)
        if abs(v - max(0.0, self.t)) < 0.006:   # 재생이 막대를 움직인 것
            return
        self._go(v)

    def _on_wheel(self, e):
        if str(e.widget).startswith(str(self.pc)):
            return self._scroll(e)
        self.nudge(max(-3.0, min(3.0, -e.delta / 120.0)) * -self.WHEEL_PX)

    def nudge(self, px):
        """화면 거리 px만큼 이동 (노트 배속을 바꿔도 화면에서는 늘 같은 거리)"""
        cl = lambda x: max(0.0, min(self.d.dur, x))
        s = px / self.pps
        if self.playing:
            self.t = cl(self.t + s)
            self._resound()
        else:
            self.tgt = cl(self.tgt + s)
            self.gliding = True
            self._schedule()

    def _schedule(self, ms=FRAME_MS):
        if self.job is None:
            self.job = self.top.after(ms, self._tick)

    def _tick(self):
        self.job = None
        now = time.perf_counter()
        if self.playing:
            dt = now - self.last
            self.t += dt * self.speed()
            self.last = now
            if self.audio and self.sjob is None:            # 소리가 실제로 나간 만큼에 화면을 맞춤
                p = self.player.pos()
                if p:
                    a = self.a_t + p * self.a_spd
                    self.t += (a - self.t) * (1.0 if abs(a - self.t) > 0.1 else min(1.0, dt / 0.3))
            if now - self._excl_chk > 0.5:
                self._excl_chk = now
                if self.app.ses.in_song():
                    self.pause()
                else:
                    self._exclude(self._over_gear())
            if self.playing:
                self._step(now)
        elif self.gliding:
            d = self.tgt - self.t
            if abs(d) < 0.0005:
                self.t, self.gliding = self.tgt, False
            else:
                self.t += d * (1.0 - 0.8 ** (min(0.05, now - self.last_g) / 0.0125))
            self.last_g = now
        self._show_pos(now if self.playing else None)
        self.draw()
        if self.playing or self.gliding:
            # 그린 것을 바로 내보내고 모니터의 다음 장에 맞춰 이어 감 → 간격이 고름
            self.top.update_idletasks()
            if self.vsync is not None and self.vsync() == 0 and time.perf_counter() - now > 0.003:
                self._schedule(1)                            # 0이면 update()가 끝나지 않음
            else:
                self._schedule()

    def _step(self, now):
        """재생 중 매번: 끝에 닿았는지"""
        if self.t >= (self.span_ab()[1] if self.v_loop.get() else self.d.dur):
            self.t = min(self.t, self.d.dur)
            self._finish()

    # 떨어지는 노트 그림이 기어 자리 위에 있으면 분석기가 진짜 노트로 볼 수 있다 → 그동안만 이 창을 캡처에서 뺀다
    def _over_gear(self):
        g = self.app.cfg.get("geometry")
        if not g:
            return False
        if int(self.app.cfg.get("monitor", 0) or 0):
            return True
        x, y, w, h = self.top.winfo_rootx(), self.top.winfo_rooty(), self.top.winfo_width(), self.top.winfo_height()
        return x < g["x1"] and x + w > g["x0"] and y < g["judge_y"] + 20 and y + h > g["top"]

    def _exclude(self, on):
        if on == self._excl:
            return
        self._excl = on
        try:
            import ctypes
            from ctypes import wintypes as wt
            f = ctypes.WinDLL("user32").SetWindowDisplayAffinity
            f.argtypes = [wt.HWND, wt.DWORD]
            f(int(self.top.wm_frame(), 16), 0x11 if on else 0)
        except Exception:
            pass

    def close(self):
        self.playing = self.gliding = False
        self.player.stop()
        for j in (self.job, self.sjob):
            if j is not None:
                self.top.after_cancel(j)
        self.job = self.sjob = None
        self.app.cfg.setdefault("ui", {})["replay"] = self._opts()
        try:
            self.app.ctrl.save_cfg()
        finally:
            self.top.destroy()

    def _opts(self):
        """다음에 열 때 그대로 쓸 설정"""
        size = (self.app.cfg["ui"].get("replay") or {}).get("win_size")
        if self.top.state() == "normal":                     # 최대화·최소화한 크기는 기억하지 않음
            size = [self.top.winfo_width(), self.top.winfo_height()]
        return {
            "win_size": size, "speed": self.n_spd.val, "sound": self.v_snd.get(), "vol": self.v_vol.get(),
            "fall": self.n_fall.val, "tap_ms": self.v_th.get(), "kind": self.v_kind.get(), "scale": self.v_scale.get(),
            "shape": self.v_shape.get(), "loop": self.n_loop.val,
            "text": self.v_txt.get(), "audio_ms": self.n_aud.val, "gear_pct": self.n_gear.val, "note_h": self.n_nh.val, "note": self.v_shp.get(),
            "lane_ms": self.v_nms.get(),
            "ind": {"fs_mode": key_of(FS_LB, self.v_fsm.get()), "ms_mode": key_of(MS_LB, self.v_msm.get()),
                    "text_fade": key_of(TF_LB, self.v_tf.get()), "fs": self.fsw[self.v_fsw.get()], "flash_sec": self.n_fl.val,
                    "size": self.n_ts.val, "x": self.n_tx.val, "y": self.n_ty.val, "swap": bool(self.v_swap.get())}}

    # ------------------------------------------------------------ 그리기
    def draw(self):
        cv, d, t = self.cv, self.d, self.t
        W, H = cv.winfo_width(), cv.winfo_height()
        if W < 50 or H < 100 or not hasattr(self, "cum"):
            return
        th = self.v_th.get() / 1000.0
        n = len(d.lanes)
        k = self.k = min(self.n_gear.val / 100.0, (W - 16) / GEAR_W)      # 게임 1px = 화면 k px. 창 높이와는 상관없음
        ww = GEAR_W * k
        x0, lw = (W - ww) / 2.0, ww / n
        rows = 1 + any(c[0] == "S" for c in d.wide) + any(c[0] == "T" for c in d.wide)
        lh = LINE_H * k / 2.0
        jy = H - lh - 6 - 26 * rows
        pps = self.pps = JUDGE_Y * k / (FALL_SEC / self.n_fall.val * self._fall_rate())
        span = (jy + 130 * k) / pps                          # 화면에 보이는 시간
        self.geo = x0, ww, jy
        half = {"L": (x0, x0 + ww / 2), "R": (x0 + ww / 2, x0 + ww)}
        X = {c: (x0 + i * lw, x0 + (i + 1) * lw) for i, c in enumerate(d.lanes)}
        X.update({c: half[c[1]] for c in d.wide})
        F, sh = self.FONT, self.shp
        key = W, H, k, x0, jy
        if key != self.still:                                # 안 움직이는 것은 자리가 바뀔 때만 그림
            self.still = key
            self._draw_still(W, H, X, x0, ww, lw, jy, lh, n)
        sh.begin(jy + lh + 2, self.v_shp.get() == SHAPE_N[1])
        cv.delete("f")                                       # f = 매번 새로 그리는 것
        # 내 입력 중 화면에 보이는 것. 길게 누른 것은 보일 때부터 속을 노트 색으로 옅게 채움 (칸 선·채보보다 먼저 = 뒤에 비침)
        j0, j1 = bisect.bisect_left(self.bt, t - 0.25 - self.maxbar), bisect.bisect_right(self.bt, t + span + 0.05)
        mine = []
        for a, b, ch, e in self._my_bars(j0, j1):
            if b < t - 0.25 or ch not in X:
                continue
            col = HIT if e is None or abs(e) <= self.win else self.fast if e < 0 else self.slow
            xa, xb, p = self._size(ch, X[ch])
            p += 2
            ya = jy - (a - t) * pps
            yb = jy - (b - t) * pps if b - a >= th else ya
            mine.append((xa, yb - p, xb, ya + p, col, a <= t <= b, b - a >= th, ch))
        order = {"S": 0, "T": 1}
        # 층: 0~2 긴 누름의 속, 3~5 채보(사이드 → 트리거 → 일반), 6~7 놓친 노트 테두리, 8~9 내 입력 테두리
        for x_, y_, x2, y2, col, now, lg, ch in mine:
            if lg:
                sh.add(order.get(ch[0], 2), _mix(_note_color(ch, n), CBG, 0.3), ch, x_, y_, x2, y2, 0)

        # 채보: 넓은 노트(사이드 → 트리거)를 먼저, 일반 노트를 위에
        i0, i1 = bisect.bisect_left(self.nt, t - 0.25), bisect.bisect_right(self.nt, t + span + 0.05)
        vis = self._chart(t, i0, i1, X, order, n, jy, pps, lw)
        for s, ch, lg, e in vis:
            if e is not None and s < t - 0.03:          # 친 노트는 판정선에서 사라짐, 놓친 노트는 지나가는 게 보임
                continue
            a, b, h = self._size(ch, X[ch])
            y = jy - (s - t) * pps
            sh.add(3 + order.get(ch[0], 2), _note_color(ch, n), ch, a, y - h, b, y + h, 0)
            if e is None:                                    # 놓친 노트: 노트 색은 그대로, 테두리만
                sh.ring(6, BAD, ch, a, y - h, b, y + h, 4)
        # 내 입력: 테두리. 짧게 누른 건 두께 고정, 길게 누른 건 누른 시간만큼
        on = self._held(mine)
        for x_, y_, x2, y2, col, now, lg, ch in mine:
            sh.ring(8, col, ch, x_, y_, x2, y2, 3 if col == HIT else 4)      # 범위 밖은 조금 굵게
        sh.draw(cv, 0, 3, ("f", "b"))
        cv.tag_lower("b")                                    # 긴 누름의 속은 칸 선 뒤로
        sh.draw(cv, 3, 99, "f")
        for ch, (r, x, c0, c1) in self.btns.items():
            if (ch in on) != (ch in self.lit):
                cv.itemconfigure(r, fill=c1 if ch in on else c0)
                cv.itemconfigure(x, fill="#06241c" if ch in on else "#7d8798")
        self.lit = set(on)
        # 방금 지나간 노트의 오차: 범위 밖은 크게, 안은 옅게
        for s, ch, lg, e in self._passed(t, vis) if self.v_nms.get() else ():
            dt = t - s
            if e is None or not 0.0 <= dt <= 0.3:
                continue
            a, b = X[ch]
            out = abs(e) > self.win
            cv.create_text((a + b) / 2, jy - 32 * k - dt * 60, text=signed(e, 0), font=self._f(F, 13 if out else 9, "bold"),
                           fill=(self.fast if e < 0 else self.slow) if out else "#8b96a6", tags="f")
        if self.v_txt.get() != "끔":
            self._judge_text()
        s = "%d:%04.1f / %d:%02d" % (max(0.0, t) // 60, max(0.0, t) % 60, d.dur // 60, d.dur % 60)
        if s != self.shown_t:
            self.shown_t = s
            self.lbl_t.configure(text=s)
        self._show_live(t)

    def _r(self, *a, tags="f", **kw):
        return self.cv.create_rectangle(*a, tags=tags, **kw)

    def _draw_still(self, W, H, X, x0, ww, lw, jy, lh, n):
        """칸 선, 판정선, 판정선 아래 버튼 (버튼 색만 누를 때 바뀜)"""
        cv, rect = self.cv, self._r
        cv.delete("all")
        v = []
        for i in range(1, n):                                # 안쪽 칸 선은 한 줄로 이어 그림 (화면 밖에서 이음)
            v += [(x0 + i * lw, -9), (x0 + i * lw, H + 9)][::1 if i % 2 else -1]
        if n > 1:
            cv.create_line(v, fill="#1f242c")
        for x in (x0, x0 + ww):
            cv.create_line(x, 0, x, H, fill="#c9d3e0", width=2)
        rect(x0, jy - lh, x0 + ww, jy + lh, fill="#e8c93c", width=0, tags="")
        rect(x0, jy - 1, x0 + ww, jy + 1, fill="#7a6412", width=0, tags="")      # 정확한 판정 자리
        rect(x0 + 1, jy + lh + 2, x0 + ww - 1, H, fill=CBG, width=0, tags="top")      # 지나간 노트를 가림
        self.btns, self.lit, y = {}, set(), jy + lh + 5
        for grp in (self.d.lanes, [c for c in self.d.wide if c[0] == "S"], [c for c in self.d.wide if c[0] == "T"]):
            for ch in grp:
                a, b = X[ch]
                c0, c1 = "#27303b", "#7ff0d0"
                if ch[0] != "L":                             # 사이드·트리거 칸은 그 노트 색을 어둡게, 누르는 동안 밝게
                    c1 = _note_color(ch, n)
                    c0 = _mix(c1, CBG, 0.24)
                self.btns[ch] = (rect(a + 4, y, b - 4, y + 20, fill=c0, width=0, tags="top"),
                                 cv.create_text((a + b) / 2, y + 10, text=ch, fill="#7d8798", font=(self.FONT, 8), tags="top"), c0, c1)
            y += 26 if grp else 0

    def _warm(self):
        """첫 노트를 칠 때 멈칫하지 않게: 그때 처음 쓰는 글꼴과 ms 글자 그림을 재생 전에 한 번 만들어 둠"""
        if self.warm == self.n_ts.val or self.v_txt.get() == "끔":
            return
        self.warm = self.n_ts.val
        now = time.perf_counter() * 1000.0
        ids = [self.cv.create_text(-500, 40, text="+-0123456789", font=self._f(self.FONT, p, "bold"), tags="f") for p in (9, 13)]
        for e in (0.0, -200.0, 200.0):
            self._judge_text([(now, self.t, self.d.lanes[0], e)])
        for i in ids:
            self.cv.coords(i, 100, 40)
        self.top.update_idletasks()                          # 화면에 한 번 그려야 글자 모양까지 준비됨. 바로 다음 장에서 지워짐
        self.jt = None, 0.0, None

    def _f(self, *font):
        """글꼴 이름 그대로. 매번 다 지우고 다시 그리므로 붙잡아 두지 않으면 큰 글꼴을 매번 새로 만들어 느려짐"""
        if font not in self.kept:
            if len(self.kept) > 40:                          # 크기를 이리저리 바꿔 봤을 때
                self.kept.clear()
                self.keep.delete("txt")
            self.kept.add(font)
            self.keep.create_text(0, 0, text="0", font=font, tags="txt")
        return font

    def _size(self, ch, ab):
        """노트의 (왼쪽, 오른쪽, 두께의 절반) 화면 px. 네모도 동그라미도 칸에 꽉 참 (동그라미는 칸 폭이 지름)"""
        a, b, h = ab[0] + 1, ab[1] - 1, NOTE_H[ch[0]] * self.k * self.n_nh.val / 200.0
        if ch[0] == "L" and self.v_shp.get() == SHAPE_N[1]:
            h = (b - a) / 2.0 * self.n_nh.val / 100.0
        return a, b, h

    # 무엇을 그릴지: 보기에서는 기록 그대로
    def _fall_rate(self):
        return 1.0

    def _my_bars(self, j0, j1):
        return self.d.bars[j0:j1]

    def _chart(self, t, i0, i1, X, order, n, jy, pps, lw):
        return self.d.notes[i0:i1]

    def _held(self, mine):
        """지금 누르고 있는 채널들"""
        return {v[7] for v in mine if v[5]}

    def _passed(self, t, vis):
        """방금 지나가 오차를 띄울 노트들"""
        return vis

    def _show_live(self, t):
        k = bisect.bisect_right(self.nt, t)
        c, f, s_, mi, sm = (v[k] for v in self.cum)
        hit = int(c + f + s_)
        s = "지나간 노트 %d  ·  100%% 안 %d  ·  빨리 %d  ·  늦게 %d\n놓침 %d  ·  노트 없는 입력 %d  ·  평균 %sms" % (
            k, c, f, s_, mi, self.cum_x[bisect.bisect_right(self.bt, t)], signed(sm / hit if hit else 0.0))
        if s != self.live["text"]:                           # 같은 글을 다시 넣으면 창 배치를 또 계산함
            self.live.configure(text=s)

    def _recent(self, now, look, spd):
        """look초 안에 친 것: [(누른 시각 ms, 곡 시각, 채널, 오차)]"""
        return [(now - (self.t - s - (e or 0.0) / 1000.0) / spd * 1000.0, s, ch, e) for s, ch, lg, e in self.d.notes[
            bisect.bisect_left(self.nt, self.t - look):bisect.bisect_right(self.nt, self.t + 0.3)]]

    def _judge_text(self, got=None):
        """막대를 끈 인디케이터와 똑같은 FAST/SLOW·ms 글자. 무엇을 띄울지(IndModel)와 그림(render)은 인디케이터 것을 그대로 쓰고,
        기준·크기·색·머무는 시간·자리는 이 창의 옵션(처음에는 인디케이터 설정과 같음)을 따른다. 재생 속도와 상관없이 실제 시간만큼 떠 있음"""
        from .ind_render import base_size, render, to_png
        from .ind_state import IndModel, limits, opts_of
        app, live = self.app, self.app.cfg
        fs = self.fsw[self.v_fsw.get()] or self.win
        io, ts = dict(live.get("indicator") or {}), self.n_ts.val / 100.0
        io.update(bar=False, fs_mode=key_of(FS_LB, self.v_fsm.get()), ms_mode=key_of(MS_LB, self.v_msm.get()), text_scale=ts,
                  flash_sec=self.n_fl.val, text_fade=key_of(TF_LB, self.v_tf.get()), swap_colors=bool(self.v_swap.get()),
                  width_frac=max(float(io.get("width_frac", 0.45)), 0.35 * ts))      # 글자를 키워도 폭에 막히지 않게
        cfg = dict(live, judge_setting_ms=0, calib_ms=0, window_ms=self.win, fs_ms=fs, auto_center=False, indicator=io)
        lim = min([fs] + [x for x in limits(cfg, fs) if x is not None])
        o = opts_of(cfg)
        now, spd = time.perf_counter() * 1000.0, self.speed()
        look = max(float(o["seconds"]), float(o["flash_sec"])) * spd + 0.3
        items, fl = [], []
        for at, s, ch, e in got or self._recent(now, look, spd):
            if e is None or at > now:
                continue
            items.append((at, s * 1000.0, e, None))
            if abs(e) > lim:
                fl.append(("fast" if e < 0 else "slow", at, e, app.ses.flash_side(self.d.mode, ch)))
        items.sort()
        sig = (items[-1][1:3] if items else None, len(items), len(fl))
        if self.playing and sig == self.jt[0] and now - self.jt[1] < 33.0:      # 흐려지기만 할 때는 33ms마다 (인디케이터와 같음)
            if self.jt[2]:
                self.cv.create_image(*self.jt[2], image=self._txt_img, anchor="nw", tags="f")
            return
        self.jt = sig, now, None

        class Ses:                                           # IndModel이 보는 만큼만
            disp, disp_rev, song_t0, flashes = items, 0, -1e18, fl
            fs_range = staticmethod(lambda: fs)
            recent_presses = staticmethod(lambda since: [i for i in items if i[0] >= since])
        f = IndModel().frame(cfg, Ses, force=True)
        if not f["fl"] and f["last"] is None:
            return
        w, h = base_size(cfg)
        img = render(w, h, f["vis"], f["R"], f["fs"], f["win"], f["fl"], f["o"], fl_ms=f["FL"], last=f["last"],
                     n_main=max(1, f["n_main"]), avg=f["avg"])
        # 투명 그림은 Tk가 느리게 그린다 → 글자가 있는 부분만 잘라 쓰고, 그림이 그대로면 앞의 것을 다시 씀
        a = img.px[..., 3] > 0.004
        if not a.any():
            return
        ys, xs = np.flatnonzero(a.any(1)), np.flatnonzero(a.any(0))
        ya, yb, xa, xb = int(ys[0]), int(ys[-1]) + 1, int(xs[0]), int(xs[-1]) + 1
        img.px = img.px[ya:yb, xa:xb]
        png = to_png(img)
        if png != self._txt_png:
            self._txt_png = png
            self._txt_img = tk.PhotoImage(master=self.cv, data=png)              # 그림을 붙잡아 두어야 보임
        x0, ww, jy = self.geo
        cy = max(h / 2.0, jy - self.n_ty.val * self.k)
        at = x0 + ww / 2.0 + self.n_tx.val * self.k - w / 2.0 + xa, cy - h / 2.0 + ya
        self.jt = sig, now, at
        self.cv.create_image(*at, image=self._txt_img, anchor="nw", tags="f")


def window_class():
    from .edition import is_personal
    if is_personal():
        from .practice import PracticeWindow
        return PracticeWindow
    return ReplayWindow


def open_song(app, sg, cfg, name="", report=None):
    """기록의 곡 하나를 리플레이 창으로"""
    return _open(app, lambda: from_song(sg, cfg, name, report))


def open_src(app, src):
    """session_src로 잡아 둔 곡을 리플레이 창으로"""
    return _open(app, lambda: build(*src, "방금 친 곡"))


def open_last(app):
    """방금 끝난 곡을 리플레이 창으로"""
    if app.ses.in_song():
        messagebox.showinfo("리플레이", "곡이 끝나고 결과 화면을 읽은 뒤에 볼 수 있어요.")
        return None
    return _open(app, lambda: from_session(app.ses))


def _open(app, make):
    """노트 정리에 1초쯤 걸리므로 따로 계산하고, 다 되면 창을 띄운다. 반환: {"win": 창 또는 None, "done": 끝났는지}"""
    import threading
    job, res = {"win": None, "done": False}, {}
    if getattr(app, "_replay_busy", False):              # 단추를 여러 번 눌러도 하나만
        return None
    app._replay_busy = True

    def work():
        try:
            res["d"] = make()
        except Exception as ex:
            res["err"] = ex

    th = threading.Thread(target=work, daemon=True)

    def wait():
        if th.is_alive():
            app.root.after(30, wait)
            return
        app._replay_busy = False
        job["done"] = True
        app.set_status(msg="")
        if "err" in res:
            messagebox.showerror("리플레이", "만들지 못했어요: %r" % (res["err"],))
        elif res.get("d") is None:
            messagebox.showinfo("리플레이", "보여 줄 곡이 없어요. 한 곡을 끝까지 친 뒤에 누르거나, 저장한 기록을 골라 주세요.")
        else:
            job["win"] = window_class()(app, res["d"])

    app.set_status(msg="리플레이를 만드는 중…")
    th.start()
    app.root.after(30, wait)
    return job
