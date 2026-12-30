"""DM Note 플러그인에 값 보내기 (수정판에서 추가한 기능, 원본 DmJudge에는 없음)

DM Note(키뷰어)에 dmnote/dmjudge.js 를 플러그인으로 넣으면 이 주소(127.0.0.1:8790/live)에 붙어서 방금 친 노트의 오차와
이번 곡 STD·AVG를 받아 간다. 이 PC 안에서만 열리고 읽기만 된다. 보는 곳이 없으면 아무 계산도 하지 않는다.
부호는 화면 표시와 같다 (느림 +, 빠름 -)."""
from __future__ import annotations

import json
import os
import re
import threading
import time

PORT = 8790
KEEP = 24                     # 한 번에 보내는 최근 노트 수
STAT_MS = 500.0               # 통계를 다시 보내는 간격
# DM Note 창과 이 PC의 페이지만 읽을 수 있게 (다른 웹사이트는 거절)
_OK = re.compile(r"^(https?://(tauri\.localhost|localhost|127\.0\.0\.1)(:\d+)?|tauri://localhost)$")


EXE = "DM NOTE.exe"
STORE = os.path.join(os.environ.get("APPDATA", ""), "com.dmnote.desktop", "store-v2.json")      # DM Note 2.2 설정
JS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dmnote", "dmjudge.js")


def _store(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def browser_url(path=STORE):
    """DM Note OBS 모드 화면의 주소 (스팀 오버레이 브라우저에 넣을 것). OBS 모드가 꺼져 있으면 None"""
    try:
        j = _store(path)
        if j.get("obsModeEnabled") and j.get("obsPort") and j.get("obsToken"):
            return "http://127.0.0.1:%d/?token=%s" % (int(j["obsPort"]), j["obsToken"])
    except (OSError, ValueError, TypeError):
        pass
    return None


def install(panels=True, path=STORE, js=JS):
    """DM Note가 꺼져 있을 때만: 플러그인을 넣거나 새 것으로 바꾸고, panels면 네 키 탭에 판정 패널을 하나씩 둔다.
    모르는 형식이면 건드리지 않음. 바꾸기 전 설정은 옆에 한 벌 남긴다. 반환: 바꿨으면 True"""
    import copy
    import shutil
    import uuid
    if not os.path.isfile(path):
        return False
    j = _store(path)
    ps, scenes = j["customJs"]["plugins"], j["elementDocument"]["scenes"]
    before = copy.deepcopy(j)
    with open(js, encoding="utf-8") as f:
        code = f.read()
    e = next((p for p in ps if p.get("name") == "dmjudge.js"), None)
    if e is None:
        ps.append({"content": code, "enabled": True, "id": str(uuid.uuid4()), "name": "dmjudge.js", "path": js})
        j["useCustomJs"] = True
    elif e.get("content") != code:
        e["content"], e["path"] = code, js
    for tab in ("4key", "5key", "6key", "8key") if panels else ():
        nodes = (scenes.get(tab) or {}).get("nodes") or []
        fr = [n["frame"] for n in nodes if n.get("kind") == "key"]
        if not fr or any(n.get("kind") == "plugin:dmjudge" for n in nodes):
            continue
        w, h = 259.0, 150.0
        x = round((min(f["x"] for f in fr) + max(f["x"] + f["width"] for f in fr) - w) / 2.0)
        y = round(max(f["y"] + f["height"] for f in fr) + 15.0)
        i = str(uuid.uuid4())
        nodes.append({"frame": {"height": h, "rotation": 0.0, "width": w, "x": float(x), "y": float(y)}, "id": "dmjudge::" + i,
                      "kind": "plugin:dmjudge", "type": "element", "values": dict(PANEL),
                      "legacy": {"order": 0, "pluginEntry": {"instanceId": i, "measuredSize": {"height": h, "width": w},
                                                             "position": {"x": float(x), "y": float(y)}, "settings": dict(PANEL), "tabId": tab}}})
    if j == before:
        return False
    keep = path + ".before-dmjudge"
    if not os.path.exists(keep):
        shutil.copyfile(path, keep)
    tmp = path + ".dmjudge-new"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(j, f, ensure_ascii=False, indent=2)
    _store(tmp)
    os.replace(tmp, path)
    return True


VIEW = """<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><title>DM Note</title>
<style>html,body{margin:0;height:100%;background:#000;overflow:hidden}iframe{position:absolute;left:0;top:0;width:1600px;height:1400px;border:0;
transform-origin:0 0;visibility:hidden}p{color:#999;font:14px 'Malgun Gothic',sans-serif;text-align:center;margin:20px 8px}
#o{display:none;position:absolute;left:0;right:0;bottom:0;margin:0;padding:10px 0;background:#000;color:#fff;font-weight:700}</style>
<p id="p">DM Note를 기다리는 중...</p><iframe id="f"></iframe><p id="o">디맥냥이를 켜 주세요</p><script>
const U = __URL__, f = document.getElementById("f"), p = document.getElementById("p");
let box = null, seen = 0, wait = 6000, lost = false, told = false;
// 디맥냥이가 꺼짐: DM Note도 같이 꺼져 패널이 멈춰 있을 수 있으므로 여기서도 알림 (패널이 이미 알리고 있으면 안 띄움)
const off = () => { document.getElementById("o").style.display = lost && !told ? "block" : "none"; };
const fit = () => { // 배치 전체가 창에 들어가게 줄이거나 키우고 가운데에 둠
  if (!box) return;
  const [x, y, w, h] = box, k = Math.min(innerWidth / w, innerHeight / h);
  f.style.transform = `translate(${(innerWidth - w * k) / 2 - x * k}px, ${(innerHeight - h * k) / 2 - y * k}px) scale(${k})`;
  f.style.clipPath = `inset(${y}px ${1600 - x - w}px ${1400 - y - h}px ${x}px)`;
  f.style.visibility = "visible"; p.style.display = "none";
};
const load = () => { seen = Date.now(); f.src = "about:blank"; setTimeout(() => { f.src = U; }, 50); };
addEventListener("resize", fit);
addEventListener("message", (e) => {
  if (e.source === f.contentWindow && e.data && typeof e.data.dmjudgeOff === "boolean") { told = e.data.dmjudgeOff; off(); return; }
  const b = e.source === f.contentWindow && e.data && e.data.dmjudge;
  if (!Array.isArray(b) || b.length !== 4 || !b.every(Number.isFinite) || b[2] < 2 || b[3] < 2 || b[2] >= 1600 || b[3] >= 1400) return;
  seen = Date.now(); wait = 6000;
  if (String(b) !== String(box)) { box = b; fit(); }
});
if (U) {
  load();
  setInterval(() => { if (Date.now() - seen > wait) { wait = Math.min(wait * 2, 60000); load(); } }, 1000); // DM Note를 껐다 켜면 다시 붙음
} else p.textContent = "DM Note 설정에서 [OBS 모드 활성화]를 켠 뒤 새로고침해 주세요.";
const es = new EventSource("/live"); // 디맥냥이를 껐다 켜면 새로 고침
es.onerror = () => { lost = true; setTimeout(off, 1500); };
es.onopen = () => { if (lost) location.reload(); };
</script></html>"""


def installed(path=STORE):
    """DM Note 설정에 플러그인이 들어 있는지. 읽을 수 없으면 True (모르면 안내하지 않음)"""
    try:
        return any(p.get("name") == "dmjudge.js" for p in _store(path)["customJs"]["plugins"])
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return True


PANEL = {"back": 80, "fast": "#5AC8FF", "fontSize": 14, "on": True, "onlyPlay": False, "range": 60, "showAbs": False, "showAvg": True,
         "showBar": True, "showCount": True, "showLabel": True, "showMs": True, "showNotes": False, "showStd": True, "slow": "#FF6E5F",
         "text": "#FFFFFF"}


def opts(cfg):
    o = {"exe": "", "auto": False, "show": True, "keys": True, "black": True, "side": True, "panels": False}
    if isinstance(cfg.get("dmnote"), dict):
        o.update(cfg["dmnote"])
    return o


def find_exe(cfg):
    """DM Note 실행 파일: 직접 고른 것, 없으면 디맥냥이 옆 폴더에서 찾음"""
    import glob
    import os
    from .config import app_dir
    p = opts(cfg)["exe"]
    if p and os.path.isfile(p):
        return p
    up = glob.escape(os.path.dirname(os.path.abspath(app_dir())))
    m = [x for x in glob.glob(os.path.join(up, "*", EXE)) + glob.glob(os.path.join(up, EXE)) if os.path.isfile(x)]
    return max(m, key=os.path.getmtime) if m else ""


def pids():
    """켜져 있는 DM Note의 프로세스 번호들 (프로그램 이름만 봄)"""
    import ctypes
    from ctypes import wintypes as wt

    class E(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("pid", wt.DWORD), ("heap", ctypes.c_size_t), ("mod", wt.DWORD),
                    ("threads", wt.DWORD), ("parent", wt.DWORD), ("pri", ctypes.c_long), ("flags", wt.DWORD), ("name", wt.WCHAR * 260)]
    k = ctypes.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.restype = wt.HANDLE
    for f in (k.Process32FirstW, k.Process32NextW):
        f.argtypes = [wt.HANDLE, ctypes.POINTER(E)]
    k.CloseHandle.argtypes = [wt.HANDLE]
    h, e, got = k.CreateToolhelp32Snapshot(2, 0), E(), []
    e.dwSize = ctypes.sizeof(E)
    try:
        ok = k.Process32FirstW(h, ctypes.byref(e))
        while ok:
            if e.name.lower() == EXE.lower():
                got.append(e.pid)
            ok = k.Process32NextW(h, ctypes.byref(e))
    finally:
        k.CloseHandle(h)
    return got


def running():
    return bool(pids())


def quit_app():
    """DM Note를 끔. 설정은 바꿀 때마다 바로 저장돼서 남고, 키 누른 횟수와 창 위치만 마지막 저장 때로 돌아갈 수 있음.
    관리자 권한으로 켠 DM Note는 끌 수 없어서 False"""
    import ctypes
    from ctypes import wintypes as wt
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.argtypes, k.OpenProcess.restype = [wt.DWORD, wt.BOOL, wt.DWORD], wt.HANDLE
    k.TerminateProcess.argtypes = [wt.HANDLE, wt.UINT]
    k.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
    k.CloseHandle.argtypes = [wt.HANDLE]
    for p in pids():
        h = k.OpenProcess(0x100001, False, p)     # 끄기 + 꺼질 때까지 기다리기
        if h:
            k.TerminateProcess(h, 0)
            k.WaitForSingleObject(h, 500)
            k.CloseHandle(h)
    return not running()


def launch(exe, flags=0):
    """DM Note를 켬. 원래는 켤 때마다 관리자 권한을 묻는데, 디맥냥이와 같은 일반 권한으로 켜서 묻지 않게 함"""
    import os
    import subprocess
    return subprocess.Popen([exe], cwd=os.path.dirname(exe), env=dict(os.environ, __COMPAT_LAYER="RunAsInvoker"), creationflags=flags)


class DmNote:
    def __init__(self, cfg, session, port=PORT):
        self.cfg, self.ses, self.port = cfg, session, port
        self.cond = threading.Condition()
        self.rev, self.text, self.clients, self.closed = 0, "", 0, False
        self.httpd = None
        self._next = 0.0          # 포트를 못 열었을 때 다시 해 볼 시각
        self._rev = None
        self._at = -1e9
        self._last = -1e18        # 마지막으로 보낸 노트를 누른 시각
        self._id = 0
        self._hits = []           # [번호, 오차]
        self._mode = [None, None, 0.0]        # DM Note에 알린 버튼, 방금 본 버튼, 그 버튼을 처음 본 시각
        self._want, self._busy = None, False
        self._since = 0.0                     # 곡을 치기 시작한 시각
        self._lobby = (None, 0.0)             # 대기실에서 읽은 버튼과 처음 읽은 시각

    def _start(self, now):
        if now < self._next:
            return False
        self._next = now + 10000.0
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        me = self

        class Server(ThreadingHTTPServer):
            allow_reuse_address = False      # 윈도우에서는 켜 두면 두 프로그램이 같은 포트를 같이 열어 버림
            daemon_threads = True

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                org, host = self.headers.get("Origin"), (self.headers.get("Host") or "").lower()
                if host not in ("127.0.0.1:%d" % me.port, "localhost:%d" % me.port) or (org and not _OK.match(org)):
                    return self.send_error(403)
                if self.path.split("?", 1)[0] == "/view":       # 스팀 브라우저에 띄울 화면: DM Note 화면을 창 크기에 맞춤
                    b = VIEW.replace("__URL__", json.dumps(browser_url())).encode()
                    self.send_response(200)
                    for k, v in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"),
                                 ("Content-Security-Policy", "frame-ancestors 'none'"), ("Referrer-Policy", "no-referrer")):
                        self.send_header(k, v)
                    self.end_headers()
                    self.wfile.write(b)
                    return
                if self.path.split("?", 1)[0] != "/live":
                    return self.send_error(404)
                with me.cond:
                    if me.clients >= 8:
                        full = True
                    else:
                        full = False
                        me.clients += 1
                if full:
                    return self.send_error(503)
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    if org:
                        self.send_header("Access-Control-Allow-Origin", org)
                    self.end_headers()
                    self.wfile.write(b": hi\n\n")
                    self.wfile.flush()
                    rev = -1
                    while not me.closed:
                        with me.cond:
                            me.cond.wait_for(lambda: me.rev != rev or me.closed, timeout=5.0)
                            new, rev, text = me.rev != rev, me.rev, me.text
                        self.wfile.write(("data: %s\n\n" % text if new and text else ": ping\n\n").encode())
                        self.wfile.flush()
                except (OSError, ValueError):
                    pass
                finally:
                    with me.cond:
                        me.clients -= 1

        try:
            self.httpd = Server(("127.0.0.1", self.port), H)
        except OSError:
            return False
        threading.Thread(target=lambda h=self.httpd: h.serve_forever(poll_interval=0.2), daemon=True).start()
        threading.Thread(target=self._watch, daemon=True).start()
        return True

    def update(self):
        """메인 루프에서 매번 불림. 여기서 난 오류가 측정을 멈추지 않게 한 번 적고 끔"""
        if self.closed:
            return
        try:
            self._update()
        except Exception:
            from .config import log_error
            log_error("DM Note")
            self.close()

    def _update(self):
        """보는 곳이 없거나 바뀐 게 없으면 바로 돌아감"""
        now = time.perf_counter() * 1000.0
        if self.httpd is None and not self._start(now):
            return
        if self.clients <= 0:
            self._at = -1e9
            return
        ses = self.ses
        if ses.disp_rev == self._rev and now - self._at < STAT_MS:
            return
        self._rev, self._at = ses.disp_rev, now
        cfg = self.cfg
        js = float(cfg.get("judge_setting_ms", 0)) + float(cfg.get("calib_ms", 0.0))
        for it in ses.recent_presses(max(self._last + 0.001, now - 3000.0)):
            self._id += 1
            self._hits.append([self._id, round(it[2] + js, 1)])
            self._last = it[0]
        del self._hits[:-KEEP]
        self._send({**self._ctl(now), "off": not opts(cfg)["show"], "play": bool(ses.in_song()), "fs": round(ses.fs_range(), 2),
                    "win": round(float(cfg.get("window_ms", 125.0 / 3.0)), 2), "hits": self._hits, "song": self._song()})

    def _ctl(self, now):
        """DM Note의 키 탭·배경. 대기실에서 고른 버튼은 3초 그대로일 때, 곡에서 알아낸 버튼은 1초 그대로일 때 옮김"""
        o, m = opts(self.cfg), self._mode
        v, playing = self.ses.active_mode(), bool(self.ses.in_song())
        self._busy = playing and (getattr(self.ses, "_end_t", None) is None or self.ses.in_song(3000.0))      # 판정선이 사라지고(곡 끝) 3초 동안 안 치면 화면을 다시 봄
        if v != m[1]:
            m[1], m[2] = v, now
        if m[0] is None or (v != m[0] and now - m[2] >= 1000.0):
            m[0] = self._want = v
        if not playing:
            self._since = now
        seen, at = self._lobby
        if seen and now - at >= 3000.0:
            self._want = seen
        elif not seen and playing and now - max(self._since, m[2]) >= 1500.0:
            self._want = m[0]                 # 대기실에 고른 버튼이 안 나오는 대결모드 등: 곡에서 알아낸 버튼을 따름
        w = self._want
        return {"key": {"4B": "4key", "5B": "5key", "6B": "6key", "8B": "8key", "OBS": "4key"}.get(w) if o["keys"] else None,
                "obs": w == "OBS", "black": bool(o["black"]), "side": bool(o["side"])}

    def _watch(self):
        """대기실·래더 대기화면의 버튼 읽기. 측정을 방해하지 않게 따로 돌고, 치는 중에는 화면을 보지 않음"""
        from . import lobby
        seen = 0.0
        try:
            while not self.closed:
                time.sleep(0.5)
                now = time.perf_counter() * 1000.0
                v = lobby.look() if self.clients > 0 and not self._busy and opts(self.cfg)["keys"] and lobby.game_fg() else None
                if v:
                    seen = now
                elif self._lobby[0] and not self._busy and now - seen < 1200.0:
                    continue                # 화면 전환이나 마우스에 잠깐 가린 것은 넘어감
                if v != self._lobby[0]:
                    self._lobby = (v, now)
        except Exception:
            from .config import log_error
            log_error("DM Note 대기실 읽기")
            self._lobby = (None, 0.0)

    def _song(self):
        import numpy as np
        v = self.ses.song_fs()                # 본체가 0.5초마다 세어 둔 것을 같이 씀
        j = getattr(self.ses, "_song_j", None)
        if not v or j is None:
            return None
        j = j[np.abs(j) < 150.0]              # 엉뚱한 노트와 짝지어진 것은 뺌 (곡 끝 한 줄 분석과 같음)
        if not len(j):
            return None
        return {"n": int(len(j)), "std": round(float(j.std()), 1), "avg": round(float(j.mean()), 1) + 0.0,
                "abs": round(float(np.abs(j).mean()), 1), "fast": v[0], "slow": v[1]}

    def _send(self, d):
        t = json.dumps(d, separators=(",", ":"))
        if t == self.text and self.rev:
            return
        with self.cond:
            self.text, self.rev = t, self.rev + 1
            self.cond.notify_all()

    def close(self):
        h, self.httpd = self.httpd, None
        self._next = float("inf")
        with self.cond:
            self.closed = True
            self.cond.notify_all()
        if h is not None:
            try:
                h.shutdown()
                h.server_close()
            except Exception:
                pass