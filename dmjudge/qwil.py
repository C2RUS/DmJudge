"""판정 결과창: 노트별 오차와 STD·AVG를 브라우저로 본다

리듬게임 Qwilight의 결과 화면에서 영감을 받아 직접 만들었다 (Qwilight의 코드나 이미지는 쓰지 않음).
[결과창 열기]를 한 번이라도 누른 뒤부터, 곡이 끝나면 남긴 곡들의 노트별 오차를 result_view/latest.js 로 쓴다. result_view/index.html 을 브라우저에 한 번 열어 두면
2초마다 작은 ver.js 만 확인하고, 바뀌었을 때만 latest.js 를 다시 읽는다 (1000곡이면 18MB쯤이라 치는 중에 부담이 되지 않게). 창을 앞으로 띄우지 않으므로 게임 포커스를 뺏지 않는다.
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import threading
import time

from .config import app_dir

_LOCK, _ASK = threading.Lock(), [0]
_ADDR = [""]                 # 결과창이 삭제를 부탁할 주소 (serve가 채움)
_DONE = {}                    # 곡 시각 → (바뀌었는지 볼 값, 만들어 둔 글). 곡이 끝날 때마다 전부 다시 계산하지 않게


def folder():
    return os.path.join(app_dir(), "result_view")


def wrong(ms, game, win, tol=8.0):
    """게임 결과로는 나올 수 없는 측정값의 번호들 (키 입력이 엉뚱한 노트와 짝지어진 것).
    100% 밖 노트를 나쁜 순서로 게임 판정과 하나씩 맞대어, 그 판정의 가장 먼 오차보다 tol(ms) 넘게 벗어난 것만 고른다.
    게임이 준 판정으로 설명되는 큰 실수는 남긴다. BREAK는 친 노트가 아니라서 세지 않는다"""
    if not game or len(game) not in (3, 12):
        return set()
    step = win * 0.4                                     # 한 단계 폭 (analysis.grade_levels와 같음)
    if len(game) == 12:
        far = [win + k * step for k in range(10, 0, -1) for _ in range(int(game[k]))]
    else:                                                # 오픈매치·미션: 1~90%가 한 칸이라 가장 먼 1%까지 허락
        far = [win + 10 * step] * int(game[1])
    bad = set()
    for i in sorted(range(len(ms)), key=lambda i: -abs(ms[i])):
        if abs(ms[i]) <= (far[0] if far else win) + tol:
            if not far:
                break
            far.pop(0)
        else:
            bad.add(i)
    return bad


def level(rec):
    """곡 레벨 (songdb.json). 곡 이름을 읽을 때 적어 둔 것, 없으면(예전 기록) 제목이 하나뿐인 곡만 찾는다"""
    if rec.get("lv") or not rec.get("title") or not rec.get("diff"):
        return rec.get("lv")
    from . import songs
    m = [s for s in songs.load() if s["name"] == rec["title"]]
    p = songs.pattern_info(m[0], rec.get("mode"), rec["diff"]) if len(m) == 1 else None
    return p[0] if p else None


def song(rec):
    """results.json의 곡 기록 → 결과창 자료. 오차는 판정 기준(- 빠름, + 느림)"""
    c = float(rec.get("calib", 0.0))
    ms = [round(float(e) + c, 2) for e in rec["e0"]]
    tn = rec.get("tn")
    if not isinstance(tn, list) or len(tn) != len(ms):
        tn = None                                        # 결과창을 붙이기 전에 친 곡: 시각이 없음
    win = float(rec.get("win", 125.0 / 3.0))
    bad = wrong(ms, rec.get("game"), win)
    if bad:
        ms = [x for i, x in enumerate(ms) if i not in bad]
        tn = tn and [x for i, x in enumerate(tn) if i not in bad]
    return {"id": rec.get("ts") or rec.get("when"), "when": rec.get("when", ""), "mode": rec.get("mode", ""),
            "gmode": rec.get("gmode", ""), "title": rec.get("title") or "", "diff": rec.get("diff") or "", "lv": level(rec), "judge": rec.get("judge", "normal"), "win": win, "drop": len(bad),
            "game": rec.get("game"), "score": rec.get("score"), "t": tn, "ms": ms}


def _text(rec):
    k = rec.get("ts") or rec.get("when")
    sig = json.dumps([rec.get(x) for x in ("title", "diff", "lv", "game", "score", "calib", "judge", "win", "gmode", "mode")] + [len(rec["e0"])])
    if _DONE.get(k, ("",))[0] != sig:
        _DONE[k] = (sig, json.dumps(song(rec), ensure_ascii=False, separators=(",", ":")))
    return _DONE[k][1]


def _put(p, text):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(p + ".tmp", p)


def publish_later(results):
    """곡이 끝났을 때: 창이 멈칫하지 않게 따로 씀. 밀리면 가장 새것만 쓴다. 결과창을 연 적이 없으면 아무것도 안 함"""
    if not os.path.isdir(folder()):
        return
    _ASK[0] += 1
    n, rs = _ASK[0], list(results)

    def work():
        with _LOCK:
            if n == _ASK[0]:
                try:
                    _write(rs)
                except Exception:
                    from .config import log_error
                    log_error("결과창")
    threading.Thread(target=work).start()


def publish(results):
    """남긴 곡들을 결과창 파일로 바로 씀. 반환: index.html 경로"""
    with _LOCK:
        _ASK[0] += 1
        return _write(list(results))


def _write(results):
    if len(_DONE) > len(results) + 50:                   # 지운 곡의 글은 버림
        live = {r.get("ts") or r.get("when") for r in results}
        for k in [k for k in _DONE if k not in live]:
            del _DONE[k]
    d = folder()
    os.makedirs(d, exist_ok=True)
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qwil.html")
    shutil.copyfile(src, os.path.join(d, "index.html"))
    _put(os.path.join(d, "latest.js"), "dmResult([" + ",".join([_text(r) for r in results if r.get("e0")]) + "]);\n")
    _put(os.path.join(d, "ver.js"), 'dmVer("%d","%s");\n' % (time.time_ns(), _ADDR[0]))          # 자료를 다 쓴 뒤에 알림
    return os.path.join(d, "index.html")


def serve(root, handle, results=None):
    """결과창에서 누른 삭제·되돌리기를 받는 곳. 이 PC(127.0.0.1)에서만 열리고, 주소에 켤 때마다 바뀌는 비밀 글자가 들어 있어
    다른 웹사이트는 부를 수 없다. 이미 열려 있으면 그대로 둔다. handle(부탁)은 메인 스레드에서 부르고, 돌려준 dict를 결과창에 답한다"""
    if _ADDR[0]:
        return None
    from collections import deque
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    path, asks = "/" + secrets.token_urlsafe(18), deque()

    class H(BaseHTTPRequestHandler):
        timeout = 5

        def reply(self, code, body=None):
            b = json.dumps(body or {}).encode()
            self.send_response(code)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_OPTIONS(self):
            self.reply(200 if self.path == path else 404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            if self.path != path or not 0 < n < 10000:
                return self.reply(404)
            try:
                ask = json.loads(self.rfile.read(n))
            except ValueError:
                return self.reply(400)
            it = {"ask": ask, "ev": threading.Event(), "ans": None, "dead": False}
            asks.append(it)
            if not it["ev"].wait(4):
                it["dead"] = True                        # 답을 못 준 부탁은 나중에 몰래 처리하지 않음
                return self.reply(503)
            self.reply(200, it["ans"])

        def log_message(self, *a):
            pass

    def pump():
        try:
            while asks:
                it = asks.popleft()
                if not it["dead"]:
                    try:
                        it["ans"] = handle(it["ask"])
                    except Exception:
                        from .config import log_error
                        log_error("결과창 부탁")
                        it["ans"] = {"n": 0}
                    it["ev"].set()
        finally:
            root.after(100, pump)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    _ADDR[0] = "http://127.0.0.1:%d%s" % (srv.server_address[1], path)
    pump()
    if results is not None:
        publish_later(results)                           # 열어 둔 결과창에 새 주소를 알림
    return srv


def open_view(results):
    p = publish(results)
    try:
        os.startfile(p)                                  # 주소(file://)로 열면 한글 폴더에서 실패해 기본 브라우저 대신 엣지로 열림
    except OSError:
        import pathlib
        import webbrowser
        webbrowser.open(pathlib.Path(p).as_uri())
