// Uptime monitors (7.9.41): the list with heartbeat bars, one monitor's details and response-time chart, and the form.
const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
let D = null, M = null, sel = location.hash.slice(1) || null, isAdmin = false, editing = null, timer = null;

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  if (!r.ok) {
    let m = "Request failed (" + r.status + ")";
    try { const j = await r.json(); if (typeof j.detail === "string") m = j.detail; else if (Array.isArray(j.detail) && j.detail[0]) m = j.detail[0].msg; } catch (e) {}
    throw new Error(m);
  }
  return r.json();
}
const send = (method, path, body) => api(path, { method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
function say(ok, text) { $("err").textContent = ok ? "" : text; $("msg").textContent = ok ? text : ""; }
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

const WORDS = { up: "Up", down: "Down", pending: "Failing", paused: "Paused", waiting: "Not checked yet", maintenance: "Maintenance" };
const KIND = { http: "Website", tcp: "TCP port", ping: "Ping", container: "Container", service: "Service" };
const pct = (v) => v == null ? "–" : (v >= 99.995 ? "100" : v.toFixed(2)) + " %";
const msTxt = (v) => v == null ? "–" : (v >= 1000 ? (v / 1000).toFixed(2) + " s" : Math.round(v) + " ms");
function ago(t) {
  if (!t) return "";
  const s = Math.max(0, Date.now() / 1000 - t);
  return s < 90 ? Math.round(s) + " s ago" : s < 5400 ? Math.round(s / 60) + " min ago" : s < 129600 ? Math.round(s / 3600) + " h ago" : Math.round(s / 86400) + " days ago";
}
const when = (t) => new Date(t * 1000).toLocaleString([], { dateStyle: "short", timeStyle: "medium" });

function badge(st) { const b = el("span", "badge b-" + st, WORDS[st] || st); return b; }
function beatsBar(bs) {
  const bar = el("div", "beats");
  const pad = 60 - Math.min(60, bs.length);           // a short history starts on the right, as in Uptime Kuma
  for (let i = 0; i < pad; i++) bar.appendChild(el("i"));
  for (const b of bs.slice(-60)) {
    const i = el("i", b.ok ? "ok" : "no");
    i.title = when(b.t) + " · " + (b.ok ? (b.ms != null ? msTxt(b.ms) : "up") : "down") + (b.msg ? " · " + b.msg : "");
    bar.appendChild(i);
  }
  return bar;
}

function renderList() {
  const s = $("sum"); s.textContent = "";
  for (const [k, w] of [["up", "Up"], ["down", "Down"], ["pending", "Failing"], ["paused", "Paused"], ["maintenance", "Maintenance"]]) {
    if (k === "maintenance" && !D.count[k]) continue;
    const d = el("div", k); d.appendChild(el("b", "", String(D.count[k] || 0))); d.appendChild(document.createTextNode(w)); s.appendChild(d);
  }
  const box = $("list"); box.textContent = "";
  if (!D.monitors.length) {
    box.appendChild(el("p", "muted", isAdmin ? "No monitors yet. Add one: a website, a port, a host to ping, a container or a service." : "No monitors yet. An administrator can add them."));
  }
  for (const m of D.monitors) {
    const c = el("div", "mon" + (m.id === sel ? " on" : ""));
    c.tabIndex = 0; c.setAttribute("role", "button");
    const t = el("div", "top1"); t.appendChild(el("span", "nm", m.name));
    t.appendChild(el("span", "badge b-" + (m.up24 == null ? "waiting" : m.up24 >= 99 ? "up" : m.up24 >= 95 ? "pending" : "down"), pct(m.up24)));
    t.appendChild(badge(m.status)); c.appendChild(t);
    c.appendChild(el("div", "sub", KIND[m.kind] + " · " + m.target + (m.ms != null && m.status === "up" ? " · " + msTxt(m.ms) : "")));
    c.appendChild(beatsBar(m.beats));
    const open = () => { sel = m.id; history.replaceState(null, "", "#" + m.id); closeForm(); renderList(); renderDetail(); };
    c.addEventListener("click", open);
    c.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
    box.appendChild(c);
  }
}

function renderDetail() {
  const m = D.monitors.find((x) => x.id === sel);
  $("detail").hidden = !m;
  if (!m) return;
  $("dname").textContent = m.name;
  const b = $("dbadge"); b.className = "badge b-" + m.status; b.textContent = WORDS[m.status] || m.status;
  $("dtarget").textContent = KIND[m.kind] + " · " + m.target + " · every " + m.interval + " s";
  const dm = $("dmsg");
  dm.textContent = m.status === "paused" ? "Paused: not checked until it is resumed." :
    m.status === "maintenance" ? `In maintenance (${m.maintenance.title}) until ${short(m.maintenance.until)}: not checked, and no alert.` :
    m.last ? (m.msg || "") + " · checked " + ago(m.last) + (m.since ? " · " + (m.status === "up" ? "up" : "failing") + " since " + when(m.since) : "") : "Not checked yet.";
  dm.className = m.status === "down" ? "bad" : m.status === "pending" ? "warn" : "";
  const st = $("dstats"); st.textContent = "";
  const stats = [["Response", m.status === "up" ? msTxt(m.ms) : "–"], ["Average (24 h)", msTxt(m.avg24)], ["Uptime 24 h", pct(m.up24)], ["Uptime 7 days", pct(m.up7d)], ["Uptime 30 days", pct(m.up30d)]];
  if (m.kind === "http" && m.target.startsWith("https:") && !m.ignore_tls) stats.push(["Certificate", m.cert_left == null ? "–" : m.cert_left < 0 ? "expired" : m.cert_left + " days left"]);
  for (const [k, v] of stats) { const d = el("div"); d.appendChild(el("b", "", v)); d.appendChild(el("span", "", k)); st.appendChild(d); }
  $("dbtns").hidden = !isAdmin;
  $("dpause").textContent = m.paused ? "Resume" : "Pause";
  const hasMs = ["http", "tcp", "ping"].includes(m.kind);
  $("chart").style.display = hasMs ? "" : "none";
  $("rng").parentElement.firstChild.textContent = hasMs ? "Response time" : "History";
  loadChart(m);
}

async function loadChart(m) {
  let h;
  try { h = await api(`/api/uptime/${m.id}/history?rng=${$("rng").value}`); } catch (e) { $("cnote").textContent = e.message; return; }
  draw(h, ["http", "tcp", "ping"].includes(m.kind));
}

function draw(h, hasMs) {
  const svg = $("chart"); svg.textContent = "";
  const p = h.points;
  const W = svg.clientWidth || 600, H = 200, L = 48, R = 8, T = 8, B = 22;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const mk = (tag, a) => { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); return e; };
  const down = p.filter((x) => x.ok < 1).length, total = p.reduce((a, x) => a + x.n, 0);
  $("cnote").textContent = !p.length ? "No heartbeats in this range yet." :
    `${total} check${total === 1 ? "" : "s"}` + (down ? `; red marks a stretch with a failed check (${down} of ${p.length}).` : ", all up.");
  if ((h.maintenance || []).length) $("cnote").textContent += " Blue: maintenance, not checked.";
  if (!p.length || !hasMs) { if (!hasMs) $("cnote").textContent = p.length ? $("cnote").textContent : "No heartbeats in this range yet."; return; }
  const now = Date.now() / 1000, span = { "1h": 3600, "24h": 86400, "7d": 604800, "30d": 2592000 }[$("rng").value];
  const t0 = now - span, xs = (t) => L + (W - L - R) * (t - t0) / span;
  for (const [a, b] of h.maintenance || []) {          // maintenance windows: not checked then (7.9.49)
    const r = mk("rect", { class: "mt", x: xs(Math.max(a, t0)), y: T, width: Math.max(2, xs(Math.min(b, now)) - xs(Math.max(a, t0))), height: H - T - B });
    const ti = document.createElementNS(NS, "title"); ti.textContent = "Maintenance: " + when(a) + " to " + when(b); r.appendChild(ti); svg.appendChild(r);
  }
  const vals = p.map((x) => x.ms).filter((v) => v != null);
  const top = (() => { const v = Math.max(10, ...vals) * 1.15, q = Math.pow(10, Math.floor(Math.log10(v))), r = v / q; return (r <= 2 ? 2 : r <= 5 ? 5 : 10) * q; })();
  const ys = (v) => T + (H - T - B) * (1 - v / top);
  for (const f of [0, 0.5, 1]) {
    svg.appendChild(mk("line", { class: "ax", x1: L, x2: W - R, y1: ys(top * f), y2: ys(top * f) }));
    const tx = mk("text", { x: L - 6, y: ys(top * f) + 4, "text-anchor": "end" }); tx.textContent = msTxt(top * f); svg.appendChild(tx);
  }
  for (const f of [0, 0.5, 1]) {
    const t = t0 + span * f, tx = mk("text", { x: xs(t), y: H - 6, "text-anchor": f === 0 ? "start" : f === 1 ? "end" : "middle" });
    const d = new Date(t * 1000);
    tx.textContent = span > 86400 ? d.toLocaleDateString([], { month: "short", day: "numeric" }) : d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
    svg.appendChild(tx);
  }
  for (const x of p) if (x.ok < 1) svg.appendChild(mk("rect", { class: "dn", x: xs(x.t), y: T, width: Math.max(2, xs(x.t + h.step) - xs(x.t)), height: H - T - B }));
  const segs = []; let cur = [];
  for (const x of p) {                                  // a gap of more than two steps breaks the line: nothing was recorded there
    if (x.ms == null || (cur.length && x.t - cur[cur.length - 1].t > 2 * h.step)) { if (cur.length) segs.push(cur); cur = []; }
    if (x.ms != null) cur.push(x);
  }
  if (cur.length) segs.push(cur);
  for (const s of segs) {
    const pts = s.map((x) => `${xs(x.t + h.step / 2).toFixed(1)},${ys(x.ms).toFixed(1)}`);
    if (s.length === 1) { svg.appendChild(mk("circle", { cx: pts[0].split(",")[0], cy: pts[0].split(",")[1], r: 2.5, fill: "var(--d1)" })); continue; }
    svg.appendChild(mk("path", { class: "ar", d: `M${pts[0].split(",")[0]},${ys(0)}L${pts.join("L")}L${pts[pts.length - 1].split(",")[0]},${ys(0)}Z` }));
    svg.appendChild(mk("path", { class: "ln", d: "M" + pts.join("L") }));
  }
}

// ---- the form -----------------------------------------------------------------------------------
const HINT = {
  http: ["Address", "https://example.com/health", "It is up when the address answers with a status below 400, after redirects."],
  tcp: ["Host and port", "db.example.com:5432", "It is up when something accepts a connection there. An IPv6 address goes in brackets: [2001:db8::1]:22."],
  ping: ["Host", "192.168.1.1", "It is up when the host answers ping. Some hosts and networks do not answer ping at all."],
  container: ["Container name", "jellyfin", "It is up when the container runs and is not unhealthy."],
  service: ["Service", "nginx.service", "It is up when the systemd service is active."],
};
function kindChanged() {
  const k = $("fkind").value, h = HINT[k];
  $("ftl").textContent = h[0]; $("ftarget").placeholder = h[1]; $("fthint").textContent = h[2];
  $("fhttp").hidden = k !== "http";
}
function openForm(m) {
  $("mform").hidden = true;
  editing = m ? m.id : null;
  $("ftitle").textContent = m ? "Edit " + m.name : "Add a monitor";
  $("fkind").value = m ? m.kind : "http"; $("fname").value = m ? m.name : ""; $("ftarget").value = m ? m.target : "";
  $("fkw").value = m ? m.keyword || "" : ""; $("fignore").checked = !!(m && m.ignore_tls); $("fcert").value = m ? (m.cert_days || 0) : 14;
  $("fint").value = m ? m.interval : 60; $("ftimeout").value = m ? m.timeout : 10; $("fretries").value = m ? String(m.retries) : "1";
  kindChanged(); $("detail").hidden = true; $("form").hidden = false;     // the form takes the details' place
  $("form").scrollIntoView({ block: "nearest" }); $("fname").focus({ preventScroll: true });
}
function closeForm() { const was = !$("form").hidden; $("form").hidden = true; editing = null; if (was && D) renderDetail(); }
async function save() {
  const body = { name: $("fname").value.trim(), kind: $("fkind").value, target: $("ftarget").value.trim(), keyword: $("fkw").value.trim(),
    ignore_tls: $("fignore").checked, cert_days: +$("fcert").value || 0, interval: +$("fint").value || 60, timeout: +$("ftimeout").value || 10,
    retries: +$("fretries").value };
  if (body.kind !== "http") { body.keyword = ""; body.ignore_tls = false; }
  $("fsave").disabled = true;
  try {
    const m = editing ? await send("PUT", "/api/uptime/" + editing, body) : await send("POST", "/api/uptime", body);
    say(true, (editing ? "Saved " : "Added ") + m.name + ". It is checked within a few seconds.");
    sel = m.id; history.replaceState(null, "", "#" + m.id); closeForm(); await load();
  } catch (e) { say(false, e.message); } finally { $("fsave").disabled = false; }
}

// ---- maintenance windows (7.9.49) -----------------------------------------------------------------
const DAYW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const short = (t) => new Date(t * 1000).toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
function renderMaint() {
  const box = $("mlist"); box.textContent = "";
  const ws = (M && M.windows) || [];
  $("maint").hidden = !ws.length;
  for (const w of ws) {
    const r = el("div", "mw"), what = el("div", "what");
    what.appendChild(el("b", "", w.title));
    const on = w.all ? "all monitors" : (w.names.length ? w.names.join(", ") : "monitors since removed");
    const t = w.active ? `On now, until ${short(w.until)}` : w.over ? `Was ${short(w.start)} to ${short(w.end)}`
      : w.next ? `Next: ${short(w.next[0])} to ${short(w.next[1])}` : "";
    what.appendChild(el("span", "", [t, w.every, on].filter(Boolean).join(" · ")));
    r.appendChild(badge(w.active ? "maintenance" : w.over ? "paused" : "waiting"));
    r.lastChild.textContent = w.active ? "On" : w.over ? "Over" : "Planned";
    r.appendChild(what);
    if (isAdmin) {
      if (w.active) { const b = el("button", "", "End now"); b.onclick = () => maintAct(() => send("POST", `/api/uptime/maintenance/${w.id}/end`), `${w.title}: ended. Its monitors are checked again now.`); r.appendChild(b); }
      if (w.server) {                                      // the phone's whole-server maintenance (7.9.51): ended or cancelled, not removed
        if (!w.active) {
          const b = el("button", "", "Cancel");
          b.onclick = () => { if (confirm(`Cancel the planned maintenance "${w.title}"?`)) maintAct(() => send("POST", `/api/uptime/maintenance/${w.id}/end`), `${w.title}: cancelled.`); };
          r.appendChild(b);
        }
        box.appendChild(r);
        continue;
      }
      const x = el("button", "danger", "Remove");
      x.onclick = () => { if (confirm(`Remove the maintenance window "${w.title}"?`)) maintAct(() => send("DELETE", `/api/uptime/maintenance/${w.id}`), `Removed ${w.title}.`); };
      r.appendChild(x);
    }
    box.appendChild(r);
  }
}
async function maintAct(fn, done) { try { await fn(); say(true, done); await load(); } catch (e) { say(false, e.message); } }
const localInput = (t) => { const d = new Date(t * 1000); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };
function maintKind() { const k = $("mkind").value; $("mnow").hidden = k !== "now"; $("monce").hidden = k !== "once"; $("mweekly").hidden = k !== "weekly"; }
function openMaint() {
  closeForm();
  $("mtitle").value = ""; $("mkind").value = "now"; maintKind();
  const now = Math.ceil(Date.now() / 1000 / 900) * 900;
  $("mstart").value = localInput(now); $("mend").value = localInput(now + 3600);
  const days = $("mdays"); days.textContent = "";
  DAYW.forEach((d, i) => { const l = el("label"); const c = el("input"); c.type = "checkbox"; c.value = i; c.checked = i === 6; l.append(c, d); days.appendChild(l); });
  $("mtz").textContent = M && M.tz ? ", " + M.tz : "";
  const mons = $("mmons"); mons.textContent = "";
  for (const m of D.monitors) { const l = el("label"); const c = el("input"); c.type = "checkbox"; c.value = m.id; c.checked = m.id === sel; l.append(c, " " + m.name); mons.appendChild(l); }
  $("mall").checked = true; $("mmons").hidden = true;
  $("mform").hidden = false; $("mform").scrollIntoView({ behavior: "smooth", block: "start" }); $("mtitle").focus();
}
async function saveMaint() {
  const k = $("mkind").value, body = { title: $("mtitle").value.trim(), kind: k, monitors: [] };
  if (!$("mall").checked) {
    body.monitors = [...$("mmons").querySelectorAll("input:checked")].map((c) => c.value);
    if (!body.monitors.length) { say(false, "Choose the monitors, or All monitors."); return; }
  }
  if (k === "now") body.minutes = +$("mmins").value;
  if (k === "once") {
    body.start = Math.floor(new Date($("mstart").value).getTime() / 1000); body.end = Math.floor(new Date($("mend").value).getTime() / 1000);
    if (!body.start || !body.end) { say(false, "Give it a start and an end."); return; }
  }
  if (k === "weekly") { body.days = [...$("mdays").querySelectorAll("input:checked")].map((c) => +c.value); body.at = $("mat").value; body.minutes = +$("mwmins").value; }
  $("msave").disabled = true;
  try {
    const w = await send("POST", "/api/uptime/maintenance", body);
    $("mform").hidden = true;
    say(true, `${w.title}: ` + (w.active ? `on now, until ${short(w.until)}.` : w.next ? `planned for ${short(w.next[0])}.` : "saved."));
    await load();
  } catch (e) { say(false, e.message); } finally { $("msave").disabled = false; }
}

async function act(fn, done) {
  const m = D.monitors.find((x) => x.id === sel); if (!m) return;
  try { const r = await fn(m); if (done) say(true, done(m, r)); await load(); } catch (e) { say(false, e.message); }
}

async function load() {
  try { [D, M] = await Promise.all([api("/api/uptime"), api("/api/uptime/maintenance")]); } catch (e) { say(false, e.message); return; }
  if (sel && !D.monitors.some((x) => x.id === sel)) sel = null;
  if (!sel && D.monitors.length) sel = D.monitors[0].id;
  $("addrow").hidden = !isAdmin;
  $("add").disabled = D.monitors.length >= D.max;
  $("madd").disabled = !D.monitors.length || M.windows.length >= M.max;
  renderList(); renderMaint(); renderDetail();
}

async function init() {
  try { const s = await fetch("/api/system"); if (s.ok) { const d = await s.json(); isAdmin = !d.panel_role || d.panel_role === "admin"; } } catch (e) {}
  $("add").onclick = () => openForm(null);
  $("fkind").onchange = kindChanged;
  $("fsave").onclick = save;
  $("fcancel").onclick = closeForm;
  $("madd").onclick = openMaint;
  $("mkind").onchange = maintKind;
  $("mall").onchange = () => { $("mmons").hidden = $("mall").checked; };
  $("msave").onclick = saveMaint;
  $("mcancel").onclick = () => { $("mform").hidden = true; };
  $("rng").onchange = () => { const m = D && D.monitors.find((x) => x.id === sel); if (m) loadChart(m); };
  $("dedit").onclick = () => { const m = D.monitors.find((x) => x.id === sel); if (m) openForm(m); };
  $("dcheck").onclick = () => { $("dcheck").disabled = true; act((m) => send("POST", `/api/uptime/${m.id}/check`), (m, r) => `${m.name}: ${WORDS[r.status] || r.status}. ${r.msg || ""}`).finally(() => { $("dcheck").disabled = false; }); };
  $("dpause").onclick = () => act((m) => send("POST", `/api/uptime/${m.id}/pause`, { paused: !m.paused }), (m) => (m.paused ? "Resumed " : "Paused ") + m.name + ".");
  $("ddel").onclick = () => {
    const m = D.monitors.find((x) => x.id === sel); if (!m) return;
    if (!confirm(`Remove the monitor ${m.name}? Its heartbeats go with it.`)) return;
    act((m) => send("DELETE", `/api/uptime/${m.id}`), (m) => "Removed " + m.name + ".").then(() => { sel = null; history.replaceState(null, "", location.pathname); });
  };
  window.addEventListener("resize", () => { const m = D && D.monitors.find((x) => x.id === sel); if (m) loadChart(m); });
  await load();
  timer = setInterval(() => { if ($("form").hidden && $("mform").hidden) load(); }, 20000);
}
init();
