"""대기실에서 고른 버튼(4B · 5B · 6B · 8B · 옵저버)과 래더 대기화면의 버튼을 읽음. DM Note 키 탭을 미리 바꾸는 데 씀.
게임 메모리는 읽지 않고 화면의 그 칸만 봄 (게임이 앞에 있고 곡을 치는 중이 아닐 때만)"""
import base64
import ctypes
import zlib
from ctypes import wintypes as wt

import cv2
import numpy as np

SHIFT = (0, 20)                        # 칸의 가로 자리: 오픈매치 / 프리스타일
BOX = (62, 116, 579, 216)              # 1080p 기준 칸 (숫자가 칸 위로 튀어나온 만큼 더 봄)
LADDER = (869, 318, 1052, 954)         # 래더 대기화면 가운데의 곡 칸 3개 (라운드마다 하나씩 열림)
LADDER_Y = (0, 300, 600)
NAMES = ("4B", "5B", "6B", "8B", "OBS")
HUE = {"4B": (66, 89), "5B": (90, 107), "6B": (7, 24), "8B": (108, 128), "OBS": (145, 178)}      # 칸 색 (OpenCV 색상값)
_T = np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode("eNptkDFuAyEQRWdFQROJI3CTzLW2WAFRii1zhL3KWi72GqRyaaQUYAnNz2A7iiKF4gkN6P0P5NLUiJNpFJNrhOSbqSnM9kh99utbmdmueV7sBx4rokLIJpp/4ZAhDp8Qj1MhT1MhJlOJYdAYZ8iLyxTJ3OcD9ovC4i7owIHiRePJJ6s1yOWpj0qFwmPvRS1R70ncrjl2g52fqHsMahHGCc1BFfoc9eEdnbcjh2AvT7A7o3skFMYKCfaPSmy9yWja1cK7WmJ2mO7tb10F++tirvo7E/5BHacjY/vJsKJdvgGhEb0J")), np.uint8)).reshape(5, 28, 20).astype(bool)


def read_tile(t, why=None):
    """칸 그림(BGR) → "4B"·"5B"·"6B"·"8B"·"OBS" 또는 None. 큰 첫 글자의 모양·자리와 칸 색이 다 맞을 때만"""
    t = cv2.resize(t, (517, 100), interpolation=cv2.INTER_AREA)
    h = cv2.cvtColor(t, cv2.COLOR_BGR2HSV)
    w = ((t.min(axis=2) > 185) & (h[..., 1] < 60)).astype(np.uint8)[:, :100]
    n, _, st, _ = cv2.connectedComponentsWithStats(w, connectivity=4)
    big = [s for s in st[1:] if s[3] >= 65 and 35 <= s[2] <= 80 and s[0] < 40 and s[4] >= 1200]
    if len(big) != 1:
        return None
    x, y, bw, bh = big[0][:4]
    g = cv2.resize(w[y:y + bh, x:x + bw] * 255, (20, 28), interpolation=cv2.INTER_AREA) > 128
    sc = [(g & a).sum() / max(1.0, float((g | a).sum())) for a in _T]
    k = int(np.argmax(sc))
    b = h[16:]                             # 숫자가 튀어나온 윗부분을 뺀 칸
    m = (b[..., 1] > 90) & (b[..., 2] > 50)
    lo, hi = HUE[NAMES[k]]
    col = float(((b[..., 0] >= lo) & (b[..., 0] <= hi) & m).mean())
    if why is not None:
        why.append((NAMES[k], [round(float(v), 2) for v in sc], round(float(m.mean()), 2), round(col, 2), (int(x), int(y), int(bw), int(bh))))
    return NAMES[k] if sc[k] > 0.7 and m.mean() > 0.5 and col > 0.25 else None


def grab(x, y, w, h):
    """화면의 한 칸만 (BGR)"""
    u, g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    vp, ci = ctypes.c_void_p, ctypes.c_int
    u.GetDC.restype, u.GetDC.argtypes, u.ReleaseDC.argtypes = vp, [vp], [vp, vp]
    g.CreateCompatibleDC.restype, g.CreateCompatibleDC.argtypes = vp, [vp]
    g.CreateCompatibleBitmap.restype, g.CreateCompatibleBitmap.argtypes = vp, [vp, ci, ci]
    g.SelectObject.restype, g.SelectObject.argtypes = vp, [vp, vp]
    g.BitBlt.argtypes = [vp, ci, ci, ci, ci, vp, ci, ci, ctypes.c_uint32]
    g.GetDIBits.argtypes = [vp, vp, ctypes.c_uint, ctypes.c_uint, vp, vp, ctypes.c_uint]
    g.DeleteObject.argtypes = g.DeleteDC.argtypes = [vp]
    sdc = u.GetDC(None)
    mdc = g.CreateCompatibleDC(sdc)
    bmp = g.CreateCompatibleBitmap(sdc, w, h)
    old = g.SelectObject(mdc, bmp)
    try:
        if not g.BitBlt(mdc, 0, 0, w, h, sdc, x, y, 0x00CC0020):
            return None
        g.SelectObject(mdc, old)
        bi = (ctypes.c_int32 * 10)(40, w, -h, 1 | (32 << 16), 0, 0, 0, 0, 0, 0)
        buf = np.empty((h, w, 4), np.uint8)
        if not g.GetDIBits(mdc, bmp, 0, h, buf.ctypes.data_as(vp), ctypes.byref(bi), 0):
            return None
        return np.ascontiguousarray(buf[:, :, :3])
    finally:
        g.SelectObject(mdc, old)
        g.DeleteObject(bmp)
        g.DeleteDC(mdc)
        u.ReleaseDC(None, sdc)


def look():
    """지금 대기실이면 고른 버튼, 아니면 None"""
    from .gamewin import game_info
    i = game_info()
    if not i or not i["front"] or not i["rect"]:
        return None
    x0, y0, x1, y1 = i["rect"]
    if x1 - x0 < 640 or abs((x1 - x0) * 9.0 / 16.0 - (y1 - y0)) > 4:       # 16:9일 때만 칸 자리를 앎
        return None
    k = (x1 - x0) / 1920.0
    a, b, c, e = [int(round(v * k)) for v in BOX]
    t = grab(x0 + a, y0 + b, c - a + int(round(SHIFT[-1] * k)), e - b)
    v = None if t is None else read_any(t, k, c - a)
    if v:
        return v
    a, b, c, e = [int(round(q * k)) for q in LADDER]
    t = grab(x0 + a, y0 + b, c - a, e - b)
    return None if t is None else read_ladder(t)


def read_ladder(t):
    """래더 곡 칸 3개 그림 → 가장 아래에 열린 칸의 버튼"""
    t = cv2.resize(t, (549, 1908), interpolation=cv2.INTER_AREA if t.shape[1] > 549 else cv2.INTER_CUBIC)      # 1080p의 3배
    for y in reversed(LADDER_Y):
        v = read_band(t[3 * y:3 * y + 108])
        if v:
            return v
    return None


def read_band(t, why=None):
    """곡 그림 아래의 띠 (549x108): 왼쪽에 흰 5B 같은 글자, 띠는 버튼 색, 바로 아래는 흰 테두리"""
    h = cv2.cvtColor(t, cv2.COLOR_BGR2HSV)
    if (t[86:106, 20:530].min(axis=2) > 170).mean(axis=1).max() < 0.8:          # 흰 테두리 줄
        return None
    p = h[10:84, 130:250]                       # 글자와 난이도 칸 사이의 띠 색
    m = (p[..., 1] > 90) & (p[..., 2] > 50)
    if m.mean() < 0.6:
        return None
    w = ((t.min(axis=2) > 165) & (h[..., 1] < 80)).astype(np.uint8)[6:84, 12:140]
    n, _, st, _ = cv2.connectedComponentsWithStats(w, connectivity=4)
    big = sorted([q for q in st[1:] if 36 <= q[3] <= 66 and 14 <= q[2] <= 50], key=lambda q: q[0])
    if len(big) != 2 or abs(int(big[0][1]) - int(big[1][1])) > 6 or not 12 <= big[0][0] + 12 <= 50:           # 숫자와 B 두 글자
        return None
    x, y, bw, bh = big[0][:4]
    g = cv2.resize(w[y:y + bh, x:x + bw] * 255, (20, 28), interpolation=cv2.INTER_AREA) > 128
    sc = [(g & a).sum() / max(1.0, float((g | a).sum())) for a in _T[:4]]
    k = int(np.argmax(sc))
    lo, hi = HUE[NAMES[k]]
    col = float(((p[..., 0] >= lo) & (p[..., 0] <= hi) & m).mean())
    if why is not None:
        why.append((NAMES[k], [round(float(v), 2) for v in sc], round(col, 2), [list(map(int, q)) for q in big]))
    return NAMES[k] if sc[k] > 0.65 and col > 0.4 else None


def read_any(t, k, w):
    for s in SHIFT:
        o = int(round(s * k))
        v = read_tile(t[:, o:o + w])
        if v:
            return v
    return None


def game_fg():
    """게임이 지금 쓰고 있는 창인지 (알트탭해서 다른 창을 누르면 False)"""
    from .gamewin import TITLE
    u = ctypes.WinDLL("user32")
    u.GetForegroundWindow.restype, u.GetWindowTextW.argtypes = wt.HWND, [wt.HWND, wt.LPWSTR, ctypes.c_int]
    b = ctypes.create_unicode_buffer(256)
    h = u.GetForegroundWindow()
    if h:
        u.GetWindowTextW(h, b, 256)
    return b.value.strip() == TITLE
