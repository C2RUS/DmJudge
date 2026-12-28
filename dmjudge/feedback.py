"""[의견 보내기]: 사용자가 쓴 글을 만든 사람의 구글 폼으로 보냄. [보내기]를 눌렀을 때만, 쓴 글과 버전만 보냄.
기록·설정·키 입력·화면은 보내지 않고, 답장받을 곳은 안 쓰면 빈칸 그대로 감(익명). 모인 글은 구글 폼의 [응답]에서 봄."""
from __future__ import annotations

FORM = "1FAIpQLSfN5IGwpoDBXlD3SMCgNttwL9SGTNMg2P5f_Q46TgqrfLqLFg"      # 구글 폼 주소의 /d/e/ 뒤 글자
ENTRY = {"text": "entry.1598035909", "who": "entry.1207967218", "ver": "entry.1079556125"}      # 폼 칸 번호 (entry.숫자)
MAX = 3000


def url():
    return "https://docs.google.com/forms/d/e/%s/formResponse" % FORM


def version():
    from . import edition, update
    return "v%s %s" % (update.VERSION, edition.name())


def body(text, who=""):
    """보낼 내용 전부 (이 셋 말고는 아무것도 안 보냄)"""
    return {ENTRY["text"]: text.strip()[:MAX], ENTRY["who"]: who.strip()[:100], ENTRY["ver"]: version()}


def send(text, who=""):
    """보내고 구글이 받았는지 확인. 안 되면 OSError"""
    import urllib.parse
    import urllib.request
    q = urllib.request.Request(url(), urllib.parse.urlencode(body(text, who)).encode("ascii"), {"User-Agent": "DmJudge"})
    with urllib.request.urlopen(q, timeout=15) as r:              # 칸이 안 맞으면 400 → HTTPError(OSError)
        if r.status != 200 or "formResponse" not in r.geturl():   # 폼을 닫아 두면 closedform, 로그인을 요구하면 다른 주소로 감
            raise OSError("의견 받는 곳이 닫혀 있음")
