"""오답노트 글 번역 (lang_coach_<언어>.json이 있는 언어만 됨). 계산과 글 만들기는 모두 한국어 그대로 하고, 다 만든 글을 마지막에 바꾼다.

오답노트는 '%s에서 %s 크게 튐'처럼 틀에 말을 넣고 그런 글을 다시 이어 붙인다. 그래서 글을 틀에 맞춰 되짚되,
%s 자리에는 아는 말(패턴·버튼·손)이나 다시 번역되는 글만 받는다. 조각만 바뀐 뒤섞인 글은 나오지 않는다: 줄마다 다 되거나, 한국어 그대로다.
번역의 {0}{1}은 틀의 몇 번째 자리인지, {1:늦게=遅い;일찍=早い}는 그 자리의 말을 이 문장에 맞는 꼴로 바꾸라는 뜻.
"""
from __future__ import annotations

import json
import os
import re

from . import lang

_HAN = re.compile("[가-힣]")
_SPEC = re.compile(r"%(?:%|[+-]?0?\d*(?:\.\d+)?([sdf]))")
_NUM = re.compile(r"[+\-−]?[\d,]*\.?\d+")
_SLOT = re.compile(r"\{(\d+)(?::([^}]*))?\}")
_LANE = re.compile(r"(왼쪽 사이드|오른쪽 사이드|왼쪽 트리거|오른쪽 트리거|레인 \w+)( \([^가-힣]*\))?")
_NOTE = re.compile(r"(\d+:\d\d )(.+?)( [+\-−][\d.]+)?( …)?")            # '0:12 레인 3 (D) 폭타 +60.3'
_JOSA = ("이에요", "예요", "으로", "을", "를", "이", "가", "은", "는", "로")
_MARK = {"ja": ("、", "・", "。"), "zh": ("、", "、", "。"), "zht": ("、", "、", "。"), "en": (", ", "/", ".")}      # 늘어놓는 쉼표, 가운뎃점, 마침표
_CAP = re.compile(r"(?:^[^\w\[(]*|^\d+[.)] |(?<=[.!?\n] )|\n|  —  )[a-z]")          # 영어: 줄과 문장의 첫 글자는 대문자로
_ONE = re.compile(r"(?<![\d.,/:~+\-])1 ((?:other |missed |smaller |small |scattered |more |different |long )*(?:note|song|group|chord|time|miss|point|issue|outlier|habit|mistake|swap|mash|press|transition|spot|BREAK))(?:es|s)\b")
_THE = re.compile(r"\b(on|in|with) (?=(?:(?:left|right) hand|center lane)\b)")
_NUMBER = re.compile(r"(\d+[.)] )(.+)", re.S)                         # '1. 할 일', '2) 할 일'
_HEAD = re.compile(r"\S+(?: %d)?\. %s")                              # '오답 %d. %s'처럼 앞에 붙는 말: 다른 틀보다 먼저 맞춤
_PLACE = re.compile(r"\d+:\d\d[^가-힣,]*(?:부근 )?(?:\(\d+개\))?(?:, \d+:\d\d[^가-힣,]*(?:부근 )?(?:\(\d+개\))?)+")      # '0:12~0:21 (27개), 1:54 부근 (7개)'


def _english(t):
    """이어 붙인 영어 글 다듬기: 하나일 때 -s 빼기, the, 첫 글자 대문자"""
    return _CAP.sub(lambda m: m.group()[:-1] + m.group()[-1].upper(), _THE.sub(r"\1 the ", _ONE.sub(r"1 \1", t)))

_name = None                                   # 지금 읽어 둔 언어
_exact, _forms, _heads, _memo = {}, [], [], {}
STEPS = 1500                                   # 한 줄에서 살펴볼 조각 수 (모르는 글이 길어도 오래 걸리지 않게. 보통은 수십)
_left = [0]
_titles = {}                                   # 지금 만드는 오답노트의 곡 이름
miss = set()                                   # 번역하지 못한 글 (시험 도구가 봄)


def _path(name):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang_coach_%s.json" % name)


def ready():
    """지금 언어로 오답노트를 번역할 수 있나"""
    return lang.cur != "ko" and _load(lang.cur)


def _load(name):
    global _name
    if _name == name:
        return bool(_exact)
    _exact.clear(), _forms.clear(), _heads.clear(), _memo.clear()
    _name = name
    try:
        with open(_path(name), encoding="utf-8") as f:
            d = json.load(f)
    except Exception:                          # 이 언어는 번역이 없음: 한국어로
        return False
    for ko, to in d.items():
        lits, kinds, at = [""], [], 0
        for m in _SPEC.finditer(ko):
            lits[-1] += ko[at:m.start()]
            at = m.end()
            if m.group(1):
                kinds.append(m.group(1))
                lits.append("")
            else:
                lits[-1] += "%"
        lits[-1] += ko[at:]
        if kinds:
            _forms.append((max(lits, key=len), lits, kinds, to, bool(_HEAD.match(ko))))
        else:
            _exact[ko] = _exact[lits[0]] = to
    _forms.sort(key=lambda x: (not x[4], -sum(map(len, x[1]))))                    # 글자가 많이 맞는 틀부터
    _heads.extend(sorted((k for k in _exact if len(k) > 3 or k[-1:] in " :"), key=len, reverse=True))
    return True


def _term(s):
    """패턴·버튼·손처럼 뒤에 조사가 붙는 말"""
    if s in _exact:
        return _exact[s]
    if s in _titles:
        return _titles[s]
    m = _LANE.fullmatch(s)
    if m:
        a = m.group(1)
        return (_exact[a] if a in _exact else _exact["레인 "] + a[3:]) + (m.group(2) or "")
    return None


def _slots(s, lits, kinds):
    """글을 틀에 맞춤 → 자리마다 (원래 글, 번역), 안 맞으면 None. 같은 글자가 여러 번 나오면 되는 곳을 찾음"""
    def go(i, at):
        nxt, last = lits[i + 1], i + 1 == len(kinds)
        ends = [len(s) - len(nxt)] if last else None
        if last and (ends[0] < at or not s.endswith(nxt)):
            return None
        p = at - 1
        while True:
            if last:
                if p >= at:
                    return None
                p = ends[0]
            else:
                p = s.find(nxt, p + 1) if nxt else p + 1
                if p < 0 or p > len(s):
                    return None
            v = s[at:p]
            t = (v if _NUM.fullmatch(v) else None) if kinds[i] != "s" else _val(v)
            if t is not None:
                r = [] if last else go(i + 1, p + len(nxt))
                if r is not None:
                    return [(v, t)] + r
    return go(0, len(lits[0])) if s.startswith(lits[0]) else None


def _fill(to, got):
    def one(m):
        ko, t = got[int(m.group(1))]
        for x in (m.group(2) or "").split(";"):
            a, _, b = x.partition("=")
            if b and a == ko:
                return b
        return t
    return _SLOT.sub(one, to)


def _val(s):
    """글 → 번역, 다 번역되지 않으면 None"""
    if not _HAN.search(s):
        return s
    if s not in _memo:
        if _left[0] <= 0:
            return None
        _left[0] -= 1
        _memo[s] = None
        t = _memo[s] = _find(s)
        return t
    return _memo.get(s)


def _find(s):
    t = _term(s)
    if t is not None:
        return t
    for j in _JOSA:
        if s.endswith(j):
            t = _term(s[:-len(j)])
            if t is not None:
                return t
    m = _NUMBER.fullmatch(s)
    if m:
        t = _val(m.group(2))
        return None if t is None else m.group(1) + t
    comma, dot, stop = _MARK.get(_name, _MARK["en"])
    for sep, out, n in (("  —  ", "  —  ", 0), (" · ", " · ", 3), (", ", comma, 3)):      # 노트나 구간을 죽 늘어놓은 줄 (수백 개일 수 있음)
        if s.count(sep) > n:
            p = [_val(x) for x in s.split(sep)]
            if None not in p:
                return out.join(p)
    if _PLACE.fullmatch(s):
        p = [_val(x) for x in s.split(", ")]
        if None not in p:
            return comma.join(p)
    m = _NOTE.fullmatch(s)
    if m:                                      # 노트 하나: 시각, 버튼, 패턴, 오차
        i = m.group(2).find(" ")
        while i > 0:
            a, b = _term(m.group(2)[:i]) or (not _HAN.search(m.group(2)[:i]) and m.group(2)[:i]), _term(m.group(2)[i + 1:])
            if a and b:
                return m.group(1) + a + " " + b + (m.group(3) or "") + (m.group(4) or "")
            i = m.group(2).find(" ", i + 1)
    for key, lits, kinds, to, _h in _forms:
        if key in s:
            got = _slots(s, lits, kinds)
            if got is not None:
                return _fill(to, got)
    for sep, out in ((" · ", " · "), ("  —  ", "  —  "), (", ", comma), (" → ", " → "), (" ↔ ", " ↔ "), ("·", dot), ("\n", "\n")):                     # 같은 것을 죽 늘어놓은 글
        if sep in s[1:]:
            p = [_val(x) for x in s.split(sep)]
            if None not in p:
                return out.join(p)
    for h in _heads:                           # 아는 글로 시작하고 나머지도 번역되는 글
        if s.startswith(h):
            t = _val(s[len(h):])
            if t is not None:
                return _exact[h] + (t.lstrip(" ") if _exact[h][-1:] == "。" else t)
    for m in re.finditer(r"[.!?](?= )| (?=·)|(?=, )", s):              # 문장마다, 꼬리말마다
        i = m.end() if m.group() in ".!?" and m.group() else m.start()
        a = _val(s[:i]) if i else None
        if a is not None:
            b = _val(s[i:])
            if b is None and s[i:i + 1] == " ":
                b = _val(s[i + 1:])
            if b is not None:
                return a + (" " if a[-1:] in (".", "!", "?") and b[:1] != " " else "") + b
    i = s.find(" ")                            # 아는 말 + 나머지
    while i > 0:
        a = s[:i] if not _HAN.search(s[:i]) else _term(s[:i])
        if a is not None:
            b = _val(s[i + 1:])
            if b is not None:
                return a + " " + b
        i = s.find(" ", i + 1)
    if s.endswith("."):
        t = _val(s[:-1])
        return None if t is None else t + stop
    return None


def tr(s):
    if not isinstance(s, str) or not s or not _HAN.search(s) or not ready():
        return s
    if len(_memo) > 20000:
        _memo.clear()
    _left[0] = STEPS + s.count(" · ") * 6
    t = _val(s)
    if t is None:
        _memo.clear()                          # 조각을 다 못 살펴보고 '없음'으로 적힌 것이 남지 않게
        miss.add(s)
        return s
    return _english(t) if _name == "en" else t


def lines(rows, title=None):
    """오답노트 줄들([(모양, 글, …)])을 지금 언어로. title: 줄 안에 그대로 들어가는 곡 이름"""
    if not ready():
        return rows
    if title and _HAN.search(title):
        t = lang.tr(title)
        if _titles != {title: t}:
            _titles.clear(), _memo.clear()
            _titles[title] = t
    out = []
    for r in rows:
        if r[0] == "row":
            r = (r[0], tuple(tr(x) for x in r[1]))
        else:
            r = (r[0],) + tuple(tr(x) if isinstance(x, str) else x for x in r[1:])
        out.append(r)
    return out
