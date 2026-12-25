"""기어 위에 겹쳐 띄우는 EARLY/LATE 인디케이터 (투명, 클릭 통과).

투온 방식: 최근 몇 초 동안 친 노트만 가는 세로선으로 찍히고, 시간이 지나면 흐려지다 사라진다.
친 노트는 모두 노란색(가장 최근 노트는 더 굵고 길게), 정중앙은 두꺼운 흰 선, 아래 작은 삼각형 = 지금 보이는 점들의 평균 위치.
범위 밖으로 친 순간에만 막대 위에 EARLY / LATE 글자가 잠깐 뜬다 (안 친 노트에는 안 뜸).

v0.3.6: Windows 레이어드 창(UpdateLayeredWindow)으로 픽셀마다 반투명하게 그린다 (ind_render.py).
선이 겹칠수록 진해지고, 빈 곳은 완전히 비친다. 실패하면 예전 tkinter 투명색 방식으로 자동 전환.
"""
from __future__ import annotations

import tkinter as tk

KEY = "#010203"            # 투명 처리할 배경색
from .ind_render import MARK, OUT, NEW      # 친 노트 선 색 (모두 노랑)
FONT = "Malgun Gothic"


class _Layered:
    """UpdateLayeredWindow로 premultiplied BGRA 그림을 창에 올린다 (Windows 전용)."""

    def __init__(self, hwnd):
        import ctypes
        from ctypes import wintypes as wt
        self.ct, self.wt = ctypes, wt
        u = ctypes.WinDLL("user32", use_last_error=True)
        g = ctypes.WinDLL("gdi32", use_last_error=True)

        class BIH(ctypes.Structure):
            _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                        ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                        ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]

        class BF(ctypes.Structure):
            _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                        ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]

        self.BIH, self.BF = BIH, BF
        vp = ctypes.c_void_p
        u.GetDC.argtypes = [vp]; u.GetDC.restype = vp
        u.ReleaseDC.argtypes = [vp, vp]; u.ReleaseDC.restype = ctypes.c_int
        u.UpdateLayeredWindow.argtypes = [vp, vp, ctypes.POINTER(wt.POINT), ctypes.POINTER(wt.SIZE), vp,
                                          ctypes.POINTER(wt.POINT), wt.DWORD, ctypes.POINTER(BF), wt.DWORD]
        u.UpdateLayeredWindow.restype = wt.BOOL
        g.CreateCompatibleDC.argtypes = [vp]; g.CreateCompatibleDC.restype = vp
        g.CreateDIBSection.argtypes = [vp, vp, wt.UINT, ctypes.POINTER(vp), vp, wt.DWORD]
        g.CreateDIBSection.restype = vp
        g.SelectObject.argtypes = [vp, vp]; g.SelectObject.restype = vp
        g.DeleteObject.argtypes = [vp]; g.DeleteObject.restype = wt.BOOL
        g.DeleteDC.argtypes = [vp]; g.DeleteDC.restype = wt.BOOL
        self.u, self.g, self.hwnd = u, g, vp(hwnd)
        self.size = None
        self.mdc = self.bmp = self.old = None
        self.bits = vp()

    def _alloc(self, w, h):
        self.free()
        ct = self.ct
        scr = self.u.GetDC(None)
        self.mdc = self.g.CreateCompatibleDC(scr)
        bi = self.BIH()
        bi.biSize = ct.sizeof(self.BIH)
        bi.biWidth, bi.biHeight = w, -h                 # 위에서 아래로
        bi.biPlanes, bi.biBitCount, bi.biCompression = 1, 32, 0
        self.bits = ct.c_void_p()
        self.bmp = self.g.CreateDIBSection(scr, ct.byref(bi), 0, ct.byref(self.bits), None, 0)
        self.u.ReleaseDC(None, scr)
        if not self.bmp or not self.bits:
            raise OSError("CreateDIBSection failed")
        self.old = self.g.SelectObject(self.mdc, self.bmp)
        self.size = (w, h)

    def show(self, bgra):
        h, w = bgra.shape[:2]
        if self.size != (w, h):
            self._alloc(w, h)
        ct, wt = self.ct, self.wt
        ct.memmove(self.bits, bgra.ctypes.data, w * h * 4)
        scr = self.u.GetDC(None)
        bf = self.BF(0, 0, 255, 1)                      # AC_SRC_OVER, AC_SRC_ALPHA
        ok = self.u.UpdateLayeredWindow(self.hwnd, scr, None, ct.byref(wt.SIZE(w, h)), self.mdc,
                                        ct.byref(wt.POINT(0, 0)), 0, ct.byref(bf), 2)   # ULW_ALPHA
        self.u.ReleaseDC(None, scr)
        if not ok:
            raise OSError("UpdateLayeredWindow failed (%d)" % ct.get_last_error())

    def free(self):
        try:
            if self.mdc:
                if self.old:
                    self.g.SelectObject(self.mdc, self.old)
                self.g.DeleteDC(self.mdc)
            if self.bmp:
                self.g.DeleteObject(self.bmp)
        except Exception:
            pass
        self.mdc = self.bmp = self.old = None
        self.size = None


def _mix(c, f):
    """색 c를 배경 쪽으로 f(0~1)만큼 흐리게. 0 = 원색"""
    return "#%02x%02x%02x" % tuple(int(v * (1 - f) + 6 * f) for v in c)


from .ind_state import IndModel, opts_of, side_w
from .ind_render import nice_step as _nice_step


class Indicator:
    def __init__(self, root, cfg, session):
        self.root, self.cfg, self.ses = root, cfg, session
        self.top = None
        self._last_key = None
        self.model = IndModel(track_latency=True, slide_ms=0.0)    # 무엇을 그릴지 (OBS 브라우저 소스와 같은 계산)
        self.moving = False
        self.on_moved = None          # 이동이 끝났을 때 호출 (캡처 재시작 등)
        self.on_save = None           # 설정 저장
        self.layer = None             # _Layered (반투명 모드일 때)
        self._pic = None              # 마지막으로 그린 (그림, 픽셀): 화살표만 움직일 때 다시 씀
        self._alpha_failed = False

    # ------------------------------------------------------------ 창
    def ensure(self):
        o = opts_of(self.cfg)
        g = self.cfg.get("geometry")
        if not o["enabled"] or not g:
            self.close()
            return False
        from .capture import indicator_rect
        rect = indicator_rect(self.cfg)
        if self.top is not None and rect == self._last_key:
            return True
        self.close()
        x, y, w, h = rect
        t = tk.Toplevel(self.root)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        use_alpha = o.get("render", "alpha") != "classic" and not self._alpha_failed
        if not use_alpha:
            try:
                t.attributes("-transparentcolor", KEY)
            except Exception:
                pass
        t.configure(bg=KEY)
        t.geometry("%dx%d+%d+%d" % (w, h, x, y))
        self.cv = tk.Canvas(t, width=w, height=h, bg=KEY, highlightthickness=0)
        self.cv.pack()
        self.top, self.w, self.h = t, w, h
        self._last_key = rect
        self.model.invalidate()
        t.update_idletasks()
        self._set_click_through(not self.moving)
        if use_alpha:
            try:
                self.layer = _Layered(self._hwnd())
            except Exception:
                self._alpha_fail()
                return False            # 다음 갱신 때 예전 방식으로 새로 만듦
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._drag)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<MouseWheel>", self._wheel)
        for k in ("Left", "Right", "Up", "Down"):
            self.cv.bind("<%s>" % k, self._nudge)
            self.cv.bind("<Shift-%s>" % k, self._nudge)
        return True

    def _hwnd(self):
        import ctypes
        u = ctypes.WinDLL("user32")
        u.GetParent.argtypes = [ctypes.c_void_p]
        u.GetParent.restype = ctypes.c_void_p
        return u.GetParent(self.top.winfo_id()) or self.top.winfo_id()

    def _alpha_fail(self):
        """반투명 창이 안 되는 환경 → 예전 방식으로 다시 만든다"""
        self._alpha_failed = True
        if self.layer is not None:
            self.layer.free()
        self.layer = None
        # 반투명 방식으로 그려진 창은 마지막 그림이 그대로 남으므로, 창을 닫고 예전 방식으로 새로 만든다
        try:
            self.close()
        except Exception:
            pass
        self._last_key = None
        self.model.invalidate()

    def _set_click_through(self, on):
        try:
            import ctypes
            u = ctypes.windll.user32
            hwnd = self._hwnd()
            GWL_EXSTYLE = -20
            st = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
            st |= 0x80000 | 0x80               # 레이어드 + 작업표시줄 숨김
            if on:
                st |= 0x20 | 0x08000000        # 클릭 통과 + 포커스 안 가져감
            else:
                st &= ~(0x20 | 0x08000000)
            u.SetWindowLongW(hwnd, GWL_EXSTYLE, st)
        except Exception:
            pass

    # ------------------------------------------------------------ 이동 모드
    def set_moving(self, on):
        self.moving = bool(on)
        if self.ensure():
            self._set_click_through(not self.moving)
            self.update(force=True)
        if not on and self.on_moved:
            self.on_moved()

    def _lift(self):
        """글자가 커서 창을 위로 늘린 만큼 (저장 위치는 기본 글자 크기 기준)"""
        from .capture import indicator_size
        return indicator_size(opts_of(self.cfg))[2]

    SNAP_PX = 24     # 막대 가운데가 기어 가운데에서 이만큼 안쪽이면 딱 붙인다

    def _snap_x(self, nx):
        """막대 가운데가 기어(플레이 영역) 가운데 근처면 정확히 가운데로"""
        g = self.cfg.get("geometry")
        if not g:
            return nx
        gx = (g["x0"] + g["x1"]) / 2.0
        if abs(nx + self.w / 2.0 - gx) <= self.SNAP_PX:
            return int(round(gx - self.w / 2.0))
        return nx

    def _press(self, ev):
        if self.moving:
            self._drag0 = (ev.x_root, ev.y_root, self.top.winfo_x(), self.top.winfo_y())
            try:
                self.cv.focus_force()          # 방향키로 미세 조정할 수 있게
            except Exception:
                pass

    def _drag(self, ev):
        if self.moving and getattr(self, "_drag0", None):
            x0r, y0r, wx, wy = self._drag0
            nx, ny = wx + ev.x_root - x0r, wy + ev.y_root - y0r
            self.top.geometry("+%d+%d" % (self._snap_x(nx), ny))

    def _nudge(self, ev):
        """이동 모드에서 방향키: 1px, Shift+방향키: 10px"""
        if not self.moving or self.top is None:
            return
        step = 10 if (ev.state & 0x0001) else 1
        dx = {"Left": -step, "Right": step}.get(ev.keysym, 0)
        dy = {"Up": -step, "Down": step}.get(ev.keysym, 0)
        nx, ny = self.top.winfo_x() + dx, self.top.winfo_y() + dy
        self.top.geometry("+%d+%d" % (nx, ny))
        io = self.cfg.setdefault("indicator", {})
        io["x"] = nx + self.w / 2.0
        io["y"] = ny + self._lift()
        from .capture import indicator_rect
        self._last_key = indicator_rect(self.cfg)   # 창을 새로 만들지 않고 그대로 (포커스 유지)
        if self.on_save:
            self.on_save()
        return "break"

    def _release(self, ev):
        if self.moving and getattr(self, "_drag0", None):
            io = self.cfg.setdefault("indicator", {})
            io["x"] = self.top.winfo_x() + self.w / 2.0
            io["y"] = self.top.winfo_y() + self._lift()
            self._drag0 = None
            self._last_key = None            # 새 위치로 다시 만든다
            if self.on_save:
                self.on_save()

    def _wheel(self, ev):
        if not self.moving:
            return
        io = self.cfg.setdefault("indicator", {})
        o = opts_of(self.cfg)
        if io.get("x") is None:              # 기본 위치였다면 현재 위치를 고정값으로 저장
            io["x"] = self.top.winfo_x() + self.w / 2.0
            io["y"] = self.top.winfo_y() + self._lift()
        io["width_frac"] = round(max(0.2, min(1.5, float(o["width_frac"]) + (0.05 if ev.delta > 0 else -0.05))), 2)
        self.update(force=True)
        if self.on_save:
            self.on_save()

    def reset_width(self):
        """막대 폭을 기본값으로 (가운데 위치는 그대로)"""
        from .config import DEFAULTS
        io = self.cfg.setdefault("indicator", {})
        io["width_frac"] = DEFAULTS["indicator"]["width_frac"]
        self.update(force=True)
        if self.on_save:
            self.on_save()
        if self.on_moved:
            self.on_moved()

    def reset_position(self):
        io = self.cfg.setdefault("indicator", {})
        io["x"] = None
        io["y"] = None
        self.update(force=True)
        if self.on_save:
            self.on_save()
        if self.on_moved:
            self.on_moved()

    def close(self):
        if self.layer is not None:
            self.layer.free()
            self.layer = None
        if self.top is not None:
            try:
                self.top.destroy()
            except Exception:
                pass
        self.top = None
        self._pic = None
        self._last_key = None

    # ------------------------------------------------------------ 그리기
    def update(self, force=False):
        # 새로 찍을 것이 없으면 창 위치 계산도 하지 않고 바로 끝낸다 (매 ms 불림)
        if not force and not self.moving and self.top is not None and self.model.idle(self.ses):
            return
        if not self.ensure():
            return
        fr = self.model.frame(self.cfg, self.ses, force=force, moving=self.moving)
        if fr is None:
            return
        if "arrow" in fr:
            if self.layer is not None and self._pic is not None:
                from .ind_render import move_arrow
                try:
                    move_arrow(self._pic[0], self._pic[1], fr["avg"])
                    self.layer.show(self._pic[1])
                except Exception:
                    self._alpha_fail()
            return
        o, vis, fl, last = fr["o"], fr["vis"], fr["fl"], fr["last"]
        fs, win, FL, span, nm = fr["fs"], fr["win"], fr["FL"], fr["span"], max(1, fr["n_main"])
        if self.layer is not None:
            try:
                from .ind_render import render
                old, self._pic = self._pic, None
                img = render(self.w, self.h, vis, fr["R"], fs, win, fl, o,
                             moving=self.moving, fl_ms=FL, last=last, n_main=nm, avg=fr["avg"],
                             buf=old[0].px if old is not None else None)
                px = img.bgra_premul()
                if not px[..., 3].any():
                    # 완전히 빈 그림은 창에 반영이 안 되고 마지막 글자가 남아 있는 경우가 있음
                    # (막대를 끄면 글자가 사라진 뒤 그림이 완전히 비게 됨) → 안 보이는 점 하나를 남겨 확실히 지움
                    px[0, 0, 3] = 1
                self.layer.show(px)
                self._pic = (img, px) if hasattr(img, "arrow") else None
                return
            except Exception:
                self._alpha_fail()
                return                  # 다음 갱신 때 예전 방식 창으로 새로 만들어 그림
        cv, W, H = self.cv, self.w, self.h
        cv.delete("all")
        if self.moving:
            cv.create_rectangle(1, 1, W - 2, H - 2, outline="#ffd166", dash=(4, 3), width=2, fill="#20232b")
            cv.create_text(W / 2, H - 5, text="드래그 = 이동 · 휠 = 폭", fill="#ffd166", font=(FONT, 8, "bold"))
        R = fr["R"]
        side_px = side_w(o)                 # 양옆 FAST/SLOW 글자 자리
        pad = side_px + 6
        x0, x1 = pad, W - pad

        def X(v):
            v = max(-R, min(R, v))
            return x0 + (v + R) / (2 * R) * (x1 - x0)
        mid = H * 0.62                      # 막대 높이 (위쪽은 EARLY/LATE 글자 자리)
        bar = bool(o.get("bar", True))
        n = len(vis)
        if bar:
            # 가운데 띠 = FAST/SLOW 범위 (화면에서 항상 같은 길이)
            cv.create_line(X(-R), mid, X(R), mid, fill="#3d424c")
            st = _nice_step(R)
            for v in range(-int(R) // st * st, int(R) + 1, st):
                cv.create_line(X(v), mid - 2, X(v), mid + 2, fill="#4a4f5a")
            for v in (-fs, fs):
                cv.create_line(X(v), mid - 8, X(v), mid + 8, fill="#5fd37a", width=1)
            if abs(fs - win) > 0.5 and win < R:   # 100% 범위가 다르면 회색 짧은 선
                for v in (-win, win):
                    cv.create_line(X(v), mid - 5, X(v), mid + 5, fill="#8a8f99")
            # 양끝 값 (작게)
            cv.create_text(x0 + 1, mid + 13, text="+%d" % round(R), fill="#555b66", font=(FONT, 7), anchor="w")
            cv.create_text(x1 - 1, mid + 13, text="-%d" % round(R), fill="#555b66", font=(FONT, 7), anchor="e")
            # 점 (오래된 것부터 그려서 최신이 위에 오게)
            for k, (j, age) in enumerate(vis):
                # (예전 방식) 색을 검게 섞으면 불투명한 검은 선이 되므로 색은 그대로, 오래될수록 짧게
                f = min(1.0, age / span)
                newest = k >= n - nm
                c = OUT if abs(j) > min(fs, win) else (NEW if newest else MARK)
                from .ind_render import line_alpha
                hh = 13 if newest else max(3, int(round(11 * line_alpha(age, span, o.get("fade", "weak")) / 0.85)))
                cv.create_line(X(j), mid - hh, X(j), mid + hh, fill=_mix(c, 0), width=3 if newest else 2)
            # 정중앙 (두꺼운 흰 선)
            cv.create_line(X(0), mid - 11, X(0), mid + 11, fill="#ffffff", width=3)
        # EARLY / LATE 글자: 범위 밖으로 쳤을 때만, 막대 위 투명 배경으로 잠깐
        from .ind_render import ms_text, text_px, text_y
        P = text_px(o)
        FP = max(7, int(round(11 * P / 14.0)))     # tk 글꼴 크기(pt)
        ty = text_y(H, bar, P)
        xc = X(0) if bar else W / 2
        for kind, age, jv, side, txt, lab_t, ms_t in fl:
            f = age / FL
            from .ind_render import fs_color
            col = fs_color(kind, o)
            from .ind_render import text_alpha
            fade = 1.0 - text_alpha(f, o.get("text_fade", "end"))
            if side_px:         # FAST/SLOW는 막대 양옆, ms만 막대 위에
                if lab_t:
                    cv.create_text(side_px if side == "L" else W - side_px, mid, text=lab_t, fill=_mix(col, fade),
                                   font=(FONT, FP, "bold"), anchor="e" if side == "L" else "w")
                txt = ms_t
                if not txt:
                    continue
            if side == "L":     # 중앙선을 넘지 않게: 왼쪽 글자는 오른쪽 끝을 중앙선 왼쪽에
                cv.create_text(min(X(-R * 0.55), xc - 6), ty, text=txt, fill=_mix(col, fade),
                               font=(FONT, FP, "bold"), anchor="e")
            else:
                cv.create_text(max(X(R * 0.55), xc + 6), ty, text=txt, fill=_mix(col, fade),
                               font=(FONT, FP, "bold"), anchor="w")
        if last is not None:            # 모든 노트 ms: FAST/SLOW는 중앙선 왼쪽, 숫자는 오른쪽
            j, age, lab = last[0], last[1], last[2]
            f = age / FL
            from .ind_render import text_alpha, fs_color
            fade = 1.0 - text_alpha(f, o.get("text_fade", "end"))
            out = abs(j) > o.get("ms_col", fs)
            col = fs_color("fast" if j < 0 else "slow", o) if out else (255, 255, 255)
            cv.create_text(xc + 6, ty, text=ms_text(j), fill=_mix(col, fade), font=(FONT, FP, "bold"), anchor="w")
            if lab:
                lc = fs_color(lab, o)
                cv.create_text(xc - 6, ty, text=lab.upper(), fill=_mix(lc, fade),
                               font=(FONT, FP, "bold"), anchor="e")
        if bar:
            xa = X(fr["avg"])
            ya = min(mid + 16, H - 6)
            cv.create_polygon(xa, ya, xa - 5, ya + 6, xa + 5, ya + 6, fill="#9aa0aa", outline="")
