// Dashboard (7.9.43), in the manner of Grafana: every graph on one time range, a crosshair that reads all of them at
// the same moment, drag to zoom all of them in. From /api/metrics and /api/uptime/series; thresholds from /api/alerts.
// 7.9.53: disk reads and writes, and each container's CPU and memory (/api/metrics/containers).
// 7.9.61: click a container in a legend (or come from its alert, ?focus=NAME) to focus it: its alert limits are drawn,
// and administrators set its own (/api/containers/health/limits).
const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
const SPANS = { "1h": 3600, "6h": 21600, "24h": 86400, "7d": 604800, "30d": 2592000 };
let rng = "24h", zoom = null, M = null, U = null, C = null, TH = {}, hoverT = null, timer = null, busy = false;
try { const r = localStorage.getItem("dash-range"); if (SPANS[r]) rng = r; } catch (e) {}
let focus = null, LIM = null, admin = false;          // 7.9.61
{ const q = new URLSearchParams(location.search); if (SPANS[q.get("rng")]) rng = q.get("rng"); if (/^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}$/.test(q.get("focus") || "")) focus = q.get("focus"); }

async function api(path) {
  const r = await fetch(path);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  if (!r.ok) { let m = "Request failed (" + r.status + ")"; try { const j = await r.json(); if (typeof j.detail === "string") m = j.detail; } catch (e) {} throw new Error(m); }
  return r.json();
}
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
const mk = (tag, a) => { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); return e; };

function bytes(n) {
  if (n == null) return "–";
  const u = ["B/s", "kB/s", "MB/s", "GB/s"]; let i = 0;
  while (n >= 1000 && i < u.length - 1) { n /= 1000; i++; }
  return (n >= 100 || i === 0 ? n.toFixed(0) : n.toFixed(1)) + " " + u[i];
}
const ms = (v) => v == null ? "–" : v >= 1000 ? (v / 1000).toFixed(2) + " s" : (v >= 10 ? Math.round(v) : v.toFixed(1)) + " ms";
const COLORS = ["--d1", "--d2", "--d3", "--d4", "--d5"];
const col = (i) => `var(${COLORS[i % COLORS.length]})`;
// containers: up to 12 lines on one graph, so more colours than the five above
const CCOL = ["#3b82f6", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#06b6d4", "#ec4899", "#84cc16", "#f97316", "#14b8a6", "#a855f7", "#64748b"];
function size(n) {
  if (n == null) return "–";
  const u = ["B", "kB", "MB", "GB", "TB"]; let i = 0;
  while (n >= 1000 && i < u.length - 1) { n /= 1000; i++; }
  return (n >= 100 || i === 0 ? n.toFixed(0) : n.toFixed(1)) + " " + u[i];
}

// The panels: key, title, unit formatter, fixed maximum (or 0: from the data), the series (field, label).
const PANELS = [
  { key: "cpu", title: "CPU", fmt: (v) => v == null ? "–" : v.toFixed(1) + " %", max: 100, series: [["cpu", "CPU"]] },
  { key: "mem", title: "Memory", fmt: (v) => v == null ? "–" : v.toFixed(1) + " %", max: 100, series: [["mem", "Used"]], th: [["mem_warn", "--warn"]] },
  { key: "disk", title: "Disk (/)", fmt: (v) => v == null ? "–" : v.toFixed(1) + " %", max: 100, series: [["disk", "Used"]], th: [["disk_warn", "--warn"], ["disk_crit", "--crit"]] },
  { key: "load", title: "Load (1 minute)", fmt: (v) => v == null ? "–" : v.toFixed(2), max: 0, series: [["load1", "Load"]] },
  { key: "temp", title: "Temperature", fmt: (v) => v == null ? "–" : v.toFixed(1) + " °C", max: 0, series: [["temp", "Hottest sensor"]] },
  { key: "net", title: "Network", fmt: bytes, max: 0, series: [["rx", "Down"], ["tx", "Up"]] },
  { key: "dio", title: "Disk reads and writes", fmt: bytes, max: 0, series: [["dr", "Read"], ["dw", "Written"]] },
  { key: "ccpu", title: "Containers: CPU", fmt: (v) => v == null ? "–" : v.toFixed(1) + " %", max: 0, wide: true, ctr: "cpu", series: [] },
  { key: "cmem", title: "Containers: memory", fmt: size, max: 0, wide: true, ctr: "mem", series: [] },
  { key: "uptime", title: "Response time (Uptime monitors)", fmt: ms, max: 0, wide: true, series: [] },
];

function win() {
  if (zoom) return zoom;
  const now = (M && M.end) || Math.floor(Date.now() / 1000);
  return [now - SPANS[rng], now];
}
function niceMax(v) { if (!(v > 0)) return 1; const p = Math.pow(10, Math.floor(Math.log10(v))), m = v / p; return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * p; }
function tfmt(t, span) {
  const d = new Date(t * 1000);
  const hm = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
  return span > 86400 * 1.5 ? d.toLocaleDateString([], { month: "short", day: "numeric" }) + (span < 86400 * 8 ? " " + hm : "") : hm;
}

// The data of one panel: [{label, color, step, points: [[t, v]]}]
function lines(p) {
  const [t0, t1] = win(), inside = (l) => ({ ...l, points: l.points.filter(([t]) => t + l.step / 2 >= t0 && t + l.step / 2 <= t1) });
  return linesAll(p).map(inside);                   // a bucket that starts before the window is drawn only if its middle is inside
}
function linesAll(p) {
  if (p.ctr) {                                       // one line per container, the busiest first (7.9.53)
    return (C ? C.containers : []).map((c, i) => ({ label: c.name, color: CCOL[i % CCOL.length], step: C.step, points: c[p.ctr],
      dim: focus != null && c.name !== focus }))
      .filter((l) => l.points.length);
  }
  if (p.key === "uptime") {
    return (U ? U.monitors : []).map((m, i) => ({ label: m.name, color: col(i), step: U.step, down: m.points.filter((x) => x.ok < 1).map((x) => x.t),
      points: m.points.filter((x) => x.ms != null).map((x) => [x.t, x.ms]) }));
  }
  return p.series.map(([f, label], i) => ({ label, color: col(p.series.length > 1 ? i : PANELS.indexOf(p)), step: M ? M.step : 60,
    points: (M ? M.points : []).filter((x) => x[f] != null).map((x) => [x.t, x[f]]) }));
}
function stats(pts) {
  if (!pts.length) return null;
  let mn = Infinity, mx = -Infinity, sum = 0;
  for (const [, v] of pts) { mn = Math.min(mn, v); mx = Math.max(mx, v); sum += v; }
  return { min: mn, max: mx, avg: sum / pts.length, last: pts[pts.length - 1][1] };
}
function at(pts, t, step) {                         // the reading at time t, or null if none is near
  let best = null, bd = Infinity;
  for (const p of pts) { const d = Math.abs(p[0] + step / 2 - t); if (d < bd) { bd = d; best = p; } }
  return best && bd <= step * 1.5 ? best[1] : null;
}

function build() {
  const g = $("grid"); g.textContent = "";
  for (const p of PANELS) {
    const box = el("div", "pn" + (p.wide ? " wide" : "")); box.dataset.key = p.key;
    const hd = el("div", "hd"); hd.appendChild(el("b", "", p.title)); hd.appendChild(el("span", "now")); box.appendChild(hd);
    box.appendChild(el("div", "sub"));
    const svg = mk("svg", { role: "img", "aria-label": p.title }); box.appendChild(svg);
    box.appendChild(el("div", "lg"));
    if (p.ctr === "cpu") { const lim = el("div", "lim"); lim.id = "ctrlim"; lim.hidden = true; box.appendChild(lim); box.id = "ccpu"; }
    g.appendChild(box);
    hook(svg);
  }
}

function geom(svg) { const W = svg.clientWidth || 500, H = 170; return { W, H, L: 54, R: 8, T: 8, B: 20 }; }

function draw() {
  const [t0, t1] = win(), span = t1 - t0;
  for (const p of PANELS) {
    const box = document.querySelector(`.pn[data-key="${p.key}"]`), svg = box.querySelector("svg");
    const ls = lines(p);
    const { W, H, L, R, T, B } = geom(svg);
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.textContent = "";
    const all = ls.flatMap((l) => l.points.map((x) => x[1]));
    const ths = (p.th || []).filter(([k]) => typeof TH[k] === "number").map(([k, c]) => [TH[k], c]);   // the alert levels (Alerts page settings)
    const fl = p.ctr ? focusLimit(p) : null;          // 7.9.61: the focused container's alert limit, in this graph's units
    if (fl != null && (!all.length || fl <= Math.max(...all) * 2)) all.push(fl);   // a limit far above the readings is said in words, not drawn
    let lo = 0, yTop;
    if (p.max) yTop = p.max;
    else if (!all.length) yTop = 1;
    else if (p.key === "temp") {                  // from a little under the coolest reading, so a change is visible
      lo = Math.max(0, Math.floor(Math.min(...all) / 10) * 10 - 10);
      const top = Math.max(...all) + (Math.max(...all) - lo) * 0.15;
      yTop = Math.ceil(top / 10) * 10;
    }
    else yTop = niceMax(Math.max(...all) * 1.12);
    const ys = (v) => T + (H - T - B) * (1 - (v - lo) / (yTop - lo));
    const xs = (t) => L + (W - L - R) * (t - t0) / span;
    for (const f of [0, 0.5, 1]) {
      const v = lo + (yTop - lo) * f;
      svg.appendChild(mk("line", { class: "ax", x1: L, x2: W - R, y1: ys(v), y2: ys(v) }));
      const tx = mk("text", { x: L - 6, y: ys(v) + 4, "text-anchor": "end" }); tx.textContent = p.fmt(v); svg.appendChild(tx);
    }
    for (const f of [0, 0.25, 0.5, 0.75, 1]) {
      if (W < 420 && (f === 0.25 || f === 0.75)) continue;
      const tx = mk("text", { x: xs(t0 + span * f), y: H - 5, "text-anchor": f === 0 ? "start" : f === 1 ? "end" : "middle" });
      tx.textContent = tfmt(t0 + span * f, span); svg.appendChild(tx);
    }
    for (const [v, c] of ths) if (v <= yTop) svg.appendChild(mk("line", { class: "th", x1: L, x2: W - R, y1: ys(v), y2: ys(v), stroke: `var(${c})` }));
    if (fl != null && fl <= yTop) {
      const fc = (ls.find((l) => !l.dim) || {}).color || "var(--warn)";
      svg.appendChild(mk("line", { class: "th", x1: L, x2: W - R, y1: ys(fl), y2: ys(fl), stroke: fc }));
      const tx = mk("text", { x: W - R - 4, y: ys(fl) - 4, "text-anchor": "end" }); tx.textContent = "alert over " + p.fmt(fl); svg.appendChild(tx);
    }
    for (const l of ls) {
      for (const d of l.down || []) svg.appendChild(mk("rect", { x: xs(d), y: T, width: Math.max(2, xs(d + l.step) - xs(d)), height: H - T - B, fill: "color-mix(in srgb, var(--crit) 25%, transparent)" }));
    }
    ls.forEach((l, i) => {
      let seg = [];
      const flush = () => {
        if (!seg.length) return;
        const pts = seg.map(([t, v]) => `${xs(t + l.step / 2).toFixed(1)},${ys(v).toFixed(1)}`);
        if (seg.length === 1) svg.appendChild(mk("circle", { cx: pts[0].split(",")[0], cy: pts[0].split(",")[1], r: 2.2, fill: l.color }));
        else {
          if (ls.length === 1) svg.appendChild(mk("path", { d: `M${pts[0].split(",")[0]},${ys(lo)}L${pts.join("L")}L${pts[pts.length - 1].split(",")[0]},${ys(lo)}Z`, fill: l.color, "fill-opacity": 0.12 }));
          svg.appendChild(mk("path", { d: "M" + pts.join("L"), fill: "none", stroke: l.color, "stroke-width": l.dim ? 1.1 : (focus && p.ctr ? 2.2 : 1.6), "stroke-linejoin": "round", "stroke-opacity": l.dim ? 0.25 : 1 }));
        }
        seg = [];
      };
      for (const pt of l.points) { if (seg.length && pt[0] - seg[seg.length - 1][0] > 2 * l.step) flush(); seg.push(pt); }   // a gap: nothing was recorded
      flush();
    });
    if (hoverT != null && hoverT >= t0 && hoverT <= t1) {
      svg.appendChild(mk("line", { class: "xh", x1: xs(hoverT), x2: xs(hoverT), y1: T, y2: H - B }));
      ls.forEach((l) => { const v = at(l.points, hoverT, l.step); if (v != null) svg.appendChild(mk("circle", { cx: xs(hoverT), cy: ys(Math.max(lo, Math.min(yTop, v))), r: 3, fill: l.color })); });
    }
    // the header: now, or at the crosshair; min, average and highest over the window
    const s = ls.length === 1 ? stats(ls[0].points) : null;
    const nowEl = box.querySelector(".now"), sub = box.querySelector(".sub");
    if (hoverT != null && ls.length === 1) { nowEl.textContent = p.fmt(at(ls[0].points, hoverT, ls[0].step)); sub.textContent = "at " + new Date(hoverT * 1000).toLocaleString([], { dateStyle: "short", timeStyle: "short" }); }
    else if (s) {
      const st = ls[0].step;                         // averaged buckets flatten short peaks: say so, and zoom shows them
      const per = st > 60 ? ` · each point averages ${st >= 7200 ? Math.round(st / 3600) + " hours" : st >= 3600 ? "1 hour" : Math.round(st / 60) + " minutes"}` : "";
      nowEl.textContent = p.fmt(s.last); sub.textContent = `lowest ${p.fmt(s.min)} · average ${p.fmt(s.avg)} · highest ${p.fmt(s.max)}${per}`;
    }
    else {
      nowEl.textContent = "";
      sub.textContent = ls.length > 1 || ((p.key === "uptime" || p.ctr) && ls.length) ? (p.ctr ? (p.ctr === "cpu" ? "% of one processor core: a busy container can pass 100 %" : "") + (C && C.containers.length >= 12 ? " · the 12 busiest" : "") : "")
        : p.key === "uptime" ? "No website, port or ping monitors: add them on the Uptime page."
        : p.ctr ? (C && C.engine === false ? "Docker is not installed." : "No container ran in this window, or the readings start with this version.")
        : p.key === "temp" ? "This machine reports no temperature."
        : p.key === "dio" ? "Nothing recorded in this window (disk reads and writes are recorded from version 7.9.53)."
        : "Nothing recorded in this window.";
    }
    const lg = box.querySelector(".lg"); lg.textContent = "";
    if (ls.length > 1 || (p.ctr && ls.length)) for (const l of ls) {
      const sp = el("span"); const i = el("i"); i.style.background = l.color; sp.appendChild(i);
      const v = hoverT != null ? at(l.points, hoverT, l.step) : (l.points.length ? l.points[l.points.length - 1][1] : null);
      sp.appendChild(document.createTextNode(l.label + " " + p.fmt(v))); lg.appendChild(sp);
      if (p.ctr) {                                   // 7.9.61: click a container to focus it (again: all of them)
        sp.classList.add("pick"); sp.tabIndex = 0; sp.setAttribute("role", "button"); if (l.dim) sp.classList.add("dim");
        sp.title = focus === l.label ? "Show all containers alike" : "Focus " + l.label + ": its alert limits";
        const go = () => setFocus(focus === l.label ? null : l.label);
        sp.onclick = go; sp.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } };
      }
    }
    if (p.ctr === "cpu") renderLim();
  }
}

// hover and drag-to-zoom, on any graph, for all of them
let drag = null;
function tAt(svg, clientX) {
  const r = svg.getBoundingClientRect(), { W, L, R } = geom(svg), [t0, t1] = win();
  const x = (clientX - r.left) * (W / r.width);
  return t0 + (t1 - t0) * Math.max(0, Math.min(1, (x - L) / (W - L - R)));
}
function hook(svg) {
  svg.addEventListener("pointermove", (e) => {
    hoverT = tAt(svg, e.clientX);
    draw();
    if (drag && drag.svg === svg) {
      const { W, L, R, T, H, B } = geom(svg), [t0, t1] = win(), xs = (t) => L + (W - L - R) * (t - t0) / (t1 - t0);
      const a = Math.min(drag.t, hoverT), b = Math.max(drag.t, hoverT);
      svg.appendChild(mk("rect", { class: "sel", x: xs(a), y: T, width: Math.max(1, xs(b) - xs(a)), height: H - T - B }));
    }
    tip(e);
  });
  svg.addEventListener("pointerleave", () => { if (!drag) { hoverT = null; draw(); $("tip").hidden = true; } });
  svg.addEventListener("pointerdown", (e) => { if (e.pointerType === "mouse" && e.button !== 0) return; drag = { svg, t: tAt(svg, e.clientX), x: e.clientX }; svg.setPointerCapture(e.pointerId); });
  svg.addEventListener("pointerup", (e) => {
    if (!drag) return;
    const t = tAt(svg, e.clientX), moved = Math.abs(e.clientX - drag.x);
    const a = Math.floor(Math.min(drag.t, t)), b = Math.ceil(Math.max(drag.t, t));
    drag = null;
    if (moved > 8 && b - a >= 600) { zoom = [a, b]; load(); }
    else if (moved > 8) say("Zoom to 10 minutes or more.");
  });
}
function tip(e) {
  const t = $("tip");
  if (hoverT == null) { t.hidden = true; return; }
  t.textContent = new Date(hoverT * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) + (drag ? " · release to zoom" : "");
  t.hidden = false;
  t.style.left = Math.min(window.innerWidth - t.offsetWidth - 8, e.clientX + 14) + "px";
  t.style.top = (e.clientY + 16) + "px";
}
function say(text) { $("err").textContent = text || ""; }

async function load() {
  if (busy) return;
  busy = true;
  const q = zoom ? `start=${zoom[0]}&end=${zoom[1]}` : `rng=${rng}`;
  try {
    const [m, u, c] = await Promise.all([api("/api/metrics?" + q), api("/api/uptime/series?" + q).catch(() => null),
      api("/api/metrics/containers?" + q + (focus ? "&focus=" + encodeURIComponent(focus) : "")).catch(() => null)]);
    M = m; U = u; C = c; say("");
    if (zoom) zoom = [m.start, m.end];
    $("when").textContent = zoom ? `${new Date(zoom[0] * 1000).toLocaleString([], { dateStyle: "short", timeStyle: "short" })} to ${new Date(zoom[1] * 1000).toLocaleString([], { dateStyle: "short", timeStyle: "short" })}`
      : "Updated " + new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch (e) { say(e.message); }
  finally { busy = false; }
  for (const b of document.querySelectorAll("#ranges button")) b.classList.toggle("on", !zoom && b.dataset.r === rng);
  $("zreset").hidden = $("zout").hidden = !zoom;
  draw();
}

function zoomOut() {
  const [a, b] = win(), mid = (a + b) / 2, half = b - a;
  const now = Math.floor(Date.now() / 1000), keep = (M && M.keep) || 2592000;
  let s = Math.floor(mid - half), e = Math.ceil(mid + half);
  if (e > now) { s -= e - now; e = now; }
  if (s < now - keep) s = now - keep;
  zoom = e - s >= SPANS["30d"] ? null : [s, e];
  if (!zoom) rng = "30d";
  load();
}

// ---- 7.9.61: a container's own alert limits ----
async function loadLim() { try { LIM = await api("/api/containers/health/limits"); } catch (e) { LIM = null; } }
function limOf(name) { return LIM ? LIM.containers.find((c) => c.name === name) : null; }
function focusLimit(p) {                            // the focused container's limit in the graph's units, or null
  const c = focus && limOf(focus);
  if (!c || !LIM.enabled || c.off) return null;
  if (p.ctr === "cpu") return c.cpu != null ? c.cpu * (LIM.ncpu || 1) : null;          // % of the server -> % of one processor
  return c.mem != null && c.mem_base ? c.mem / 100 * c.mem_base : null;                // % of its limit or the server's memory -> bytes
}
function setFocus(name) {
  focus = name;
  const u = new URL(location.href);
  if (name) u.searchParams.set("focus", name); else u.searchParams.delete("focus");
  history.replaceState(null, "", u);
  load();
}
function renderLim() {
  const box = $("ctrlim");
  if (!box) return;
  const c = focus && limOf(focus);
  box.hidden = !focus;
  if (!focus) return;
  box.textContent = "";
  const d = LIM ? LIM.defaults : null;
  const head = el("div", "lh");
  head.appendChild(el("b", "", focus));
  const words = !LIM ? "Its alert limits could not be read." : !LIM.enabled ? "Container alerts are off (Alerts page)."
    : !c ? "Not a container the alerts know of now."
    : c.off ? "No CPU or memory alerts for it."
    : `An alert when its CPU stays over ${c.cpu}% of this server for ${d.cpu_minutes} minutes, or its memory over ${c.mem}% of ${c.mem_base ? "its limit or this server's memory" : "this server's memory"} for ${d.mem_minutes} minutes` + (c.own ? " (its own limits)." : " (the defaults).");
  head.appendChild(document.createTextNode(" · " + words));
  const all = el("button", "link", "Show all containers"); all.onclick = () => setFocus(null); head.appendChild(all);
  box.appendChild(head);
  if (!admin || !LIM || !c) return;
  const f = el("div", "lf");
  const num = (id, v, ph) => { const i = el("input"); i.type = "number"; i.min = 10; i.max = 100; i.id = id; i.placeholder = ph; i.value = v ?? ""; i.style.width = "5.5em"; return i; };
  const cpu = num("lcpu", c.own && !c.off && c.own_cpu ? c.cpu : "", String(d.cpu)), mem = num("lmem", c.own && !c.off && c.own_mem ? c.mem : "", String(d.mem));
  const off = el("input"); off.type = "checkbox"; off.id = "loff"; off.checked = !!c.off;
  const lab = (t, i) => { const l = el("label"); l.append(t + " ", i); return l; };
  f.append(lab("CPU over", cpu), document.createTextNode(`% (empty: the default, ${d.cpu}%)`), lab("Memory over", mem), document.createTextNode(`% (empty: ${d.mem}%)`));
  const lo = el("label"); lo.append(off, " No CPU or memory alerts for it"); f.appendChild(lo);
  const save = el("button", "", "Save"), reset = el("button", "", "Use the defaults"), msg = el("span", "muted");
  off.onchange = () => { cpu.disabled = mem.disabled = off.checked; };
  off.onchange();
  const send = async (method, body) => {
    msg.textContent = "";
    const r = await fetch("/api/containers/health/limits/" + encodeURIComponent(focus), { method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
    if (!r.ok) { let m = "Not saved (" + r.status + ")"; try { const j = await r.json(); if (typeof j.detail === "string") m = j.detail; else if (Array.isArray(j.detail)) m = "Limits are from 10 to 100 %."; } catch (e) {} msg.textContent = m; msg.className = "crit"; return; }
    await loadLim(); draw();
    const m2 = $("ctrlim").querySelector(".lf span"); if (m2) { m2.textContent = "Saved."; m2.className = "muted"; }
  };
  save.onclick = () => {
    const v = (i) => i.value.trim() === "" ? null : Number(i.value);
    send("PUT", { cpu: off.checked ? null : v(cpu), mem: off.checked ? null : v(mem), off: off.checked });
  };
  reset.onclick = () => send("DELETE");
  f.append(save, reset, msg);
  box.appendChild(f);
}

async function init() {
  build();
  try { const a = await api("/api/alerts"); TH = (a && a.settings) || {}; } catch (e) {}
  try { const s = await api("/api/system"); admin = !s.panel_role || s.panel_role === "admin"; } catch (e) {}
  await loadLim();
  for (const b of document.querySelectorAll("#ranges button")) b.onclick = () => { rng = b.dataset.r; zoom = null; try { localStorage.setItem("dash-range", rng); } catch (e) {} load(); };
  $("zreset").onclick = () => { zoom = null; load(); };
  $("zout").onclick = zoomOut;
  $("tologs").onclick = () => { const [a, b] = win(); location.href = "/logs.html?" + new URLSearchParams({ start: Math.floor(a), end: Math.ceil(b) }); };
  $("auto").onchange = schedule;
  window.addEventListener("resize", () => draw());
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && zoom) { zoom = null; load(); } });
  await load();
  if (focus && location.hash === "#ccpu") { const b = $("ccpu"); if (b) b.scrollIntoView({ block: "start" }); }
  schedule();
}
function schedule() {
  clearInterval(timer);
  if ($("auto").checked) timer = setInterval(() => { if (!zoom && !drag && document.visibilityState === "visible") load(); }, 60000);
}
init();
