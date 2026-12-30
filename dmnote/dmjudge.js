// @id dmjudge
// 디맥냥이 판정 패널 (DM Note 플러그인)
// 디맥냥이 수정판이 켜져 있으면 이 PC 안(127.0.0.1:8790)에서 판정 오차를 받아 보여 줍니다. 인터넷으로 보내는 것은 없습니다.
// 부호: 느림 +, 빠름 -

dmn.plugin.defineElement({
  name: "디맥냥이 판정",
  maxInstances: 1,
  resizable: true,
  preserveAxis: "both", // 모서리를 끌어 정한 크기를 지키고, 글자와 막대는 그 크기에 맞춰 커짐
  resizeAnchor: "top-left",
  contextMenu: { create: "디맥냥이 판정 패널 만들기", delete: "디맥냥이 판정 패널 지우기" },

  settings: {
    on: { type: "boolean", default: true, label: "켜기" },
    onlyPlay: { type: "boolean", default: false, label: "곡을 치는 중에만 보이기" },
    showMs: { type: "boolean", default: true, label: "방금 친 노트 ms" },
    showLabel: { type: "boolean", default: true, label: "FAST / SLOW 글자" },
    showBar: { type: "boolean", default: true, label: "판정 막대" },
    range: { type: "number", default: 60, min: 15, max: 200, step: 5, label: "막대 범위 (±ms)" },
    showStd: { type: "boolean", default: true, label: "STD" },
    showAvg: { type: "boolean", default: true, label: "AVG" },
    showAbs: { type: "boolean", default: false, label: "|AVG|" },
    showCount: { type: "boolean", default: true, label: "FAST / SLOW 개수" },
    showNotes: { type: "boolean", default: false, label: "읽은 노트 수" },
    zoom: { type: "number", default: 100, min: 40, max: 150, step: 5, label: "글자 크기 (%)" },
    fast: { type: "color", default: "#5AC8FF", label: "빠름 색" },
    slow: { type: "color", default: "#FF6E5F", label: "느림 색" },
    text: { type: "color", default: "#FFFFFF", label: "글자 색" },
    back: { type: "number", default: 100, min: 0, max: 100, step: 5, label: "배경 진하기 (%)" },
  },

  previewState: {
    preview: true, link: true, play: true, fs: 41.67, win: 41.67,
    hits: [[1, -14.2], [2, 6.1], [3, -3.4], [4, 11.8], [5, 0.9], [6, -7.7], [7, 4.3]],
    song: { n: 1317, std: 10.1, avg: 5.3, abs: 9.1, fast: 0, slow: 2 },
  },

  template: (state, settings, { html }) => {
    const { preview, link, play, fs = 41.67, win = 41.67, hits = [], song } = state;
    const rows = [];
    const sign = (v) => (v > 0 ? "+" : "") + v.toFixed(1);
    if (settings.showStd) rows.push(["STD", song ? song.std.toFixed(1) : "-"]);
    if (settings.showAvg) rows.push(["AVG", song ? sign(song.avg) : "-"]);
    if (settings.showAbs) rows.push(["|AVG|", song ? song.abs.toFixed(1) : "-"]);
    if (settings.showNotes) rows.push(["노트", song ? song.n : "-"]);
    if (settings.showCount) rows.push(["FAST", song ? song.fast : "-", settings.fast], ["SLOW", song ? song.slow : "-", settings.slow]);
    // 칸 크기에 꽉 차는 글자 크기: 내용의 가로·세로(em)로 나눔
    const top = settings.showMs || settings.showLabel;
    const H = 1.2 + (top ? 2.3 : 0) + (settings.showBar ? 2 : 0) + Math.ceil(rows.length / 2) * 1.45;
    const W = rows.length > 1 ? 12.4 : 10.5;
    const zoom = (settings.zoom || 100) / 100;
    const box = `box-sizing: border-box; width: 100%; padding: 0.6em; border-radius: 0.5em; background: rgba(0, 0, 0, ${(settings.back ?? 100) / 100}); color: ${settings.text}; font-family: Pretendard, 'Malgun Gothic', system-ui, sans-serif; font-size: calc(min(100cqw / ${W}, 100cqh / ${H.toFixed(2)}) * ${zoom}); line-height: 1.35; font-variant-numeric: tabular-nums; white-space: nowrap; overflow: hidden;`;
    const fit = (x) => html`<div style="width: 100%; height: 100%; container-type: size;">${x}</div>`;
    if (!settings.on) return preview ? fit(html`<div style="${box} opacity: 0.45;"><span style="font-size: 0.85em;">디맥냥이 판정 (꺼짐)</span></div>`) : html`<div></div>`;
    if (state.off && !preview) return html`<div></div>`; // 디맥냥이의 [판정 패널 보이기]를 끔
    if (!link) return settings.onlyPlay ? html`<div></div>` : fit(html`<div style="${box} opacity: 0.6;"><span style="font-size: 0.85em;">디맥냥이를 켜 주세요</span></div>`); // 옵저버보다 먼저: 꺼지기 전에 받은 옵저버 표시가 남아 있을 수 있음
    if (state.obs && !preview) return fit(html`<div style="${box} text-align: center; font-weight: 700;"><span style="font-size: 1.5em;">옵저버 모드</span></div>`);
    if (settings.onlyPlay && !play) return html`<div></div>`;

    const last = hits.length ? hits[hits.length - 1][1] : null;
    const out = last !== null && Math.abs(last) > fs;
    const color = !out ? settings.text : last < 0 ? settings.fast : settings.slow;
    const R = Math.max(5, settings.range || 60);
    const at = (v) => 50 + (Math.max(-R, Math.min(R, v)) / R) * 50;
    const band = Math.min(win, R);

    return fit(html`
      <div style="${box}">
        ${settings.showMs || settings.showLabel
          ? html`<div style="display: flex; justify-content: center; align-items: baseline; gap: 0.4em; height: 2.3em; font-weight: 700; color: ${color};">
              ${settings.showLabel && out ? html`<span style="font-size: 1.2em;">${last < 0 ? "FAST" : "SLOW"}</span>` : ""}
              ${settings.showMs ? html`<span style="font-size: 1.7em;">${last === null ? "-" : sign(last)}</span>` : ""}
            </div>`
          : ""}
        ${settings.showBar
          ? html`<div style="position: relative; height: 1.3em; margin: 0.2em 0 0.5em;">
              <div style="position: absolute; left: 0; right: 0; top: 50%; height: 2px; margin-top: -1px; background: rgba(255, 255, 255, 0.25);"></div>
              <div style="position: absolute; left: ${at(-band)}%; width: ${at(band) - at(-band)}%; top: 25%; bottom: 25%; background: rgba(110, 231, 160, 0.22);"></div>
              <div style="position: absolute; left: 50%; width: 2px; margin-left: -1px; top: 0; bottom: 0; background: rgba(255, 255, 255, 0.7);"></div>
              ${hits.map((x, i) => {
                const v = x[1], now = i === hits.length - 1;
                const c = Math.abs(v) <= fs ? "#FFD166" : v < 0 ? settings.fast : settings.slow;
                return html`<div key=${x[0]} style="position: absolute; left: ${at(v)}%; width: ${now ? 0.28 : 0.14}em; margin-left: ${now ? -0.14 : -0.07}em; top: ${now ? 0 : 15}%; bottom: ${now ? 0 : 15}%; border-radius: 2px; background: ${c}; opacity: ${now ? 1 : 0.1 + (0.5 * (i + 1)) / hits.length};"></div>`;
              })}
            </div>`
          : ""}
        ${rows.length
          ? html`<div style="display: grid; grid-template-columns: ${rows.length > 1 ? "auto 1fr auto 1fr" : "auto 1fr"}; gap: 0.1em 0.5em;">
              ${rows.map((r) => html`<div key=${r[0]} style="display: contents;"><span style="opacity: 0.7;">${r[0]}</span><span style="text-align: right; font-weight: 700; color: ${r[2] || settings.text};">${r[1]}</span></div>`)}
            </div>`
          : ""}
      </div>
    `);
  },

  onMount: ({ setState, getSettings, onSettingsChange }) => {
    let es = null, timer = null, done = false;
    const stop = () => {
      clearTimeout(timer);
      if (es) es.close();
      es = null;
    };
    const start = () => {
      stop();
      if (done || !getSettings().on) return; // 끄면 연결도 끊어서 디맥냥이도 계산하지 않음
      es = new EventSource("http://127.0.0.1:8790/live");
      es.onmessage = (e) => {
        try {
          setState({ link: true, ...JSON.parse(e.data) });
        } catch (err) {
          console.error("[dmjudge]", err);
        }
      };
      es.onerror = () => {
        setState({ link: false, obs: false, play: false, hits: [], song: null });
        stop();
        timer = setTimeout(start, 3000); // 디맥냥이를 나중에 켜도 저절로 붙음
      };
    };
    onSettingsChange((a, b) => {
      if (a.on === b.on) return;
      if (a.on) start();
      else stop();
    });
    start();
    return () => {
      done = true;
      stop();
    };
  },
});

// 디맥냥이의 크기 맞춤 화면(/view) 안에서 돌 때: 배치가 차지하는 자리를 알려 줘서 창 크기에 맞게 줄이게 함
if (window.__dmn_runtime === "obs" && window.parent !== window) {
  const tell = () => {
    const b = document.querySelector(".dmn-overlay-background"), r = b && b.getBoundingClientRect();
    if (r && r.width > 1) window.parent.postMessage({ dmjudge: [r.x, r.y, r.width, r.height] }, "http://127.0.0.1:8790");
    window.parent.postMessage({ dmjudgeOff: document.body.innerText.includes("디맥냥이를 켜 주세요") }, "http://127.0.0.1:8790");
  };
  const t = setInterval(tell, 500);
  tell();
  dmn.plugin.registerCleanup(() => clearInterval(t));
}

// 키 탭 자동 전환, 검은 배경, 사이드 레인: 패널이 없는 탭에서도 되게 편집 창에서 따로 받음 (창이 숨어 있어도 돌아감)
if (dmn.window && dmn.window.type === "main") {
  let es = null, timer = null, key = null, black = null, side = null, done = false, work = Promise.resolve();
  const setBlack = async (on) => {
    const old = await dmn.plugin.storage.get("bg");
    if (on) {
      const now = (await dmn.settings.get()).backgroundColor;
      if (now === "#000000") return;
      await dmn.plugin.storage.set("bg", now || "transparent"); // 끄면 되돌릴 원래 배경
      await dmn.settings.update({ backgroundColor: "#000000" });
    } else if (old) {
      await dmn.settings.update({ backgroundColor: old });
      await dmn.plugin.storage.remove("bg");
    }
  };
  // 사이드 버튼을 일반 버튼 아래에 같은 폭으로 깔고, 노트는 일반 노트와 같은 높이에서 뒤에 겹쳐 나오게 함
  const LEFT = ["CAPS LOCK", "LEFT SHIFT"], RIGHT = ["RIGHT SHIFT"], UP = 38, TALL = 30;
  const PROPS = ["dx", "dy", "width", "height", "noteOffsetY", "noteOffsetX", "noteWidth", "zIndex"];
  const setSide = async (on) => {
    const saved = await dmn.plugin.storage.get("side");
    if (on === !!saved) return; // 이미 바꿨으면 그 뒤에 손으로 옮긴 것은 그대로 둠
    const keys = await dmn.keys.get(), pos = structuredClone(await dmn.keys.getPositions()), keep = {};
    for (const mode of ["4key", "5key", "6key", "8key"]) {
      const slots = keys[mode] || [], P = pos[mode] || [];
      if (!on) {
        slots.forEach((k, i) => {
          const o = saved[mode] && saved[mode][k];
          if (o && P[i]) for (const n of PROPS) if (o[n] === undefined || o[n] === null) delete P[i][n]; else P[i][n] = o[n];
        });
        continue;
      }
      const all = slots.map((k, i) => ({ k, p: P[i], i })).filter((x) => x.p);
      const l = all.find((x) => LEFT.includes(x.k)), r = all.find((x) => RIGHT.includes(x.k));
      const rest = all.filter((x) => x !== l && x !== r);
      if (!l || !r || rest.length < 4) continue;
      const row = Math.min(...rest.map((x) => x.p.dy));
      const lanes = rest.filter((x) => x.p.dy === row).sort((a, b) => a.p.dx - b.p.dx), half = lanes.length / 2;
      if (lanes.length < 4 || half % 1) continue;
      keep[mode] = {};
      for (const x of all) keep[mode][x.k] = Object.fromEntries(PROPS.map((n) => [n, x.p[n] ?? null]));
      const back = Math.min(...all.map((x) => x.p.zIndex ?? x.i)) - 1;
      const bottom = Math.max(...rest.map((x) => x.p.dy + x.p.height));
      for (const x of rest) x.p.dy -= UP;
      const from = row - UP + (lanes[0].p.noteOffsetY || 0);
      for (const [x, g] of [[l, lanes.slice(0, half)], [r, lanes.slice(half)]]) {
        const a = g[0].p.dx, b = g[half - 1].p.dx + g[half - 1].p.width;
        Object.assign(x.p, { dx: a, width: b - a, dy: bottom - TALL, height: TALL, zIndex: back });
        delete x.p.noteWidth;
        delete x.p.noteOffsetX;
        if (x.p.noteAutoYCorrection === false) x.p.noteOffsetY = from - x.p.dy;
      }
    }
    if (on) {
      if (!Object.keys(keep).length) return;
      await dmn.plugin.storage.set("side", keep); // 끄면 되돌릴 원래 배치
      try {
        await dmn.keys.updatePositions(pos);
      } catch (e) {
        await dmn.plugin.storage.remove("side");
        throw e;
      }
    } else {
      await dmn.keys.updatePositions(pos);
      await dmn.plugin.storage.remove("side");
    }
  };
  const run = (f) => (work = work.then(f).catch((e) => console.error("[dmjudge]", e)));
  const start = () => {
    if (done) return;
    es = new EventSource("http://127.0.0.1:8790/live");
    es.onmessage = (e) => {
      const d = JSON.parse(e.data);
      if (d.key && d.key !== key) { // 바뀔 때만 옮겨서, 손으로 고른 탭은 그대로 둠
        key = d.key;
        run(() => dmn.keys.setMode(d.key));
      }
      if (typeof d.black === "boolean" && d.black !== black) {
        black = d.black;
        run(() => setBlack(d.black));
      }
      if (typeof d.side === "boolean" && d.side !== side) {
        side = d.side;
        run(() => setSide(d.side));
      }
    };
    es.onerror = () => {
      es.close();
      clearTimeout(timer);
      timer = setTimeout(start, 3000);
    };
  };
  start();
  dmn.plugin.registerCleanup(() => {
    done = true;
    clearTimeout(timer);
    if (es) es.close();
  });
}
