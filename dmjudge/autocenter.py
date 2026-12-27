"""자동 중점: 치는 동안 인디케이터의 가운데를 그 사람이 치는 자리로 천천히 옮긴다 (설정에서 켰을 때만).

리듬게임의 오토 저지와 같은 생각이지만, 게임 판정은 건드리지 못하므로 디맥냥이 표시만 움직이고
끝나면 '게임 판정 타이밍을 몇으로 바꾸면 되는지' 알려 준다. 영점·게임 설정값·저장되는 기록은 바꾸지 않는다.

방식: 최근 노트 WINDOW개의 가운데값. 튀는 노트 몇 개에 끌려가지 않고, 노트가 쌓일수록 덜 움직인다.
실제 기록 180판으로 고름 (21ms 빨리 치는 사람이 처음 켰을 때): 가운데값 34노트 만에 4ms 안으로 들어옴,
그 뒤 한 곡 동안 움직이는 폭 6ms, 추천값이 그 곡의 참값과 1ms 차이. 노트마다 조금씩 미는 방식은 폭이 10~23ms로 흔들렸음.
"""
from __future__ import annotations

import bisect
from collections import deque

WINDOW = 600        # 최근 이만큼의 노트로
FIRST = 16          # 이만큼 모이면 움직이기 시작
SURE = 100          # 이만큼 모여야 게임 설정값을 추천
STEP = 1.0          # 노트 하나에 가장 많이 움직이는 거리 (ms)
PULL = 0.15         # 노트마다 남은 거리의 이만큼
FAR = 125.0         # 지금 가운데에서 이보다 먼 것은 헛친 것으로 보고 안 셈
LIMIT = 80.0        # 게임 설정에서 이보다 멀리 가지 않음


class AutoCenter:
    """값은 모두 '화면 기준 오차'(누른 시각 - 노트 도달 시각)로 들고 있다 → 판정 타이밍이나 영점을 바꿔도 다시 맞출 필요 없음"""

    def __init__(self):
        self.clear()

    def clear(self):
        self.q, self.s = deque(), []       # 들어온 순서 / 크기 순서
        self.c = None                      # 지금 가운데 (None: 아직 게임 설정 그대로)

    @property
    def n(self):
        return len(self.q)

    def _pct(self, p):
        return self.s[int(round((len(self.s) - 1) * p))]

    def median(self):
        k = len(self.s)
        return (self.s[(k - 1) // 2] + self.s[k // 2]) / 2.0

    def spread(self):
        """흔들림 (가운데 68%의 반폭)"""
        return (self._pct(0.84) - self._pct(0.16)) / 2.0 if self.s else 0.0

    def add(self, e, base, win):
        """확정된 노트 하나. base = 게임 설정으로 정해지는 가운데(화면 기준), win = 100% 범위"""
        if self.c is None:
            self.c = base
        if abs(e - self.c) > FAR:
            return
        self.q.append(e)
        bisect.insort(self.s, e)
        if len(self.q) > WINDOW:
            del self.s[bisect.bisect_left(self.s, self.q.popleft())]
        if len(self.q) < FIRST or self.spread() > max(win, 30.0):       # 너무 들쭉날쭉하면 가운데를 믿을 수 없으니 그대로
            return
        d = (self.median() - self.c) * PULL
        self.c = max(base - LIMIT, min(base + LIMIT, self.c + max(-STEP, min(STEP, d))))

    def off(self, base):
        """표시에 더할 값 (ms). 빨리 치는 사람이면 +"""
        return 0.0 if self.c is None else base - self.c

    def advice(self, base, win):
        """(게임 판정 타이밍을 얼마나 바꾸면 되는지 ms 또는 None, 모은 노트 수, 흔들림)"""
        if self.n < SURE or self.spread() > max(win, 30.0):
            return None, self.n, self.spread()
        return int(round(base - self.median())), self.n, self.spread()
