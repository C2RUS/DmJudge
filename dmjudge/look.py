"""창 모양 부품: 둥근 버튼 · 스위치 · 둥근 칸 · 왼쪽 메뉴 · 어두운 제목 표시줄 (기능은 없고 그리기만)"""
from __future__ import annotations

import ctypes
import re
import tkinter as tk
from tkinter import font as tkfont

import numpy as np

FONT, ICONS = "Malgun Gothic", "Segoe MDL2 Assets"      # 아이콘 글꼴은 윈도우 10·11에 들어 있음


class pal:
    """지금 색 조합. 쓰는 곳은 늘 pal.이름으로 읽어서, 조합을 바꾸고 다시 그리면 그대로 따라온다 (채우는 곳: use)"""
    name, light = "", False


#            BG 바탕   CARD 칸   LINE 테두리 FIELD 입력 칸 FOOT 메뉴  BTN 버튼  BTN_ON     FG 글자   DIM 흐린 글 OKC 강조  INK 강조 위 글자
THEMES = {
    "다크 골드": "#101217 #191c23 #272c37 #0f1116 #0b0d11 #282d38 #363d4c #eef0f4 #8d94a3 #ffd166 #15171c",
    "라이트": "#f3f5f9 #ffffff #dde2ea #f7f8fb #e8ecf2 #dde3ec #ccd4e0 #1b1f27 #5b6474 #1a66d9 #ffffff",
    "핑크": "#fdf2f6 #ffffff #f2d5df #fdf7f9 #fae3eb #f5d0dd #edbacb #2b1d23 #7a5c68 #d6336c #ffffff",
    "민트": "#f0f7f5 #ffffff #d3e5e0 #f6faf9 #e0eeea #cfe4de #b9d6ce #18241f #55685f #0b7a6e #ffffff",
    "다크 블루": "#0f131a #181e28 #273040 #0d1117 #0a0e14 #263042 #34415a #edf1f8 #8c98ad #4c9aff #0b1220",
    "네이비": "#0b1426 #13203a #213253 #0a1222 #070e1c #1e2f52 #2b4170 #e9f0fb #8a9cbd #2dd4bf #06201c",
    "다크 핑크": "#17111a #221923 #35273a #130e16 #100b12 #35283a #47354d #f5eef3 #a2909e #ff7eb0 #2a0d1a",
    "퍼플": "#12101c #1c1829 #2d2740 #0f0d18 #0b0a13 #2d2742 #3d3559 #f0edf8 #958fab #a78bfa #170f2e",
    "블랙 그린": "#101010 #1b1b1b #2c2c2c #0d0d0d #080808 #2a2a2a #3a3a3a #f0f0f0 #969696 #8fd14f #122005",
}


def _mix(a, b, k):
    """색 a에 b를 k만큼 섞음"""
    return "#%02x%02x%02x" % tuple(int(round(x + (y - x) * k)) for x, y in zip(_rgb(a), _rgb(b)))


def use(name):
    """색 조합 고르기. 나머지 색은 기본 색에서 섞어 만들어 조합마다 어울리게 함"""
    p = pal
    p.name = name = name if name in THEMES else "다크 골드"
    p.BG, p.CARD, p.LINE, p.FIELD, p.FOOT, p.BTN, p.BTN_ON, p.FG, p.DIM, p.OKC, p.INK = THEMES[name].split()
    p.light = _rgb(p.BG).mean() > 128
    # 빠름·느림·잘 됨·살펴볼 것은 어느 조합에서나 같은 뜻의 색
    p.EARLY, p.LATE, p.GREEN, p.WARN = (("#0878ba", "#cf2f2f", "#177a43", "#7f4b00") if p.light else
                                        ("#38b6ff", "#ff5a5a", "#6fd08c", "#ffd166"))
    p.OKC_ON = _mix(p.OKC, "#000000" if p.light else "#ffffff", .16 if p.light else .35)
    p.GRID, p.MID = _mix(p.FIELD, p.FG, .07), _mix(p.FIELD, p.FG, .25)          # 그래프 눈금, 기준선
    p.IN, p.BAR = _mix(p.FIELD, p.GREEN, .08), _mix(p.FIELD, p.EARLY, .5)       # 범위 안 바탕, 밀도 막대
    p.FAST_A, p.SLOW_A = _mix(p.FIELD, p.EARLY, .36), _mix(p.FIELD, p.LATE, .42)
    p.TRACK, p.OFF, p.KNOB = _mix(p.CARD, p.FG, .08), _mix(p.CARD, p.FG, .3), _mix(p.CARD, p.FG, .22)
    p.BAND, p.SPREAD, p.DONE = _mix(p.CARD, p.GREEN, .28), _mix(p.CARD, p.OKC, .45), _mix(p.CARD, p.GREEN, .6)
    p.SOFT, p.SOFT_FG, p.KEY = _mix(p.CARD, p.OKC, .28), _mix(p.OKC, p.FG, .5), _mix(p.EARLY, p.FG, .4)
    for k, c in (("OK", p.GREEN), ("BAD", p.LATE), ("INFO", p.EARLY), ("WARN", p.WARN)):       # 알림 막대와 그 안의 버튼
        setattr(p, k + "_BG", _mix(p.BG, c, .15))
        setattr(p, k + "_BTN", _mix(p.BG, c, .32))


_imgs = {}


def _rgb(c):
    return np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], float)


def _shape(w, h, r, x0=0.0, y0=0.0, bw=None, bh=None):
    """둥근 네모가 각 점을 덮는 정도 0~1 (가장자리가 매끈하게)"""
    bw, bh = bw or w, bh or h
    x = np.abs(np.arange(w) + .5 - x0 - bw / 2) - bw / 2 + r
    y = np.abs(np.arange(h) + .5 - y0 - bh / 2)[:, None] - bh / 2 + r
    d = np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - r
    return np.clip(.5 - d, 0, 1)[..., None]


def _photo(master, a):
    h, w = a.shape[:2]
    return tk.PhotoImage(master=master, data=b"P6 %d %d 255 " % (w, h) + np.uint8(a + .5).tobytes(), format="PPM")


def _cached(w, key, make):
    """같은 그림은 한 번만 만듦 (창을 새로 띄운 경우만 다시)"""
    root = w._root()
    if _imgs.get("root") is not root:
        _imgs.clear()
        _imgs["root"] = root
    key = key + (pal.name,)
    im = _imgs.get(key)
    if im is None:
        im = _imgs[key] = _photo(root, make())
    return im


def _font(w, spec):
    """글꼴과 (숫자 폭, 줄 높이). 버튼마다 다시 재지 않게 한 번만"""
    root = w._root()
    fs = root.__dict__.setdefault("_dm_fonts", {})
    if spec not in fs:
        f = tkfont.Font(root=root, font=spec)
        fs[spec] = f, f.measure("0"), f.metrics("linespace")
    return fs[spec]


def pill(widget, w, h, r, fill, outer):
    def make():
        c = _shape(w, h, r)
        return _rgb(outer) * (1 - c) + _rgb(fill) * c
    return _cached(widget, ("p", w, h, r, fill, outer), make)


# 노트 색: 색 조합과 따로. 이름 → (설명, 처음 색)
NOTES = {"SIDE": ("사이드 트랙", "#3fd0d8"), "TRIG": ("트리거", "#f0246f"), "NOTE": ("노트 1", "#e8eef5"), "NOTE2": ("노트 2 (파란 노트)", "#4a7dff")}
PALETTE = ("#e8eef5", "#ffd166", "#ff9f43", "#ff5a5a", "#f0246f", "#ff7eb0", "#a78bfa", "#4a7dff", "#38b6ff", "#3fd0d8", "#3ddc97", "#a3e635")


def notes(own):
    """내가 고른 노트 색 넣기 (없거나 잘못 적힌 것은 처음 색)"""
    for k, (_, c) in NOTES.items():
        v = str((own or {}).get(k) or "")
        setattr(pal, k, v.lower() if re.fullmatch("#[0-9a-fA-F]{6}", v) else c)


class NoteColors(tk.Frame):
    """노트 색 고르기: 지금 색 | 누르면 바로 바뀌는 색들 | [RGB로 고르기]. set(이름, 색 또는 None=처음 색)"""

    def __init__(self, parent, own, save, wide=None):
        """wide(이름, 색): 사이드·트리거 색을 바꿀 때 부름 (노트를 찾는 색과 하나라서 ui.set_wide가 같이 정함)"""
        super().__init__(parent, bg=pal.CARD)
        self.own, self.save, self.wide, self.chip, self.code = own, save, wide, {}, {}
        for i, (k, (name, _)) in enumerate(NOTES.items()):
            tk.Label(self, text=name, bg=pal.CARD, fg=pal.FG, font=(FONT, 10), bd=0, padx=0).grid(row=2 * i, column=0, sticky="w", pady=(6, 0))
            c = self.chip[k] = tk.Label(self, bg=pal.CARD, bd=0, cursor="hand2")
            c.grid(row=2 * i, column=1, padx=(10, 4), pady=(6, 0))
            c.bind("<ButtonRelease-1>", lambda e, k=k: self.ask(k))
            c = self.code[k] = tk.Label(self, bg=pal.CARD, fg=pal.DIM, font=(FONT, 9), bd=0, width=21, anchor="w")
            c.grid(row=2 * i, column=2, padx=(4, 4), pady=(6, 0))
            Btn(self, "RGB로 고르기", lambda k=k: self.ask(k), padx=10, pady=3).grid(row=2 * i, column=3, sticky="e", pady=(6, 0))
            f = tk.Frame(self, bg=pal.CARD)
            f.grid(row=2 * i + 1, column=0, columnspan=4, sticky="w", pady=(3, 4))
            for col in PALETTE[1 if k in ("SIDE", "TRIG") else 0:]:           # 사이드·트리거에 흰색은 못 씀 (일반 노트와 같음)
                b = tk.Label(f, image=pill(self, 24, 24, 6, col, pal.CARD), bg=pal.CARD, bd=0, cursor="hand2")
                b.pack(side="left", padx=(0, 6))
                b.bind("<ButtonRelease-1>", lambda e, k=k, col=col: self.set(k, col))
        self.columnconfigure(2, weight=1)
        self.paint()

    def paint(self):
        for k in NOTES:
            c = getattr(pal, k)
            self.chip[k].configure(image=pill(self, 44, 24, 6, c, pal.CARD))
            self.code[k].configure(text="%s  (%d, %d, %d)" % ((c.upper(),) + tuple(int(x) for x in _rgb(c))))

    def set(self, k, col):
        if col is not None and k in ("SIDE", "TRIG") and self.wide:
            return self.wide(k, col)
        if col is None:
            self.own.clear()
        else:
            self.own[k] = col.lower()
        notes(self.own)
        self.paint()
        self.save()

    def ask(self, k):
        """윈도우 색 고르기 창: 색판에서 찍거나 빨강·초록·파랑 숫자를 적음"""
        from tkinter import colorchooser
        c = colorchooser.askcolor(getattr(pal, k), parent=self.winfo_toplevel(), title=NOTES[k][0] + " 색")[1]
        if c and self.winfo_exists():
            self.set(k, c)


class Btn(tk.Label):
    """둥근 버튼. tk.Button처럼 만들고 configure로 글·색을 바꿈 (키보드로는 안 눌림: 스페이스는 게임 키)"""
    R = 6
    last = None                                           # 마지막에 누른 버튼 (말풍선이 나올 자리)

    def __init__(self, parent, text="", command=None, **kw):
        self._o = dict(text=text, command=command, bg=pal.BTN, fg=pal.FG, activebackground=None, activeforeground=None,
                       font=(FONT, 9), padx=10, pady=4, width=0, hold=(), outer=parent["bg"])       # hold: 바꿔 쓸 글들. 가장 긴 것에 폭을 맞춰 옆 버튼이 안 밀림
        self._hot = False
        super().__init__(parent, bd=0, padx=0, pady=0, highlightthickness=0, compound="center",
                         cursor=kw.pop("cursor", "hand2"), takefocus=0)
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<ButtonRelease-1>", self._up)
        self.configure(**kw)

    def configure(self, cnf=None, **kw):
        kw = dict(cnf or {}, **kw)
        for k in ("relief", "bd", "takefocus", "state"):
            kw.pop(k, None)
        new = "hold" in kw
        self._o.update({k: kw.pop(k) for k in list(kw) if k in self._o})
        if new:
            self._o["hold"] = tuple(self._o["hold"]) + (self._o["text"],)      # 처음 글도 같이 (바뀐 뒤에도 폭 그대로)
        if kw:
            super().configure(**kw)
        self._paint()
    config = configure

    def _paint(self):
        o = self._o
        f, zero, line = _font(self, o["font"])
        w = max([f.measure(s) for s in (o["text"],) + tuple(o["hold"])] + [int(o["width"]) * zero]) + 2 * int(o["padx"]) + 4
        h = line + 2 * int(o["pady"]) + 4
        on = o["activebackground"] or (pal.OKC_ON if o["bg"] == pal.OKC else pal.BTN_ON)
        fg = (o["activeforeground"] or o["fg"]) if self._hot else o["fg"]
        super().configure(text=o["text"], font=o["font"], fg=fg, bg=o["outer"], width=w, height=h,
                          image=pill(self, w, h, self.R, on if self._hot else o["bg"], o["outer"]))

    def _hover(self, on):
        self._hot = on
        self._paint()

    def _up(self, e):
        if 0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height():
            Btn.last = self
            self.invoke()

    def invoke(self):
        if self._o["command"] is not None:
            return self._o["command"]()


class Stepper(tk.Frame):
    """숫자 칸: [−] 숫자 [+]. 안의 box는 tk.Spinbox 그대로(범위·형식·글쇠)이고, 작은 화살표만 칸 밖으로 밀어 안 보이게 한다"""

    def __init__(self, parent, width, cmd, **kw):
        super().__init__(parent, bg=pal.FIELD, highlightthickness=1, highlightbackground=pal.LINE)
        f, zero, line = _font(self, (FONT, 10))
        w, h = zero * width + 10, line + 10
        self._job = None
        for side, text, way in (("left", "\u2212", "buttondown"), ("right", "+", "buttonup")):
            b = tk.Label(self, text=text, bg=pal.FIELD, fg=pal.DIM, font=(FONT, 11), width=2, bd=0, padx=2, pady=0, cursor="hand2")
            b.pack(side=side, fill="y")
            b.bind("<Enter>", lambda e, b=b: b.configure(bg=pal.BTN, fg=pal.FG))
            b.bind("<Leave>", lambda e, b=b: b.configure(bg=pal.FIELD, fg=pal.DIM))
            b.bind("<ButtonPress-1>", lambda e, way=way: self._go(way, 400))
            b.bind("<ButtonRelease-1>", lambda e: self._stop())
        clip = tk.Frame(self, bg=pal.FIELD, width=w, height=h)
        clip.pack(side="left")
        self.box = tk.Spinbox(clip, width=width, command=cmd, font=(FONT, 10), bg=pal.FIELD, fg=pal.FG, buttonbackground=pal.FIELD,
                              insertbackground=pal.FG, relief="flat", bd=0, buttonuprelief="flat", buttondownrelief="flat",
                              highlightthickness=0, justify="center", **kw)
        self.box.place(x=0, y=0, height=h, width=w + 20)       # 화살표 폭만큼 더 넓게 → 글자는 가운데, 화살표는 잘려서 안 보임
        x = self._root().__dict__.get("_dm_arrow")             # 화살표 폭은 모든 칸이 같음: 한 번만 잼 (잴 때마다 창 전체 배치를 다시 셈함)
        if x is None:
            self.after_idle(self._fit)
        else:
            self.box.place_configure(width=w + x)
        self.box.bind("<Return>", lambda e: cmd())
        self.box.bind("<FocusOut>", lambda e: (self.configure(highlightbackground=pal.LINE), cmd()))
        self.box.bind("<FocusIn>", lambda e: self.configure(highlightbackground=pal.OKC))

    def _fit(self):
        """화살표가 실제로 차지한 폭을 재서 딱 그만큼만 밀어냄"""
        root = self._root()
        try:
            if root.__dict__.get("_dm_arrow") is not None:
                self.box.place_configure(width=self.box.master.winfo_reqwidth() + root._dm_arrow)
                return
            self.update_idletasks()
            W = self.box.winfo_width()
            x = W - 1
            while x > 0 and self.box.identify(x, 6) != "entry":
                x -= 1
            if 4 < W - 1 - x < 40:
                root._dm_arrow = W - 1 - x
                self.box.place_configure(width=self.box.master.winfo_reqwidth() + W - 1 - x)
        except tk.TclError:
            pass

    def _go(self, way, wait):
        self.box.invoke(way)
        self._job = self.after(wait, lambda: self._go(way, 70) if mouse_down() else self._stop())     # 뗐다는 신호를 놓쳐도 멈춤

    def _stop(self):
        if self._job is not None:
            self.after_cancel(self._job)
            self._job = None


def combo_style(st, root):
    """고르는 칸: 둥근 네모 + 얇은 꺾쇠 (색 조합마다 그림이 달라 이름도 따로)"""
    n = "Dm%d" % list(THEMES).index(pal.name)

    def field(line):
        def make():
            a, b = _shape(24, 24, 6), _shape(24, 24, 5, 1, 1, 22, 22)
            return _rgb(pal.CARD) * (1 - a) + (_rgb(line) * (1 - b) + _rgb(pal.FIELD) * b) * a
        return _cached(root, ("cf", line), make)

    def chevron(col):
        def make():
            y, x = np.mgrid[0:10, 0:22] + .5
            d = np.abs(np.abs(x - 9) + y - 7.5) / 2 ** .5
            c = (np.clip(1.3 - d, 0, 1) * (np.abs(x - 9) < 5))[..., None]
            return _rgb(pal.FIELD) * (1 - c) + _rgb(col) * c
        return _cached(root, ("cv", col), make)
    try:
        st.element_create(n + ".field", "image", field(pal.LINE), ("active", field(pal.BTN_ON)), border=7, padding=0, sticky="nswe")
        st.element_create(n + ".arrow", "image", chevron(pal.DIM), ("active", chevron(pal.FG)), sticky="")
    except tk.TclError:                                         # 이 색 조합은 이미 만들었음
        pass
    st.layout("TCombobox", [(n + ".field", {"sticky": "nswe", "children": [
        (n + ".arrow", {"side": "right", "sticky": ""}),
        ("Combobox.padding", {"expand": "1", "sticky": "nswe", "children": [("Combobox.textarea", {"sticky": "nswe"})]})]})])


def _switch(widget, on, bg, w=42):
    """w: 그림 폭 (42 = 오른쪽에 글이 올 틈까지, 34 = 스위치만)"""
    def make():
        a = np.zeros((20, 42, 3)) + _rgb(bg)
        c = _shape(42, 20, 9, 0, 1, 34, 18)
        a = a * (1 - c) + _rgb(pal.OKC if on else pal.KNOB) * c
        c = _shape(42, 20, 6, 19 if on else 3, 4, 12, 12)
        return (a * (1 - c) + _rgb(pal.INK if on else (pal.CARD if pal.light else _mix(pal.FG, pal.DIM, .4))) * c)[:, :w]
    return _cached(widget, ("s", on, bg, w), make)


def _dot(widget, on, bg):
    def make():
        a = np.zeros((18, 24, 3)) + _rgb(bg)
        for r, col in ((8, pal.OKC if on else pal.OFF), (6.5, pal.FIELD)) + (((3.5, pal.OKC),) if on else ()):
            c = _shape(24, 18, r, 9 - r, 9 - r, 2 * r, 2 * r)
            a = a * (1 - c) + _rgb(col) * c
        return a
    return _cached(widget, ("d", on, bg), make)


def toggle_kw(parent, radio=False):
    """체크 칸을 스위치로, 고르기 단추를 동그라미로 (tk.Checkbutton / tk.Radiobutton에 넣는 값)"""
    b, f = parent["bg"], _dot if radio else _switch
    return dict(bg=b, fg=pal.FG, selectcolor=b, activebackground=b, activeforeground=pal.FG, font=(FONT, 9), takefocus=0, bd=0,
                highlightthickness=0, indicatoron=False, relief="flat", offrelief="flat", compound="left", cursor="hand2",
                image=f(parent, False, b), selectimage=f(parent, True, b))


def round_card(fr, outer, r=9):
    """테두리 1px인 Frame의 네 귀퉁이를 둥글게 덮음 (크기가 바뀌어도 다시 그릴 것 없음)"""
    fill, line = fr["bg"], fr["highlightbackground"]
    for i, (rx, ry, an) in enumerate(((0, 0, "nw"), (1, 0, "ne"), (0, 1, "sw"), (1, 1, "se"))):
        def make(rx=rx, ry=ry):
            a, b = _shape(2 * r, 2 * r, r), _shape(2 * r, 2 * r, r - 1, 1, 1, 2 * r - 2, 2 * r - 2)
            im = _rgb(outer) * (1 - a) + (_rgb(line) * (1 - b) + _rgb(fill) * b) * a
            return im[ry * r:ry * r + r, rx * r:rx * r + r]
        tk.Label(fr, image=_cached(fr, ("c", i, r, fill, line, outer), make), bd=0, padx=0, pady=0,
                 highlightthickness=0).place(relx=rx, rely=ry, anchor=an, bordermode="outside")


def red_dot(parent, cmd):
    """새로운 것이 있다는 빨간 점. 놓는 것은 부른 쪽에서"""
    d = tk.Canvas(parent, width=9, height=9, bg=parent["bg"], highlightthickness=0, bd=0, cursor="hand2")
    d.create_oval(0, 0, 8, 8, fill="#ff4d4f", outline="#ff4d4f")
    d.bind("<ButtonRelease-1>", lambda e: cmd())
    return d


class Rail(tk.Frame):
    """왼쪽 메뉴: 그림 + 이름, 고른 곳만 밝게"""

    def __init__(self, parent, items, pick):
        super().__init__(parent, bg=pal.FOOT, width=108)
        self.pack_propagate(False)
        self.cells, self.cur, self.dots, self.pick = [], None, {}, pick
        for i, (icon, name) in enumerate(items):
            c = tk.Frame(self, bg=pal.FOOT, cursor="hand2")
            c.pack(fill="x", pady=2)
            bar = tk.Frame(c, bg=pal.FOOT, width=4)
            bar.pack(side="left", fill="y")
            a = tk.Label(c, text=icon, bg=pal.FOOT, fg=_mix(pal.DIM, pal.FG, .55), font=(ICONS, 18))
            a.pack(pady=(10, 3))
            b = tk.Label(c, text=name, bg=pal.FOOT, fg=_mix(pal.DIM, pal.FG, .55), font=(FONT, 10))
            b.pack(pady=(0, 9))
            ws = (c, a, b)
            self.cells.append((ws, bar))
            for w in ws:
                w.bind("<Button-1>", lambda e, i=i: pick(i))
                w.bind("<Enter>", lambda e, i=i: self._paint(i, True))
                w.bind("<Leave>", lambda e, i=i: self._paint(i, False))

    def _paint(self, i, hot=False):
        (c, a, b), bar = self.cells[i]
        on = i == self.cur
        bg = pal.CARD if on else _mix(pal.FOOT, pal.FG, .05) if hot else pal.FOOT
        for w in (c, a, b):
            w.configure(bg=bg)
        if i in self.dots:
            self.dots[i].configure(bg=bg)
        off = _mix(pal.DIM, pal.FG, .55)
        a.configure(fg=pal.OKC if on else pal.FG if hot else off)
        b.configure(fg=pal.FG if on or hot else off, font=(FONT, 10, "bold" if on else "normal"))
        bar.configure(bg=pal.OKC if on else bg)

    def dot(self, i, on):
        """메뉴 이름 옆의 빨간 점: 그 화면에 눌러 볼 것이 있음"""
        d = self.dots.get(i)
        if on and d is None:
            d = self.dots[i] = red_dot(self, lambda: self.pick(i))
            d.place(in_=self.cells[i][0][1], relx=1.0, x=2, y=0)
        elif not on and d is not None:
            self.dots.pop(i).destroy()

    def select(self, i):
        old, self.cur = self.cur, i
        if old is not None:
            self._paint(old)
        self._paint(i)


def scroll_style(st):
    """화살표 없는 얇은 스크롤 막대"""
    st.layout("Dm.Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
        ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
    st.configure("Dm.Vertical.TScrollbar", background=pal.BTN, troughcolor=pal.BG, bordercolor=pal.BG, lightcolor=pal.BTN, darkcolor=pal.BTN,
                 arrowsize=9, gripcount=0, relief="flat")
    st.map("Dm.Vertical.TScrollbar", background=[("active", pal.BTN_ON), ("disabled", pal.BG)])


def title_bar(top):
    """제목 표시줄을 색 조합에 맞춰 어둡게·밝게 (윈도우 10 20H1부터. 안 되는 윈도우에서는 그대로)"""
    try:
        u = ctypes.windll.user32
        u.GetParent.restype = ctypes.c_void_p
        u.GetParent.argtypes = [ctypes.c_void_p]
        h, on = ctypes.c_void_p(u.GetParent(top.winfo_id())), ctypes.c_int(0 if pal.light else 1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(h, 20, ctypes.byref(on), 4)
        act = 1 if u.GetForegroundWindow() == h.value else 0
        for w in (1 - act, act):                             # 제목 줄을 다시 그리게 함 (안 하면 다음에 창을 누를 때 바뀜)
            u.SendMessageW(h, 0x86, ctypes.c_void_p(w), None)
    except Exception:
        pass


def work_area(x, y):
    """그 점이 있는 모니터에서 작업 표시줄을 뺀 자리 (왼쪽, 위, 오른쪽, 아래). 어느 모니터에도 없으면 None"""
    import ctypes
    from ctypes import wintypes as wt

    class MI(ctypes.Structure):
        _fields_ = [("n", wt.DWORD), ("mon", wt.RECT), ("work", wt.RECT), ("f", wt.DWORD)]
    try:
        u = ctypes.WinDLL("user32")                       # 따로 연 것: 다른 곳에서 정한 인자 형식을 안 건드리게
        u.MonitorFromPoint.argtypes, u.MonitorFromPoint.restype = [wt.POINT, wt.DWORD], wt.HANDLE
        u.GetMonitorInfoW.argtypes = [wt.HANDLE, ctypes.POINTER(MI)]
        m, i = u.MonitorFromPoint(wt.POINT(int(x), int(y)), 0), MI(n=ctypes.sizeof(MI))
        if m and u.GetMonitorInfoW(m, ctypes.byref(i)):
            return i.work.left, i.work.top, i.work.right, i.work.bottom
    except Exception:
        pass
    return None


def pop_seam(box, x, down):
    """말풍선 꼬리와 몸통 사이의 테두리 한 줄을 지워 이어진 것처럼"""
    tk.Frame(box, bg=pal.CARD, width=17, height=1).place(x=x - 9, rely=0 if down else 1, anchor="nw" if down else "sw", bordermode="outside")


def window(top):
    """새 창: 제목 표시줄 색을 맞추고, 내용이 다 놓인 뒤에 보여서 번쩍이지 않게"""
    top.withdraw()
    top.update_idletasks()
    title_bar(top)
    top.after_idle(top.deiconify)                            # update_idletasks보다 먼저 걸면 크기를 정하기 전에 보여, 정한 크기가 버려질 수 있음


class Swatch(tk.Label):
    """색 조합 하나: 작은 창 그림 + 이름. 고른 것은 강조색 테두리"""

    def __init__(self, parent, name, pick):
        on, (bg, card, line, _, foot, _, btn, fg, dim, acc, _) = name == pal.name, THEMES[name].split()

        def make():
            a = np.zeros((58, 96, 3)) + _rgb(pal.CARD)
            for x, y, w, h, r, col in ((0, 0, 96, 58, 9, acc if on else pal.LINE), (2, 2, 92, 54, 7, bg), (2, 2, 18, 54, 7, foot),
                                       (26, 9, 62, 25, 4, line), (27, 10, 60, 23, 3, card), (32, 15, 24, 5, 2, fg), (32, 24, 40, 3, 1, dim),
                                       (26, 40, 30, 9, 4, acc), (60, 40, 28, 9, 4, btn), (7, 9, 8, 8, 4, acc), (7, 23, 8, 8, 4, dim), (7, 37, 8, 8, 4, dim)):
                c = _shape(96, 58, r, x, y, w, h)
                a = a * (1 - c) + _rgb(col) * c
            return a
        super().__init__(parent, image=_cached(parent, ("w", name), make), text=name, compound="top", bd=0, padx=0, pady=3, bg=pal.CARD,
                         fg=pal.OKC if on else pal.FG, font=(FONT, 9, "bold" if on else "normal"), cursor="hand2", takefocus=0)
        self.bind("<ButtonRelease-1>", lambda e: pick(name))


def icon(root):
    """창 아이콘: 어두운 둥근 네모 위에 판정선과 노트"""
    def make(n):
        k = n / 32.0
        a = np.zeros((n, n, 3)) + _rgb("#0b0d11")
        for x, y, w, h, r, col in ((0, 0, 32, 32, 7, "#20242e"), (6, 21, 20, 3, 1.5, "#ffd166"), (6, 7, 9, 5, 1.5, "#38b6ff"),
                                   (17, 13, 9, 5, 1.5, "#eef0f4")):
            c = _shape(n, n, r * k, x * k, y * k, w * k, h * k)
            a = a * (1 - c) + _rgb(col) * c
        return a
    try:
        root._dm_icon = [_photo(root, make(n)) for n in (32, 16)]
        root.iconphoto(True, *root._dm_icon)
    except Exception:
        pass


use(None)
notes(None)


def mouse_down():
    """왼쪽 버튼이 지금 실제로 눌려 있나 (창에 온 신호가 아니라 마우스 상태)"""
    import ctypes
    u = ctypes.windll.user32
    return bool(u.GetAsyncKeyState(2 if u.GetSystemMetrics(23) else 1) & 0x8000)


def safe_spin(root, down=mouse_down):
    """숫자 칸 화살표: 누르고 있을 때만 계속 바뀌게. Tk는 '뗐다'는 신호가 올 때까지 0.1초마다 바꿔서, 신호를 놓치면
    한 번 눌러도 끝없이 올라갔음 (2026-12-26: 판정 타이밍 22 → 49). 모든 숫자 칸에 적용됨"""
    root.tk.createcommand("dm_mouse_down", lambda: "1" if down() else "0")
    root.tk.eval("""
        proc ::tk::spinbox::Invoke {w elem} {
            variable ::tk::Priv
            if {![winfo exists $w]} { return }
            if {![dm_mouse_down]} {
                ::tk::spinbox::ButtonUp $w 0 0
                set Priv(repeated) 1
                return
            }
            if {![info exists Priv(outsideElement)]} {
                $w invoke $elem
                incr Priv(repeated)
            }
            set delay [$w cget -repeatinterval]
            if {$delay > 0} {
                set Priv(afterId) [after $delay [list ::tk::spinbox::Invoke $w $elem]]
            }
        }
    """)
