const $ = (id) => document.getElementById(id);
const Q = (o) => new URLSearchParams(o).toString();
const J = { cursor: "", entries: [], paused: false, win: null, vol: null, open: new Map() };   // entries are oldest first; win: [start, end] when zoomed
const PRIO = ["Emergency", "Alert", "Critical", "Error", "Warning", "Notice", "Info", "Debug"];
const MAX_KEEP = 3000, MAX_SHOW = 1500;

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  return r;
}
async function errText(r) {
  try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {}
  return "Request failed (" + r.status + ")";
}
const fmtTime = (ms) => new Date(ms).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: true });
const fmtDay = (ms) => new Date(ms).toLocaleDateString([], { year: "numeric", month: "long", day: "numeric" });
const dayKey = (ms) => { const d = new Date(ms); return d.getFullYear() + "-" + d.getMonth() + "-" + d.getDate(); };

function filters() {
  const f = { priority: $("prio").value, ident: $("ident").value, q: $("q").value.trim() };
  if (J.win) { f.start = J.win[0]; f.end = J.win[1]; } else f.rng = $("rng").value;
  return f;
}
function params(extra) {
  return Q({ lines: $("lines").value, ...filters(), ...(extra || {}) });
}
const fmtWhen = (s) => new Date(s * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });

// Newest first, with consecutive identical lines (same source and text) folded into one row with a count.
function render() {
  const box = $("jbox");
  const frag = document.createDocumentFragment();
  const rows = [];
  for (let i = J.entries.length - 1; i >= 0; i--) {
    const e = J.entries[i], last = rows[rows.length - 1];
    if (last && last.e.u === e.u && last.e.m === e.m && last.e.b === e.b) { last.n++; continue; }
    rows.push({ e, n: 1 });
  }
  let day = "", shown = 0;
  for (let i = 0; i < rows.length && shown < MAX_SHOW; i++, shown++) {
    const { e, n } = rows[i];
    const dk = dayKey(e.t);
    if (dk !== day) {
      day = dk;
      const h = document.createElement("div"); h.className = "jday"; h.textContent = fmtDay(e.t); frag.appendChild(h);
    }
    const d = document.createElement("div"); d.className = "jr p" + e.p; d.title = PRIO[e.p];
    const ic = document.createElement("span"); ic.className = "ic"; ic.textContent = e.p <= 4 ? "⚠" : "";
    const t = document.createElement("span"); t.className = "t"; t.textContent = fmtTime(e.t);
    const m = document.createElement("span"); m.className = "m"; m.textContent = e.m;
    const u = document.createElement("span"); u.className = "u"; u.textContent = e.u;
    if (e.u) { u.title = "Show only " + e.u; u.onclick = () => onlySource(e.u); }
    if (n > 1) { const c = document.createElement("span"); c.className = "n"; c.textContent = String(n); c.title = n + " identical entries"; u.appendChild(c); }
    if (e.c) { m.title = "Details"; m.onclick = () => toggle(e); }
    d.append(ic, t, m, u);
    frag.appendChild(d);
    if (e.c && J.open.has(e.c)) frag.appendChild(details(e, J.open.get(e.c)));
    const next = rows[i + 1];
    if (next && next.e.b && e.b && next.e.b !== e.b) {
      const b = document.createElement("div"); b.className = "jboot"; b.textContent = "Reboot"; frag.appendChild(b);
    }
  }
  box.replaceChildren(frag);
  $("jstatus").textContent = J.entries.length
    ? J.entries.length + " entries" + (rows.length < J.entries.length ? ", " + rows.length + " after folding repeats" : "") + (J.paused ? " · paused" : "")
      + (J.vol && J.vol.total > J.entries.length ? ` · the newest ${J.entries.length} of ${J.vol.total.toLocaleString()}${J.vol.partial ? "+" : ""}; zoom in on the chart to see older ones` : "")
    : "No entries match these filters.";
}

// An opened entry: its fields, and two ways to go on from it.
function details(e, d) {
  const box = document.createElement("div"); box.className = "jx";
  if (d === "loading") { box.textContent = "Loading…"; return box; }
  if (typeof d === "string") { box.textContent = d; return box; }
  const tb = document.createElement("table");
  const row = (k, v) => { const tr = tb.insertRow(); tr.insertCell().textContent = k; tr.insertCell().textContent = v; };
  row("Time", new Date(d.t).toLocaleString([], { dateStyle: "medium", timeStyle: "medium" }));
  row("Priority", PRIO[d.p] + " (" + d.p + ")");
  for (const [k, v] of Object.entries(d.fields)) if (k !== "PRIORITY") row(k, v);
  const acts = document.createElement("div"); acts.className = "acts";
  const b1 = document.createElement("button"); b1.textContent = "Show everything around this time";
  b1.title = "Five minutes either side, from every source, at every priority";
  b1.onclick = () => around(d.t);
  acts.append(b1);
  if (e.u) { const b2 = document.createElement("button"); b2.textContent = "Show only " + e.u; b2.onclick = () => onlySource(e.u); acts.append(b2); }
  const b3 = document.createElement("button"); b3.textContent = "Close"; b3.onclick = () => toggle(e); acts.append(b3);
  box.append(tb, acts);
  return box;
}
async function toggle(e) {
  if (J.open.has(e.c)) { J.open.delete(e.c); render(); return; }
  J.open.set(e.c, "loading"); render();
  let d;
  try {
    const r = await api("/api/journal/entry?" + Q({ cursor: e.c }));
    d = r.ok ? await r.json() : await errText(r);
  } catch (x) { d = "Could not load the details."; }
  if (J.open.has(e.c)) { J.open.set(e.c, d); render(); }
}
function onlySource(name) {
  const sel = $("ident");
  if (![...sel.options].some((o) => o.value === name)) { const o = document.createElement("option"); o.value = name; o.textContent = name; sel.appendChild(o); }
  sel.value = name;
  loadAll();
}
function around(ms) {
  const t = Math.floor(ms / 1000);
  $("ident").value = ""; $("q").value = ""; $("prio").value = "7";
  setWin([t - 300, t + 300]);
}

async function load() {
  $("jstatus").textContent = "Loading…";
  J.open.clear();
  let r;
  try { r = await api("/api/journal?" + params()); } catch (e) { return; }
  if (!r.ok) { $("jstatus").textContent = await errText(r); return; }
  const d = await r.json();
  J.entries = d.entries; J.cursor = d.cursor || "";
  render();
}

async function poll() {
  if (J.paused || J.win || document.hidden) return;
  if (!J.cursor) { load(); return; }
  let r;
  try { r = await api("/api/journal?" + params({ after: J.cursor, lines: "500" })); } catch (e) { return; }
  if (!r.ok) return;
  const d = await r.json();
  if (!d.entries.length) return;
  J.entries.push(...d.entries);
  if (J.entries.length > MAX_KEEP) J.entries.splice(0, J.entries.length - MAX_KEEP);
  J.cursor = d.cursor || J.cursor;
  render();
}

$("pause").onclick = () => {
  J.paused = !J.paused;
  $("pause").textContent = J.paused ? "Resume" : "Pause";
  if (!J.paused) poll(); else render();
};
$("rng").onchange = () => setWin(null);
for (const id of ["prio", "ident"]) $(id).onchange = loadAll;
$("lines").onchange = load;
let qTimer;
$("q").addEventListener("input", () => { clearTimeout(qTimer); qTimer = setTimeout(loadAll, 350); });
$("q").addEventListener("keydown", (e) => { if (e.key === "Enter") { clearTimeout(qTimer); loadAll(); } });

// ---- the chart of entries over time ----
let volSeq = 0, drag = null, hoverI = -1;
async function loadVol() {
  const seq = ++volSeq;
  $("vsum").textContent = "Counting…";
  let r;
  try { r = await api("/api/journal/volume?" + Q(filters())); } catch (e) { return; }
  if (seq !== volSeq) return;
  if (!r.ok) { J.vol = null; $("vsum").textContent = await errText(r); drawVol(); return; }
  J.vol = await r.json();
  const v = J.vol, per = v.step >= 86400 ? (v.step / 86400) + " day" : v.step >= 3600 ? (v.step / 3600) + " hour" : v.step >= 60 ? (v.step / 60) + " minute" : v.step + " second";
  const errs = v.buckets.reduce((a, b) => a + b.err, 0), warns = v.buckets.reduce((a, b) => a + b.warn, 0);
  $("vsum").textContent = `${v.total.toLocaleString()}${v.partial ? "+" : ""} entries · ${errs.toLocaleString()} errors · ${warns.toLocaleString()} warnings · each bar is ${per}${per.startsWith("1 ") ? "" : "s"}`
    + (v.partial ? " · counting stopped early, zoom in for an exact count" : "");
  drawVol(); render();
}
function css(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888"; }
function geom() {
  const c = $("volc"), w = c.clientWidth, h = c.clientHeight;
  return { c, w, h, L: 40, R: 6, T: 6, B: 18 };
}
function xOf(g, t) { const v = J.vol; return g.L + (t - v.start) / Math.max(1, v.end - v.start) * (g.w - g.L - g.R); }
function tOf(g, x) { const v = J.vol; return v.start + (x - g.L) / Math.max(1, g.w - g.L - g.R) * (v.end - v.start); }
function drawVol() {
  const g = geom(), c = g.c, dpr = window.devicePixelRatio || 1;
  c.width = Math.round(g.w * dpr); c.height = Math.round(g.h * dpr);
  const x = c.getContext("2d"); x.setTransform(dpr, 0, 0, dpr, 0, 0); x.clearRect(0, 0, g.w, g.h);
  const v = J.vol; if (!v) return;
  const max = Math.max(1, ...v.buckets.map((b) => b.err + b.warn + b.other));
  const nice = (m) => { const p = Math.pow(10, Math.floor(Math.log10(m))); for (const k of [1, 2, 5, 10]) if (k * p >= m) return k * p; return 10 * p; };
  const top = nice(max), ph = g.h - g.T - g.B, yOf = (n) => g.T + ph - n / top * ph;
  x.font = "11px system-ui, sans-serif"; x.fillStyle = css("--muted"); x.strokeStyle = css("--line"); x.lineWidth = 1;
  x.textAlign = "right"; x.textBaseline = "middle";
  for (const n of [0, top / 2, top]) {
    const y = Math.round(yOf(n)) + 0.5;
    x.beginPath(); x.moveTo(g.L, y); x.lineTo(g.w - g.R, y); x.stroke();
    x.fillText(n >= 1000 ? (n / 1000) + "k" : String(n), g.L - 4, y);
  }
  const span = v.end - v.start, bw = Math.max(1, (g.w - g.L - g.R) * v.step / Math.max(1, span) - 1);
  const col = { err: css("--crit"), warn: css("--warn"), other: css("--accent") };
  v.buckets.forEach((b, i) => {
    const x0 = Math.max(g.L, xOf(g, b.t)), x1 = Math.min(g.w - g.R, xOf(g, b.t) + bw);
    if (x1 <= x0) return;
    let base = 0;
    x.globalAlpha = hoverI === -1 || hoverI === i ? 1 : 0.55;
    for (const k of ["err", "warn", "other"]) {
      if (!b[k]) continue;
      const y0 = yOf(base), y1 = yOf(base + b[k]);
      x.fillStyle = col[k]; x.fillRect(x0, y1, x1 - x0, Math.max(1, y0 - y1));
      base += b[k];
    }
  });
  x.globalAlpha = 1;
  // time labels
  x.fillStyle = css("--muted"); x.textAlign = "center"; x.textBaseline = "alphabetic";
  // labels at round times: whole days over long ranges, else round hours or minutes, never closer than 75 px
  const STEPS = [60, 300, 600, 1800, 3600, 7200, 10800, 21600, 43200, 86400, 172800, 259200, 604800];
  const each = STEPS.find((s) => (g.w - g.L - g.R) * s / Math.max(1, span) >= 75) || 604800;
  const off = new Date().getTimezoneOffset() * 60;
  for (let t = Math.ceil((v.start - off) / each) * each + off; t <= v.end; t += each) {
    const d = new Date(t * 1000), px = xOf(g, t);
    const s = each >= 86400 ? d.toLocaleDateString([], { month: "short", day: "numeric" })
      : (t - off) % 86400 === 0 ? d.toLocaleDateString([], { month: "short", day: "numeric" }) : d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    x.textAlign = px < g.L + 30 ? "left" : px > g.w - 30 ? "right" : "center";
    x.fillText(s, px, g.h - 4);
  }
  if (drag && Math.abs(drag.x1 - drag.x0) > 3) {
    x.fillStyle = css("--accent"); x.globalAlpha = 0.18;
    x.fillRect(Math.min(drag.x0, drag.x1), g.T, Math.abs(drag.x1 - drag.x0), ph); x.globalAlpha = 1;
  }
}
function barAt(g, px) {
  const v = J.vol; if (!v) return -1;
  const t = tOf(g, px), i = Math.floor((t - v.buckets[0].t) / v.step);
  return i >= 0 && i < v.buckets.length ? i : -1;
}
function tipAt(ev, i) {
  const tip = $("vtip"), v = J.vol;
  if (i < 0 || !v) { tip.hidden = true; return; }
  const b = v.buckets[i];
  tip.textContent = `${fmtWhen(b.t)} to ${new Date((b.t + v.step) * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} · `
    + `${(b.err + b.warn + b.other).toLocaleString()} entries (${b.err} errors, ${b.warn} warnings)` + (drag ? " · release to zoom" : " · click to zoom");
  tip.hidden = false;
  tip.style.left = Math.min(window.innerWidth - tip.offsetWidth - 8, ev.clientX + 14) + "px";
  tip.style.top = (ev.clientY + 16) + "px";
}
const volc = $("volc");
volc.addEventListener("pointerdown", (ev) => {
  if (!J.vol) return;
  const r = volc.getBoundingClientRect();
  drag = { x0: ev.clientX - r.left, x1: ev.clientX - r.left }; volc.setPointerCapture(ev.pointerId);
});
volc.addEventListener("pointermove", (ev) => {
  const g = geom(), r = volc.getBoundingClientRect(), px = ev.clientX - r.left;
  if (drag) drag.x1 = px;
  const i = barAt(g, px);
  if (i !== hoverI || drag) { hoverI = i; drawVol(); }
  tipAt(ev, i);
});
volc.addEventListener("pointerleave", () => { if (!drag) { hoverI = -1; $("vtip").hidden = true; drawVol(); } });
volc.addEventListener("pointerup", (ev) => {
  if (!drag || !J.vol) { drag = null; return; }
  const g = geom(), d = drag; drag = null; $("vtip").hidden = true;
  if (Math.abs(d.x1 - d.x0) > 8) {
    let a = Math.floor(tOf(g, Math.min(d.x0, d.x1))), b = Math.ceil(tOf(g, Math.max(d.x0, d.x1)));
    if (b - a < 60) { const m = (a + b) / 2; a = Math.floor(m - 30); b = a + 60; }
    setWin([a, b]);
  } else {
    const i = barAt(g, d.x0);
    if (i < 0) { drawVol(); return; }
    const b = J.vol.buckets[i];
    if (J.vol.step >= 60) setWin([b.t, b.t + J.vol.step]); else setWin([b.t - 30 + J.vol.step / 2 | 0, (b.t + 30 + J.vol.step / 2) | 0]);
  }
});
window.addEventListener("resize", drawVol);

// ---- zooming: a window of time instead of the range ----
function setWin(w) {
  J.win = w;
  $("zoomed").hidden = !w;
  if (w) $("zwhen").textContent = fmtWhen(w[0]) + " to " + fmtWhen(w[1]);
  try {
    const u = new URL(location.href);
    if (w) { u.searchParams.set("start", w[0]); u.searchParams.set("end", w[1]); } else { u.searchParams.delete("start"); u.searchParams.delete("end"); }
    history.replaceState(null, "", u);
  } catch (e) {}
  loadAll();
}
$("zback").onclick = () => setWin(null);
$("zout").onclick = () => {
  const [a, b] = J.win, half = b - a, now = Math.floor(Date.now() / 1000);
  let s = a - Math.ceil(half / 2), e = b + Math.ceil(half / 2);
  if (e > now) { s -= e - now; e = now; }
  setWin([s, e]);
};
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && J.win && document.activeElement === document.body) setWin(null); });
function loadAll() { load(); loadVol(); }
setInterval(() => { if (!J.win && !J.paused && !document.hidden) loadVol(); }, 60000);
$("dl").onclick = () => {
  const text = J.entries.map((e) => `${new Date(e.t).toISOString()} ${PRIO[e.p]} ${e.u}: ${e.m}`).join("\n") + "\n";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  a.download = "journal.txt";
  document.body.appendChild(a); a.click(); a.remove();
};
setInterval(poll, 2000);

(async () => {
  try {
    const r = await fetch("/api/journal/identifiers");
    if (r.ok) {
      const sel = $("ident");
      for (const n of await r.json()) { const o = document.createElement("option"); o.value = n; o.textContent = n; sel.appendChild(o); }
    }
  } catch (e) {}
  const u = new URLSearchParams(location.search), s = parseInt(u.get("start"), 10), e = parseInt(u.get("end"), 10);
  if (s > 0 && e - s >= 60) setWin([s, e]); else loadAll();
})();
