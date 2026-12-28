"""게임 이펙터 FADE IN을 쓰는 사람용 추적 (설정에서 골랐을 때만 쓴다. 끄면 이 파일은 쓰이지 않음).

FADE IN은 노트가 화면 가운데쯤에서야 서서히 밝아진다. 보통 추적은 '노트는 화면 위에서 내려온다'는 것으로 판정 이펙트와
노트를 가르므로, 중간에서 나타난 노트를 모두 버렸다.
→ 어두워진 만큼 밝기를 되돌리고, 노트가 보이기 시작하는 높이를 '화면 위쪽 끝'으로 삼아 보통 추적을 그대로 돌린다.
FADE IN 2는 노트가 보이는 구간이 200px쯤뿐이라 많이 놓쳐서 지원하지 않는다 (2026-12-27 뺌).
"""
from __future__ import annotations

import cv2
import numpy as np

from .precise import PreciseTracker, Second

# 높이(1080p 화면의 y) → 노트 밝기 비율. 2026-12-27 영상에서 잼 (노트 20개)
CURVE = {
    1: ([250, 270, 290, 310, 330, 350, 370, 390, 410, 430, 450, 470, 490, 510, 530, 550, 565],
        [.07, .12, .18, .24, .30, .38, .45, .53, .60, .67, .74, .80, .86, .91, .96, .99, 1.0]),
}
# 종류 → (이만큼 밝아진 높이부터 봄, 노트로 인정하는 화면 수). 정답 있는 영상 네 개에 페이드를 입혀 고름 (2026-12-27)
SETUP = {1: (0.20, 3)}


def kind_of(cfg):
    """설정값 → 0(안 씀) / 1(FADE IN). 예전에 2(FADE IN 2)로 저장해 둔 것은 안 씀으로 봄"""
    try:
        k = int(cfg.get("fade_in", 0))
    except (TypeError, ValueError):
        return 0
    return k if k in CURVE else 0


def alpha(kind, y):
    """1080p 화면 높이 y에서 노트 밝기 비율"""
    a, b = CURVE[kind]
    return np.interp(y, np.array(a, float) + 5.0, b)        # 잰 값은 10px 칸의 아래 끝 높이 → 칸 가운데


class FadeSecond(Second):
    """보이는 구간이 짧아서, 속도를 처음 잡을 때 쓰는 '한 화면에 내려올 수 있는 거리'만 원래 화면 높이로 센다"""

    QUICK = 0                                              # 이만큼 이어 봤으면 노트로 인정 (0: 보통처럼 4장)

    def __init__(self, g, span):
        super().__init__(g)
        self.span = span

    def step(self, *a):
        out = super().step(*a)
        if self.QUICK:
            for k in self.tr:
                if self.QUICK <= k.n < 4 and not k.ref:
                    k.n = 4
        return out

    def _boot(self, obs, t):
        g = self.g
        self.g = dict(g, top=g["occl_y"] - self.span)
        try:
            super()._boot(obs, t)
        finally:
            self.g = g


class FadeTracker(PreciseTracker):
    def __init__(self, geom, colors, lanes=6, kind=1, dark=False):
        seen, quick = SETUP[kind]
        self.glow = 0 if dark else 140                      # '어두운 노트'를 켠 사람은 색 있는 노트도 어두우니 그대로
        k = (geom["x1"] - geom["x0"]) / 500.48              # 화면 크기 배율 (1080p = 1)
        judge = 753.5                                       # 1080p 화면의 판정선 높이: 영역 기준 좌표를 화면 높이로 바꾸는 기준
        self._span = float(geom["occl_y"] - geom["top"])
        ys = np.arange(int(geom["occl_y"]) + 1)
        al = alpha(kind, judge + (ys - geom["judge_y"]) / k)
        top = int(np.argmax(al >= seen))
        super().__init__(dict(geom, top=max(int(geom["top"]), top)), colors, lanes)
        self.second = FadeSecond(self.g, self._span)
        self.second.lift = self.lift
        self.second.QUICK = quick
        t0, t1 = int(self.g["top"]), int(self.g["occl_y"])
        gain = np.clip(1.0 / np.maximum(al[t0:t1], seen), 1.0, 1.0 / seen)
        self._gain = np.repeat(gain.astype(np.float32)[:, None], len(self.xs) * 3, 1)

    def _strip(self, frame, top, occ):
        s = super()._strip(frame, top, occ)
        h, n = s.shape[:2]
        f = cv2.multiply(s.reshape(h, n * 3), self._gain[:h], dtype=cv2.CV_8U)      # 255에서 잘림
        f = f.reshape(h, n, 3)
        if self.glow:
            # 누르고 있을 때 켜지는 옅은 색 빛도 같이 밝아진다. 색이 있는데 이 밝기가 안 되면 노트가 아님 (회색 노트는 어두워도 그대로)
            b, g, r = cv2.split(f)
            hi = cv2.max(cv2.max(b, g), r)
            lo = cv2.min(cv2.min(b, g), r)
            f[(hi < self.glow) & (cv2.subtract(hi, lo) > hi // 3)] = 0
        s[:] = f
        return s

    _raw = None

    def _drop_static(self, blobs, t):
        """가운데 콤보 글자 자리를 '고정 그림'으로 가려 두면, 보이는 구간이 짧아 그 레인 노트가 통째로 사라진다 (4B L2, 5B L3).
        아랫면이 바로 앞 화면보다 딱 스크롤만큼 내려왔으면 고정 그림이 아니라 노트이므로 가려진 것으로 바꾸지 않음"""
        old, self._raw = self._raw, (t, blobs)
        out = super()._drop_static(blobs, t)
        v = self.second.v
        if out is blobs or not v or old is None or not 0 < t - old[0] < 60:
            return out
        go = v * (t - old[0])
        keep = [b for b in blobs if not b[4] and b not in out
                and any(o[0] == b[0] and not o[4] and abs(b[2] - o[2] - go) <= max(3.0, 0.2 * go) for o in old[1])]
        if go < 5.0 or not keep:
            return out
        # 그 덩어리에서 잘려 나온 조각은 빼고 원래 덩어리로
        out = [b for b in out if b in blobs or not any(k[0] == b[0] and k[1] <= b[1] and b[2] <= k[2] for k in keep)]
        self._zclip = {b for b in self._zclip if b in out}
        return out + keep

    def _bootstrap(self, blobs, t):
        g = self.g
        self.g = dict(g, top=g["occl_y"] - self._span)
        try:
            super()._bootstrap(blobs, t)
        finally:
            self.g = g
