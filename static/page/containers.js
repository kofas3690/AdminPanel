/* Containers (6.69.0): a dashboard, the list with live CPU and memory, and one container's details. Text only: every
   value from Docker is put on the page with textContent, never as HTML. */
const $ = (id) => document.getElementById(id);
let data = null, stats = {}, openId = null, statsTimer = null, isAdmin = false;

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  return r;
}
async function errText(r) {
  try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {}
  return "Request failed (" + r.status + ")";
}
function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined && text !== null) e.textContent = text; if (cls) e.className = cls; return e; }
function bytes(n) {
  if (typeof n !== "number" || !n) return "";
  const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return (n >= 10 || i === 0 ? n.toFixed(0) : n.toFixed(1)) + " " + u[i];
}
function when(iso) {
  if (!iso || iso.startsWith("0001-")) return "";
  const t = Date.parse(iso); if (isNaN(t)) return iso;
  const s = Math.max(0, Math.round((Date.now() - t) / 1000));
  const ago = s < 120 ? s + " s" : s < 7200 ? Math.round(s / 60) + " min" : s < 172800 ? Math.round(s / 3600) + " h" : Math.round(s / 86400) + " days";
  return new Date(t).toLocaleString() + " (" + ago + " ago)";
}

/* ---- the dashboard */
function card(title, big, lines, link) {
  const c = el("div", undefined, "card");
  c.append(el("h3", title), el("div", big, "big"));
  for (const l of lines.filter(Boolean)) c.append(el("div", l, "muted"));
  if (link) { const p = el("div", undefined, "muted"), a = el("a", link[0]); a.href = link[1]; p.append(a); c.append(p); }
  return c;
}
async function loadDash() {
  const r = await api("/api/containers/overview");
  if (!r.ok) return;
  const o = await r.json();
  const d = $("dash");
  if (!o.running) { d.hidden = true; return; }
  const c = o.containers || {};
  const disk = {};
  for (const x of o.disk || []) disk[x.type] = x;
  const dl = (t) => disk[t] ? disk[t].size + (disk[t].reclaimable && !/^0B/.test(disk[t].reclaimable) ? ", " + disk[t].reclaimable + " can be freed" : "") : "";
  d.replaceChildren(
    card("Containers", String(c.total ?? 0), [`${c.running ?? 0} running, ${c.stopped ?? 0} stopped` + (c.paused ? `, ${c.paused} paused` : ""), dl("Containers")]),
    card("Images", String(o.images ?? 0), [dl("Images")], ["Open Images", "/images.html"]),
    card("Volumes", o.volumes === null ? "?" : String(o.volumes), [dl("Local Volumes")], ["Open Volumes", "/volumes.html"]),
    card("Networks", o.networks === null ? "?" : String(o.networks), [], ["Open Docker networks", "/dnetworks.html"]),
    card("Docker", o.version || "", [o.driver ? "Storage: " + o.driver : "", o.root, o.cpus ? `${o.cpus} CPUs, ${bytes(o.memory)} memory` : "", disk["Build Cache"] ? "Build cache: " + dl("Build Cache") : ""]));
  d.hidden = false; $("dashhead").hidden = false;
}

/* ---- the list (6.72.0: cards in the style of Portainer's home page: a count by state on top that also filters,
   sort chips, a search, and one card per container with its live use in tiles) */
const SVG = {
  box: "M21 8.5 12 3 3 8.5v7L12 21l9-5.5v-7ZM12 3v18M3 8.5l9 5.5 9-5.5",
  play: "M7 4.5v15l12-7.5-12-7.5Z",
  stop: "M6.5 6.5h11v11h-11z",
  restart: "M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7",
  more: "M5 12h.01M12 12h.01M19 12h.01",
  trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6",
  clock: "M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z",
  image: "M4 5h16v14H4zM4 15l5-5 4 4 3-3 4 4",
  plug: "M9 3v5M15 3v5M7 8h10v4a5 5 0 0 1-10 0V8ZM12 17v4",
  layers: "M12 3 3 8l9 5 9-5-9-5ZM3 13l9 5 9-5",
};
function icon(name) {
  const NS = "http://www.w3.org/2000/svg", s = document.createElementNS(NS, "svg"), p = document.createElementNS(NS, "path");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor");
  s.setAttribute("stroke-width", name === "more" ? "3.2" : "1.8"); s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round");
  s.setAttribute("aria-hidden", "true");
  p.setAttribute("d", SVG[name]); s.append(p); return s;
}
function ib(name, label, fn) { const b = el("button", undefined, "ib"); b.type = "button"; b.title = label; b.setAttribute("aria-label", label); b.append(icon(name)); b.onclick = fn; return b; }

let view = "all", sortBy = "name", sortDesc = false;
const STATES = [["all", "Total"], ["running", "Running", "g"], ["stopped", "Stopped", "r"], ["unhealthy", "Unhealthy", "a"], ["paused", "Paused", "m"]];
function bucket(c) {
  if (c.state === "paused") return "paused";
  if (c.state === "running") return c.health === "unhealthy" ? "unhealthy" : "running";
  return "stopped";
}
function counts(list) {
  const n = { all: list.length, running: 0, stopped: 0, unhealthy: 0, paused: 0 };
  for (const c of list) { const b = bucket(c); n[b]++; if (b === "unhealthy") n.running++; }   // unhealthy ones are running too
  return n;
}
function drawSummary() {
  const s = $("summary"), n = counts(data.containers);
  s.replaceChildren();
  for (const [key, label, dot] of STATES) {
    if ((key === "unhealthy" || key === "paused") && !n[key] && view !== key) continue;
    const b = el("button", undefined, key === "all" ? "total" : "");
    b.type = "button"; b.setAttribute("aria-pressed", String(view === key)); if (view === key) b.classList.add("on");
    const num = el("span", String(n[key]), "n"), lab = el("span", undefined, "l");
    if (dot) { lab.append(el("span", undefined, "dot " + dot)); num.style.color = `var(--${dot === "g" ? "ok" : dot === "r" ? "crit" : dot === "a" ? "warn" : "muted"})`; }
    lab.append(document.createTextNode(label));
    b.append(num, lab);
    b.title = key === "all" ? "Show all" : "Show only " + label.toLowerCase();
    b.onclick = () => { view = view === key ? "all" : key; draw(); };
    s.append(b);
  }
}
const SORTS = [["name", "Name"], ["state", "State"], ["cpu", "CPU"], ["mem", "Memory"], ["created", "Age"]];
function drawSorts() {
  const box = $("sorts"); box.replaceChildren();
  for (const [key, label] of SORTS) {
    const b = el("button", label); b.type = "button"; b.setAttribute("aria-pressed", String(sortBy === key));
    if (sortBy === key) {
      b.classList.add("on");
      b.append(el("span", key === "created" ? (sortDesc ? "Newest" : "Oldest") : key === "cpu" || key === "mem" ? (sortDesc ? "Least" : "Most") : sortDesc ? "Z–A" : "A–Z", "tag"));
    }
    b.onclick = () => { if (sortBy === key) sortDesc = !sortDesc; else { sortBy = key; sortDesc = false; } draw(); };
    box.append(b);
  }
}
function matches(c) {
  const q = $("q").value.trim().toLowerCase();
  if (view === "running" && c.state !== "running") return false;
  if (view !== "all" && view !== "running" && bucket(c) !== view) return false;
  return !q || [c.name, c.image, c.ports, c.state, c.project, c.networks].some((v) => (v || "").toLowerCase().includes(q));
}
function sorted(list) {
  const order = { unhealthy: 0, running: 1, paused: 2, stopped: 3 };
  const key = {
    name: (c) => c.name.toLowerCase(), state: (c) => order[bucket(c)] + c.name.toLowerCase(),
    cpu: (c) => -((stats[c.id] || {}).cpu || 0), mem: (c) => -((stats[c.id] || {}).mem_pct || 0), created: (c) => c.created || "",
  }[sortBy];
  const out = [...list].sort((a, b) => { const x = key(a), y = key(b); return x < y ? -1 : x > y ? 1 : a.name.localeCompare(b.name); });
  return sortDesc ? out.reverse() : out;
}
function tile(k, v, pct, title) {
  const t = el("div", undefined, "tile"); t.append(el("div", k, "k"), el("div", v, "v"));
  if (typeof pct === "number") {
    const b = el("div", undefined, "bar"), i = el("i"); i.style.width = Math.max(2, Math.min(100, pct)) + "%";
    if (pct >= 90) i.className = "full"; else if (pct >= 70) i.className = "hi";
    b.append(i); t.append(b);
  }
  if (title) t.title = title;
  return t;
}
function stateTag(c) {
  const b = bucket(c);
  if (b === "running" && c.health === "starting") return el("span", "Starting", "state amber");
  if (b === "running") return el("span", "Up", "state up");
  if (b === "unhealthy") return el("span", "Unhealthy", "state amber");
  if (b === "paused") return el("span", "Paused", "state grey");
  return el("span", c.state === "created" ? "Created" : c.state === "dead" ? "Dead" : "Stopped", "state down");
}
function containerCard(c) {
  const row = el("div", undefined, "crow" + (openId === c.id ? " sel" : ""));
  const ic = DK.logoBox(c.icon, "box");
  const mid = el("div"), nm = el("div", undefined, "cname");
  const nb = el("button", c.name, "namebtn"); nb.type = "button"; nb.title = "Details, console and log"; nb.onclick = () => openDetail(c.id);
  nm.append(nb, stateTag(c));
  const m1 = el("div", undefined, "meta"), m2 = el("div", undefined, "meta");
  const t1 = el("span"); t1.append(icon("clock"), document.createTextNode(" " + c.status)); t1.firstChild.style.cssText = "width:13px;height:13px;vertical-align:-2px";
  const t2 = el("span"); t2.append(icon("image"), document.createTextNode(" ")); t2.firstChild.style.cssText = "width:13px;height:13px;vertical-align:-2px"; t2.append(el("b", c.image));
  m1.append(t1, t2);
  if (c.ports) m1.append(el("span", c.ports.replace(/0\.0\.0\.0:|\[?::\]?:/g, "").split(", ").filter((v, i, a) => a.indexOf(v) === i).join(", ")));
  if (c.project) { const p = el("span"); p.append(document.createTextNode("Compose: "), el("b", c.project)); m2.append(p); }
  if (c.networks) m2.append(el("span", "Network: " + c.networks));
  if (c.by) m2.append(el("span", "Made in the panel by " + c.by));
  mid.append(nm, m1); if (m2.childNodes.length) mid.append(m2);
  const s = stats[c.id], run = c.state === "running";
  const ports = c.ports ? new Set((c.ports.match(/\d+(?=->)/g) || [])).size : 0;
  const tiles = el("div", undefined, "tiles");
  tiles.append(
    tile("CPU", run && s && s.cpu !== null ? s.cpu.toFixed(1) + "%" : "–", run && s && s.cpu !== null ? s.cpu : undefined),
    tile("Memory", run && s ? (s.mem || "").split(" / ")[0] || "–" : "–", run && s && typeof s.mem_pct === "number" ? s.mem_pct : undefined,
         run && s ? s.mem + (typeof s.mem_pct === "number" ? ` (${s.mem_pct.toFixed(1)}% of its limit)` : "") : ""),
    tile("Processes", run && s && s.pids !== null ? String(s.pids) : "–"),
    tile("Ports", String(ports), undefined, c.ports));
  const acts = el("div", undefined, "acts");
  if (run) acts.append(ib("stop", "Stop " + c.name, (e) => act(c, "stop", e.currentTarget)));
  else acts.append(ib("play", "Start " + c.name, (e) => act(c, "start", e.currentTarget)));
  acts.append(ib("restart", "Restart " + c.name, (e) => act(c, "restart", e.currentTarget)));
  if (isAdmin && !run) acts.append(ib("trash", "Remove " + c.name, (e) => removeOne(c, e.currentTarget)));
  else acts.append(ib("more", "Details of " + c.name, () => openDetail(c.id)));
  row.append(ic, mid, tiles, acts);
  return row;
}
async function act(c, action, btn) {
  if (action !== "start" && !confirm((action === "stop" ? "Stop" : "Restart") + " the container \"" + c.name + "\"?")) return;
  $("err").textContent = "";
  btn.disabled = true; btn.style.opacity = ".4";
  const r = await api("/api/containers/action", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: c.id, action }) });
  if (!r.ok) $("err").textContent = c.name + ": " + await errText(r);
  await load();
  if (openId === c.id) openDetail(c.id);
}
function draw() {
  const d = data, box = $("rows"); box.replaceChildren();
  if (!d.installed) $("banner").textContent = "Docker is not installed on this machine. Install the package docker.io on the Packages page to manage containers here.";
  else if (!d.running) $("banner").textContent = "Docker is installed but its service is not running" + (d.error ? " (" + d.error + ")" : "") + ". Start the docker service on the Services page.";
  else $("banner").textContent = "";
  $("summary").hidden = $("listbox").hidden = !d.running;
  if (!d.running) return;
  drawSummary(); drawSorts();
  $("qclear").hidden = !$("q").value;
  const list = sorted(d.containers.filter(matches));
  $("count").textContent = list.length !== d.containers.length ? `${list.length} of ${d.containers.length}` : "";
  if (!list.length) box.append(el("div", d.containers.length ? "No container matches." : "No containers yet." + (isAdmin ? " Start one with New container." : ""), "empty"));
  for (const c of list) box.append(containerCard(c));
}
async function load() {
  const r = await api("/api/containers");
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  $("err").textContent = "";
  data = await r.json();
  draw();
  if (data.logos_pending && !load.retried) { load.retried = true; setTimeout(load, 4000); }    // 6.76.0: the logos list is on its way
}

/* ---- live use: one sample every 5 seconds while the page is visible and something runs */
async function loadStats() {
  statsTimer = null;
  if (data && data.running && data.containers.some((c) => c.state === "running") && !document.hidden) {
    const r = await api("/api/containers/stats");
    if (r.ok) { stats = (await r.json()).stats || {}; $("statsline").textContent = "CPU and memory: " + new Date().toLocaleTimeString() + ", every 5 seconds while this page is open."; draw(); }
  }
  statsTimer = setTimeout(loadStats, 5000);
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && !statsTimer) loadStats(); });

/* ---- one container */
function kv(rows) {
  const dl = el("dl", undefined, "kv");
  for (const [k, v] of rows) { if (v === "" || v === null || v === undefined) continue; dl.append(el("dt", k)); const dd = el("dd"); if (v instanceof Node) dd.append(v); else dd.textContent = v; dl.append(dd); }
  return dl;
}
function table(head, rows) {
  const w = el("div", undefined, "tbl-wrap"), t = el("table"), th = el("tr"), tb = el("tbody");
  for (const h of head) th.append(el("th", h));
  const thead = el("thead"); thead.append(th); t.append(thead, tb);
  for (const r of rows) { const tr = el("tr"); for (const v of r) tr.append(v instanceof Node ? (() => { const td = el("td"); td.append(v); return td; })() : el("td", v)); tb.append(tr); }
  w.append(t); return w;
}
/* ---- 6.71.0: a console inside the container (administrators) */
let con = null;                 // { ws, term, fit, id }
function closeConsole() {
  if (!con) return;
  try { if (con.ws) con.ws.close(); } catch (e) {}
  try { con.term.dispose(); } catch (e) {}
  con = null;
}
function consoleParts(c) {
  const h = el("h3", "Console"), bar = el("div", undefined, "consolebar"), sel = el("select"), go = el("button", "Open a console"), stop = el("button", "Close the console");
  for (const [v, t] of [["auto", "bash, or sh if it has no bash"], ["sh", "sh"], ["bash", "bash"], ["ash", "ash (Alpine)"]]) sel.append(new Option(t, v));
  stop.disabled = true;
  const box = el("div"); box.id = "consolebox"; box.hidden = true;
  const note = el("p", "A shell inside the container, as docker exec -it would open. It closes after 15 minutes without typing. " +
    "Containers that run privileged or have system folders of this machine mounted have no console here: use the Terminal.", "muted");
  go.onclick = () => {
    closeConsole();
    box.hidden = false; box.replaceChildren();
    const term = new Terminal({ cursorBlink: true, fontSize: 13, scrollback: 3000, theme: { background: "#000000" } });
    const fit = new FitAddon.FitAddon(); term.loadAddon(fit); term.open(box); fit.fit();
    const enc = new TextEncoder();
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${location.host}/api/containers/console?id=${encodeURIComponent(c.id)}&shell=${sel.value}&cols=${term.cols}&rows=${term.rows}`);
    ws.binaryType = "arraybuffer";
    let opened = false;
    con = { ws, term, fit, id: c.id };
    ws.onopen = () => { opened = true; go.disabled = true; stop.disabled = false; term.focus(); };
    ws.onmessage = (e) => { if (e.data instanceof ArrayBuffer) term.write(new Uint8Array(e.data)); };
    ws.onclose = () => {
      go.disabled = false; stop.disabled = true;
      term.write(opened ? "\r\n[console closed]\r\n" : "\r\n[could not open: not signed in as an administrator, or too many consoles open]\r\n");
    };
    term.onData((d) => { if (ws.readyState === WebSocket.OPEN) ws.send(enc.encode(d)); });
    term.onResize(({ cols, rows }) => { if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "resize", cols, rows })); });
  };
  stop.onclick = () => { if (con && con.ws) con.ws.close(); };
  bar.append(el("span", "Shell:", "muted"), sel, go, stop);
  return [h, note, bar, box];
}
window.addEventListener("resize", () => { if (con) try { con.fit.fit(); } catch (e) {} });

async function openDetail(id) {
  closeConsole();                 // the panel below is drawn again, so any open console goes with it
  openId = id;
  if (data && data.running) draw();             // marks its card
  const box = $("detail"); box.hidden = false;
  box.replaceChildren(el("p", "Loading…", "muted"));
  const r = await api("/api/containers/inspect?id=" + encodeURIComponent(id));
  if (openId !== id) return;
  if (!r.ok) { box.replaceChildren(el("p", await errText(r), "crit")); return; }
  const c = await r.json(), s = c.state || {};
  const h = el("h2", c.name), close = el("button", "Close");
  close.onclick = () => { closeConsole(); openId = null; box.hidden = true; if (data && data.running) draw(); };
  h.append(el("span", s.status, "pill " + (s.status === "running" ? "on" : s.status === "exited" || s.status === "dead" ? "bad" : "off")));
  if (s.health) h.append(el("span", "health: " + s.health, "pill " + (s.health === "healthy" ? "on" : s.health === "unhealthy" ? "bad" : "off")));
  h.append(close);
  const parts = [h];
  const exit = s.status !== "running" && s.exit_code !== null ? String(s.exit_code) + (s.exit_code === 0 ? " (ended normally)" : s.oom_killed ? " (killed: out of memory)" : s.exit_code === 137 ? " (killed)" : s.exit_code === 143 ? " (stopped)" : " (an error)") : "";
  parts.push(kv([
    ["Image", c.image], ["Started", s.status === "running" ? when(s.started) : ""], ["Ended", s.status !== "running" ? when(s.finished) : ""],
    ["Exit code", exit], ["Error", s.error], ["Restarts", c.restarts ? String(c.restarts) : ""],
    ["Restart policy", c.restart_policy && c.restart_policy !== "no" ? c.restart_policy + (c.restart_max ? ` (at most ${c.restart_max})` : "") : "never restarted by Docker"],
    ["Compose project", c.compose_project], ["Command", c.command && c.command.length ? (() => { const x = el("code", c.command.join(" "), "c"); return x; })() : ""],
    ["Runs as", c.user || "root (the image's default)"], ["Folder", c.workdir], ["Host name", c.hostname], ["Network mode", c.network_mode],
    ["Limits", [c.cpus ? c.cpus + " CPUs" : "", c.memory_limit ? bytes(c.memory_limit) + " memory" : ""].filter(Boolean).join(", ") || "none"],
    ["Disk", c.size_rw !== null ? bytes(c.size_rw || 0) + " written by the container" + (c.size_root ? ", " + bytes(c.size_root) + " with its image" : "") : ""],
    ["Log driver", c.log_driver], ["Created", when(c.created)], ["Id", (() => { const x = el("code", c.id, "c"); return x; })()],
  ]));
  if (c.privileged) parts.push(el("p", "This container runs privileged: it has almost the same power over this machine as root.", "warn"));
  else if (c.cap_add && c.cap_add.length) parts.push(el("p", "Extra powers (capabilities): " + c.cap_add.join(", "), "muted"));
  if (s.health_log && s.health_log.length && s.health !== "healthy") parts.push(el("p", "Last health check: " + s.health_log[s.health_log.length - 1], "muted"));

  parts.push(el("h3", "Ports"));
  parts.push(c.ports.length ? table(["In the container", "On this machine"], c.ports.map((p) => [p.container, p.host_port ? (p.host_ip && p.host_ip !== "0.0.0.0" && p.host_ip !== "::" ? p.host_ip + ":" : "all addresses, port ") + p.host_port : "not published"])) : el("p", "None.", "muted"));
  parts.push(el("h3", "Networks"));
  parts.push(c.networks.length ? table(["Network", "Address", "Gateway", "Names"], c.networks.map((n) => [n.name, [n.ip, n.ipv6].filter(Boolean).join(", "), n.gateway, n.aliases.join(", ")])) : el("p", "None.", "muted"));
  parts.push(el("h3", "Storage"));
  parts.push(c.mounts.length ? table(["In the container", "From", "Kind", "Access"], c.mounts.map((m) => [m.destination, m.type === "volume" ? "volume " + m.name : m.source, m.type, m.rw ? "read and write" : "read only"])) : el("p", "Nothing mounted: its files are lost when it is removed.", "muted"));
  parts.push(el("h3", "Environment"));
  if (!c.env.length) parts.push(el("p", "None.", "muted"));
  else {
    parts.push(table(["Name", "Value"], c.env.map(([k, v, hid]) => [k, c.env_values ? (hid ? (v === "(hidden)" ? "hidden: the name looks like a secret" : v) : v) : ""])));
    parts.push(el("p", c.env_values ? "Values whose name looks like a secret (password, token, key...) and passwords inside addresses are never sent to this page." : "Only administrators see the values.", "muted"));
  }
  if (c.labels.length) {
    const det = el("details"); det.append(el("summary", `Labels (${c.labels.length})`), table(["Label", "Value"], c.labels)); parts.push(det);
  }
  if (isAdmin && s.status === "running") parts.push(...consoleParts(c));
  parts.push(el("h3", "Log"));
  const lr = el("button", "Refresh log"), lb = el("pre", "Loading…"); lb.id = "logbox";
  const loadLog = async () => {
    lb.textContent = "Loading…";
    const x = await api("/api/containers/logs?id=" + encodeURIComponent(id));
    lb.textContent = x.ok ? ((await x.json()).log || "(the log is empty)") : await errText(x);
    lb.scrollTop = lb.scrollHeight;
  };
  lr.onclick = loadLog;
  parts.push(el("p", "The last 300 lines.", "muted"), lr, lb);
  box.replaceChildren(...parts);
  loadLog();
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}

/* ---- 6.70.0: new container, download an image, remove (administrators) */
async function removeOne(c, btn) {
  const typed = prompt(`Remove the container "${c.name}"? Its own files are lost; its named volumes are kept.\n\nType its name to confirm:`);
  if (typed === null) return;
  btn.disabled = true;
  const r = await api("/api/containers/remove", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: c.id, name: typed.trim() }) });
  btn.disabled = false;
  if (!r.ok) { $("err").textContent = c.name + ": " + await errText(r); return; }
  if (openId === c.id) { openId = null; $("detail").hidden = true; }
  await load(); loadDash();
}

function words(s) {
  // split like a shell: spaces separate words, "double" or 'single' quotes keep them together; nothing is expanded
  const out = []; let cur = "", q = null, any = false;
  for (const ch of s) {
    if (q) { if (ch === q) q = null; else cur += ch; continue; }
    if (ch === '"' || ch === "'") { q = ch; any = true; continue; }
    if (/\s/.test(ch)) { if (cur || any) out.push(cur); cur = ""; any = false; continue; }
    cur += ch;
  }
  if (q) throw new Error("A quote in the command is not closed.");
  if (cur || any) out.push(cur);
  return out;
}
function lineRow(box, fields) {
  const row = el("div", undefined, "line");
  for (const f of fields) row.append(f);
  const x = el("button", "Remove"); x.type = "button"; x.onclick = () => row.remove(); row.append(x);
  box.append(row); return row;
}
function inp(ph, type, cls) { const i = el("input"); i.placeholder = ph; if (type) i.type = type; if (cls) i.className = cls; i.autocomplete = "off"; return i; }
function addPort() {
  const h = inp("on this machine", "number"), c = inp("in the container", "number"), p = el("select"), lab = el("label"), lo = el("input");
  h.min = c.min = 1; h.max = c.max = 65535;
  for (const v of ["tcp", "udp"]) p.append(new Option(v, v));
  lo.type = "checkbox"; lab.append(lo, document.createTextNode(" this machine only"));
  const row = lineRow($("nports"), [h, el("span", "→"), c, p, lab]);
  row.get = () => ({ host: +h.value, container: +c.value, proto: p.value, ip: lo.checked ? "127.0.0.1" : "" });
}
function addVol() {
  const s = inp("app_data or /srv/app", "", "wide"), t = inp("/data (in the container)", "", "wide"), lab = el("label"), ro = el("input");
  ro.type = "checkbox"; lab.append(ro, document.createTextNode(" read only"));
  const warn = el("span", "", "warn");
  const row = lineRow($("nvols"), [s, el("span", "→"), t, lab, warn]);
  const check = () => { warn.textContent = ro.checked && writable(t.value) ? "the container usually needs to write here" : ""; };
  ro.onchange = check; t.oninput = check;
  row.get = () => ({ source: s.value.trim(), target: t.value.trim(), read_only: ro.checked });
}
// 6.71.1: places an app writes its own files to; "read only" there usually stops it from starting or saving
function writable(target) {
  return /(^|\/)(config|configs|conf|data|cache|db|database|var|state|storage|app|uploads|logs?)(\/|$)/i.test((target || "").trim());
}
function addEnv() {
  const n = inp("NAME"), v = inp("value", "", "wide");
  const row = lineRow($("nenv"), [n, el("span", "="), v]);
  row.get = () => [n.value.trim(), v.value];
}
async function fillChoices() {
  const [ri, rn] = await Promise.all([api("/api/images"), api("/api/dnetworks")]);
  if (ri.ok) {
    const dl = $("imagelist"); dl.replaceChildren();
    for (const i of (await ri.json()).images || []) if (!i.dangling) for (const t of i.tags || [i.repository + ":" + i.tag]) dl.append(new Option(t));
  }
  if (rn.ok) {
    const s = $("nnet"); while (s.options.length > 1) s.remove(1);
    for (const n of (await rn.json()).networks || []) if (!["none", "bridge"].includes(n.name)) s.append(new Option(n.name + (n.project ? " (" + n.project + ")" : ""), n.name));
  }
}
function openForm() {
  $("pullbox").hidden = true; $("newform").hidden = false; $("nerr").textContent = "";
  if (!$("nports").children.length) addPort();
  fillChoices(); $("nimage").focus();
}
/* 6.71.1: the progress in words ("4 of 9 parts downloaded, 2 min 10 s"); a job is followed until it ends, and one
   still running when the page opens (you went to another page meanwhile) is picked up again. */
function dur(s) { return s < 60 ? s + " s" : Math.floor(s / 60) + " min " + (s % 60) + " s"; }
function progText(j) {
  const p = j.progress || {};
  const t = dur(p.seconds || 0);
  if (j.status !== "running") return (j.status === "done" ? "Done" : "Failed") + " after " + t + ".";
  if (!p.parts) return "Working… " + t;
  if (p.downloaded < p.parts) return `Downloading: ${p.downloaded} of ${p.parts} parts done, ${t}. Large parts take a while and show no amount until they are done.`;
  if (p.unpacked < p.parts) return `Unpacking: ${p.unpacked} of ${p.parts} parts, ${t}.`;
  return "Finishing… " + t;
}
let following = null;
async function follow(jid, title, onDone) {
  following = jid;
  $("jobsec").hidden = false; $("jobtitle").textContent = title; $("jobprog").textContent = ""; $("jobbox").textContent = "Starting…";
  for (;;) {
    const r = await api("/api/containers/jobs/" + jid);
    if (following !== jid) return;
    if (!r.ok) { $("jobbox").textContent = await errText(r); return; }
    const j = await r.json();
    $("jobprog").textContent = progText(j);
    $("jobbox").textContent = j.lines.join("\n") || "Working…";
    $("jobbox").scrollTop = $("jobbox").scrollHeight;
    if (j.status !== "running") {
      $("jobtitle").textContent = title + (j.status === "done" ? ": done" : ": failed");
      if (j.status === "failed" && j.error && !j.lines.includes(j.error)) $("jobbox").textContent += "\n\n" + j.error;   // once, not twice
      if (onDone) onDone(j);
      return;
    }
    await new Promise((res) => setTimeout(res, 1500));
  }
}
async function resumeJobs() {
  const r = await api("/api/containers/jobs");
  if (!r.ok) return;
  const js = (await r.json()).jobs || [];
  const j = js.find((x) => x.status === "running") || js[0];
  if (!j) return;
  follow(j.id, j.title, async (x) => { await load(); loadDash(); if (x.status === "done" && x.result && x.result.id) openDetail(x.result.id); });
}
async function startNew() {
  $("nerr").textContent = "";
  let command;
  try { command = $("ncmd").value.trim() ? words($("ncmd").value.trim()) : []; } catch (e) { $("nerr").textContent = e.message; return; }
  const spec = {
    image: $("nimage").value.trim(), name: $("nname").value.trim(), restart: $("nrestart").value,
    ports: [...$("nports").children].map((r) => r.get()).filter((p) => p.host || p.container),
    volumes: [...$("nvols").children].map((r) => r.get()).filter((v) => v.source || v.target),
    env: [...$("nenv").children].map((r) => r.get()).filter((e) => e[0]),
    network: $("nnet").value, user: $("nuser").value.trim(), command,
    memory_mb: $("nmem").value ? Math.round(+$("nmem").value) : null, cpus: $("ncpus").value ? +$("ncpus").value : null,
  };
  if (!spec.image) { $("nerr").textContent = "Choose an image."; return; }
  for (const p of spec.ports) if (!(p.host >= 1 && p.host <= 65535 && p.container >= 1 && p.container <= 65535)) { $("nerr").textContent = "Each port needs both numbers, from 1 to 65535."; return; }
  for (const v of spec.volumes) if (!v.source || !v.target.startsWith("/")) { $("nerr").textContent = "Each volume needs a name or folder, and a place in the container starting with /."; return; }
  const lines = [`Start a container from ${spec.image}` + (spec.name ? ` called ${spec.name}` : "") + "?"];
  for (const p of spec.ports) lines.push(`  port ${p.host} on ${p.ip ? "this machine only" : "all addresses"} → ${p.container}/${p.proto}`);
  for (const v of spec.volumes) lines.push(`  ${v.source} → ${v.target}${v.read_only ? " (read only)" : ""}`);
  const ro = spec.volumes.filter((v) => v.read_only && writable(v.target)).map((v) => v.target);
  if (ro.length) lines.push("", `Careful: ${ro.join(", ")} ${ro.length === 1 ? "is" : "are"} read only, but apps usually save their settings or data there. ` +
    "Untick read only unless you are sure.");
  if (!confirm(lines.join("\n"))) return;
  $("ngo").disabled = true;
  const r = await api("/api/containers/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(spec) });
  if (!r.ok) { $("ngo").disabled = false; $("nerr").textContent = await errText(r); return; }
  const { job } = await r.json();
  follow(job, "Start " + (spec.name || spec.image), async (j) => {
    $("ngo").disabled = false;
    if (j.status === "done") { $("newform").hidden = true; await load(); loadDash(); if (j.result && j.result.id) openDetail(j.result.id); }
    else $("nerr").textContent = j.error || "It did not start.";
  });
}
async function startPull() {
  const image = $("pimage").value.trim();
  if (!image) return;
  $("pullgo").disabled = true;
  const r = await api("/api/containers/pull", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ image }) });
  if (!r.ok) { $("pullgo").disabled = false; $("jobsec").hidden = false; $("jobtitle").textContent = "Download " + image; $("jobbox").textContent = await errText(r); return; }
  const { job } = await r.json();
  follow(job, "Download " + image, () => { $("pullgo").disabled = false; loadDash(); fillChoices(); });
}
$("newbtn").onclick = openForm;
$("pullbtn").onclick = () => { $("newform").hidden = true; $("pullbox").hidden = false; $("pimage").focus(); };
$("pullcancel").onclick = () => { $("pullbox").hidden = true; };
$("ncancel").onclick = () => { $("newform").hidden = true; };
$("addport").onclick = addPort; $("addvol").onclick = addVol; $("addenv").onclick = addEnv;
$("ngo").onclick = startNew; $("pullgo").onclick = startPull;

$("q").addEventListener("input", draw);
$("qclear").onclick = () => { $("q").value = ""; draw(); $("q").focus(); };
(async () => {
  try { const s = await api("/api/system"); if (s.ok) { const d = await s.json(); isAdmin = !d.panel_role || d.panel_role === "admin"; } } catch (e) {}
  await load();
  $("adminbar").hidden = !isAdmin || !data || !data.running;
  loadDash(); loadStats();
  if (isAdmin) resumeJobs();
  if (isAdmin) {                                    // 6.76.0: app logos on or off (for everyone; administrators choose)
    try { const r = await api("/api/containers/logos"); if (r.ok) $("logoson").checked = (await r.json()).enabled; } catch (e) {}
    $("logoson").onchange = async () => {
      const r = await api("/api/containers/logos", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enabled: $("logoson").checked }) });
      if (!r.ok) { $("err").textContent = await errText(r); return; }
      setTimeout(load, $("logoson").checked ? 2500 : 0);    // the list of logos is fetched in the background the first time
    };
  }
  // 6.75.0: "Start a new container" on the Images page opens the form with that image
  const want = new URLSearchParams(location.search).get("image");
  if (isAdmin && want && /^[a-zA-Z0-9][a-zA-Z0-9._/:@+-]{0,254}$/.test(want) && data && data.running) {
    openForm(); $("nimage").value = want; $("nname").focus();
    history.replaceState(null, "", location.pathname);
  }
})();
