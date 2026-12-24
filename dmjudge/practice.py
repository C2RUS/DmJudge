"""직접 치기: 리플레이의 채보를 내가 다시 쳐 볼 때 누른 키와 노트를 짝짓고 세는 곳 (화면과 무관).

- 시각은 곡 시각(초), 오차는 실제 시간(ms, 안에서는 늦게 = +). 배속이 달라도 손이 어긋난 실제 시간으로 잰다.
- 롱노트는 끝나는 시각이 기록에 없어 시작만 판정한다. 길이는 그때 내가 누른 시간으로 그려만 준다.
"""
from __future__ import annotations

import bisect


class Practice:
    def __init__(self, notes, bars, keymap, late_ms, early_ms):
        """notes·bars: replay.Data의 것, keymap: 채널 → 키들, late_ms·early_ms: 짝지을 최대 거리"""
        self.notes, self.nt = notes, [x[0] for x in notes]
        self.k2c = {str(k).upper(): ch for ch, ks in keymap.items() for k in ([ks] if isinstance(ks, str) else ks)}
        self.W, self.WE = float(late_ms), float(early_ms)
        self.off = 0.0                                   # 화면·소리가 늦게 나오는 만큼 (ms)
        self.by_ch = {}
        for i, x in enumerate(notes):
            self.by_ch.setdefault(x[1], []).append(i)
        self.tail = {}                                   # 롱노트 번호 → 그릴 끝 시각
        start = {}
        for a, b, ch, e in bars:
            if e is not None:
                start.setdefault(ch, []).append((a, b))
        for i, (s, ch, lg, e) in enumerate(notes):
            if lg and e is not None:
                v = start.get(ch, [])
                j = bisect.bisect_left(v, (s + e / 1000.0 - 0.001,))
                if j < len(v) and v[j][0] <= s + e / 1000.0 + 0.001:
                    self.tail[i] = v[j][1]
        self.new(0.0, self.nt[-1] if self.nt else 0.0)

    def new(self, a, b):
        """a~b 구간을 처음부터 다시"""
        self.a, self.b = a, b
        self.i0, self.i1 = bisect.bisect_left(self.nt, a - 1e-6), bisect.bisect_right(self.nt, b + 1e-6)
        self.ptr = self.i0
        self.hit, self.miss, self.hits, self.empty = {}, set(), [], 0

    def press(self, ch, p, speed, now_ms):
        """곡 시각 p에 ch를 누름 → (노트 번호, 오차) 또는 None(헛침). 안 친 노트 중 가장 가까운 것과 짝"""
        p -= self.off / 1000.0 * speed
        v = self.by_ch.get(ch, ())
        best = None
        for k in range(bisect.bisect_left(v, self.i0), len(v)):
            i = v[k]
            e = (p - self.nt[i]) * 1000.0 / speed
            if i >= self.i1 or e < -self.WE:
                break
            if e <= self.W and i not in self.hit and (best is None or abs(e) < abs(best[1])):
                best = (i, e)
        if best is None:
            if p >= self.a:
                self.empty += 1
            return None
        self.hit[best[0]] = best[1]
        self.miss.discard(best[0])
        self.hits.append((now_ms, self.nt[best[0]], best[1], ch))
        return best

    def expire(self, t, speed):
        """곡 시각 t까지 짝지을 수 없게 된 노트를 놓침으로. 반환: 새로 놓친 것이 있는지"""
        lim, n = t - (self.off + self.W) / 1000.0 * speed, len(self.miss)
        while self.ptr < self.i1 and self.nt[self.ptr] < lim:
            if self.ptr not in self.hit:
                self.miss.add(self.ptr)
            self.ptr += 1
        return len(self.miss) != n

    def done(self):
        return len(self.hit) + len(self.miss) >= self.i1 - self.i0

    def tally(self, win):
        """지금까지: 전체 노트, 100% 안, 빨리, 늦게, 놓침, 헛침, 평균 오차"""
        e = list(self.hit.values())
        f, s = sum(x < -win for x in e), sum(x > win for x in e)
        return {"n": self.i1 - self.i0, "ok": len(e) - f - s, "fast": f, "slow": s, "miss": len(self.miss),
                "empty": self.empty, "mean": sum(e) / len(e) if e else None}
