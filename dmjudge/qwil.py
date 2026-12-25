"""판정 결과창 (수정판에서 추가한 기능, 원본 DmJudge에는 없음)

곡이 끝나면 그 곡의 노트별 오차를 result_view/latest.js 로 쓴다. result_view/index.html 을 브라우저에 한 번 열어 두면
2초마다 이 파일을 다시 읽어 새 곡으로 바뀐다. 창을 앞으로 띄우지 않으므로 게임 포커스를 뺏지 않는다.
"""
from __future__ import annotations

import json
import os
import shutil

from .config import app_dir

KEEP = 30


def folder():
    return os.path.join(app_dir(), "result_view")


def song(rec):
    """results.json의 곡 기록 → 결과창 자료. 오차는 판정 기준(- 빠름, + 느림)"""
    c = float(rec.get("calib", 0.0))
    ms = [round(float(e) + c, 2) for e in rec["e0"]]
    tn = rec.get("tn")
    if not isinstance(tn, list) or len(tn) != len(ms):
        tn = None                                        # 결과창을 붙이기 전에 친 곡: 시각이 없음
    return {"id": rec.get("ts") or rec.get("when"), "when": rec.get("when", ""), "mode": rec.get("mode", ""),
            "gmode": rec.get("gmode", ""), "title": rec.get("title") or "", "diff": rec.get("diff") or "", "judge": rec.get("judge", "normal"), "win": float(rec.get("win", 125.0 / 3.0)),
            "game": rec.get("game"), "score": rec.get("score"), "t": tn, "ms": ms}


def publish(results):
    """최근 곡들을 결과창 파일로 씀"""
    d = folder()
    os.makedirs(d, exist_ok=True)
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qwil.html")
    shutil.copyfile(src, os.path.join(d, "index.html"))
    songs = [song(r) for r in results[-KEEP:] if r.get("e0")]
    p = os.path.join(d, "latest.js")
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        f.write("dmResult(" + json.dumps(songs, ensure_ascii=False) + ");\n")
    os.replace(p + ".tmp", p)
    return os.path.join(d, "index.html")


def open_view(results):
    p = publish(results)
    try:
        os.startfile(p)                                  # 주소(file://)로 열면 한글 폴더에서 실패해 기본 브라우저 대신 엣지로 열림
    except OSError:
        import pathlib
        import webbrowser
        webbrowser.open(pathlib.Path(p).as_uri())
