/* Containers (6.69.0): a dashboard, and the list with live CPU and memory (one container's details: container.js, 6.77.0). Text only: every
   value from Docker is put on the page with textContent, never as HTML. */
const $ = (id) => document.getElementById(id);
let data = null, stats = {}, openId = null, statsTimer = null, isAdmin = false, canAct = false, vpnInfo = null;
let vers = {};                                       // 7.9.107: id -> its newer versions (administrators)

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
  const nd = $("nnetdef");     // 7.9.14: the Run form names the engine's own default network
  if (nd) nd.textContent = o.engine === "podman" ? "Podman's default (podman)" : "Docker's default (bridge)";
  d.replaceChildren(
    card("Containers", String(c.total ?? 0), [`${c.running ?? 0} running, ${c.stopped ?? 0} stopped` + (c.paused ? `, ${c.paused} paused` : ""), dl("Containers")]),
    card("Images", String(o.images ?? 0), [dl("Images")], ["Open Images", "/images.html"]),
    card("Volumes", o.volumes === null ? "?" : String(o.volumes), [dl("Local Volumes")], ["Open Volumes", "/volumes.html"]),
    card("Networks", o.networks === null ? "?" : String(o.networks), [], [o.engine === "podman" ? "Open networks" : "Open Docker networks", "/dnetworks.html"]),
    card(o.engine === "podman" ? "Podman" : "Docker", o.version || "", [o.driver ? "Storage: " + o.driver : "", o.root, o.cpus ? `${o.cpus} CPUs, ${bytes(o.memory)} memory` : "", disk["Build Cache"] ? "Build cache: " + dl("Build Cache") : ""]));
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
const STATES = [["all", "Total"], ["running", "Running", "g"], ["stopped", "Stopped", "r"], ["unhealthy", "Unhealthy", "a"], ["paused", "Paused", "m"], ["updates", "Updates", "a"]];   // 6.80.0: updates
const hasUpdate = (c) => c.update === "update" || c.update === "downloaded";
function bucket(c) {
  if (c.state === "paused") return "paused";
  if (c.state === "running") return c.health === "unhealthy" ? "unhealthy" : "running";
  return "stopped";
}
function counts(list) {
  const n = { all: list.length, running: 0, stopped: 0, unhealthy: 0, paused: 0 };
  n.updates = 0;
  for (const c of list) { const b = bucket(c); n[b]++; if (b === "unhealthy") n.running++; if (hasUpdate(c)) n.updates++; }   // unhealthy ones are running too
  return n;
}
function drawSummary() {
  const s = $("summary"), n = counts(data.containers);
  s.replaceChildren();
  for (const [key, label, dot] of STATES) {
    if ((key === "unhealthy" || key === "paused" || key === "updates") && !n[key] && view !== key) continue;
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
  if (view === "updates") { if (!hasUpdate(c)) return false; }
  else if (view !== "all" && view !== "running" && bucket(c) !== view) return false;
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
  const nb = el("button", c.name, "namebtn"); nb.type = "button"; nb.title = "Details, log, live use and console"; nb.onclick = () => openDetail(c.id);
  nm.append(nb, c.schedule && c.state !== "running" ? el("span", "Waiting", "state grey") : stateTag(c));   // 7.9.24: a job between runs
  if (hasUpdate(c)) {                                 // 6.80.0
    const u = el("span", c.update === "downloaded" ? "Newer image here" : "Update available", "state amber");
    u.title = c.update === "downloaded" ? "A newer version of its image is downloaded already: open it and use Recreate" : "Its registry has a newer version of its image: open it and use Recreate";
    nm.append(u);
  }
  const v = vers[c.id];                               // 7.9.107: a newer version of its image
  if (v && v.newer) {
    const best = v.fix || v.minor || v.major;
    const vb = el("button", "New version " + best.tag, "state amber verbtn"); vb.type = "button";
    vb.title = "Newer versions of " + v.tag + ": choose one to change to"; vb.onclick = () => versionsBox(c, v, row);
    nm.append(vb);
  }
  const m1 = el("div", undefined, "meta"), m2 = el("div", undefined, "meta");
  const t1 = el("span"); t1.append(icon("clock"), document.createTextNode(" " + c.status)); t1.firstChild.style.cssText = "width:13px;height:13px;vertical-align:-2px";
  const t2 = el("span"); t2.append(icon("image"), document.createTextNode(" ")); t2.firstChild.style.cssText = "width:13px;height:13px;vertical-align:-2px"; t2.append(el("b", c.image));
  m1.append(t1, t2);
  if (c.ports) m1.append(el("span", c.ports.replace(/0\.0\.0\.0:|\[?::\]?:/g, "").split(", ").filter((v, i, a) => a.indexOf(v) === i).join(", ")));
  if (c.ports && c.state === "running") { const op = apOpenLinks(c.ports, { image: c.image, vpn: vpnOpen() }); if (op.length) { const s = el("span", undefined, "openports"); s.append(...op); m1.append(s); } }   // 7.9.15
  if (c.project) { const p = el("span"); p.append(document.createTextNode("Compose: "), el("b", c.project)); m2.append(p); }
  if (c.networks) m2.append(el("span", "Network: " + c.networks));
  if (c.by) m2.append(el("span", "Made in the panel by " + c.by));
  if (c.service && !c.schedule) { const sv = el("span", "Service", "state grey"); sv.title = c.service + ": systemd starts and restarts it"; nm.append(sv); }    // 7.9.17
  if (c.schedule) {                                                                 // 7.9.24
    const s = c.schedule, sv = el("span", s.running || c.state === "running" ? "Running its job" : "Scheduled", s.last_ok === false ? "state amber" : "state grey");
    sv.title = "Runs " + s.calendar; nm.append(sv);
    m2.append(el("span", (s.next && s.next !== "n/a" ? "Next run " + s.next : "No next run") +
      (s.last && s.last !== "n/a" ? " · last " + s.last + (s.last_ok === false ? " (failed" + (s.exit_code != null ? ", code " + s.exit_code : "") + ")" : s.last_ok ? " (ok)" : "") : "")));
  }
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
}
function draw() {
  const d = data, box = $("rows"); box.replaceChildren();
  if (!d.installed) apBanner("Docker is not installed on this machine, so there are no containers to manage. ", apInstallBtn("docker.io", { start: "docker.service" }));
  else if (!d.running) apBanner("Docker is installed but its service is not running" + (d.error ? " (" + d.error + ")" : "") + ". ", apStartBtn("docker.service"));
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
/* ---- 7.9.107: newer versions of each container's image (Docker Hub and LinuxServer.io), and Change version */
async function loadVersions(refresh) {
  if (!isAdmin) return;
  try {
    const r = await api("/api/containers/versions" + (refresh ? "?refresh=true" : ""));
    if (!r.ok) return;
    const d = await r.json();
    vers = {}; for (const x of d.containers || []) vers[x.id] = x;
    draw();
  } catch (e) {}
}
const KIND = { fix: "a fix of the same version", minor: "a newer minor version", major: "a new major version: read its release notes first" };
function versionsBox(c, v, row) {
  const old = row.querySelector(".verbox");
  if (old) { old.remove(); return; }
  const box = el("div", undefined, "verbox");
  box.append(el("div", `${c.name} runs ${v.tag}. Newer versions of ${v.repo.replace(/^library\//, "")} built for this server:`, "meta"));
  if (v.stack) box.append(el("div", `It belongs to the stack ${v.stack}: change the version in the stack's file on the Stacks page.`, "warn"));
  for (const k of ["fix", "minor", "major"]) {
    const n = v[k]; if (!n) continue;
    const line = el("div", undefined, "verline");
    line.append(el("b", n.tag), el("span", " " + KIND[k] + (n.updated ? ", " + n.updated.slice(0, 10) : ""), "muted"));
    if (!v.stack) {
      const b = el("button", "Change to " + n.tag); b.type = "button";
      b.onclick = () => changeVersion(c, v, n.tag, k);
      line.append(document.createTextNode(" "), b);
    }
    box.append(line);
  }
  box.append(el("div", "Change version makes the container again on that version with the same settings, watches it for a minute and puts the old one back if it does not stay up. Its volumes and folders are kept.", "meta"));
  row.append(box);
}
async function changeVersion(c, v, tag, k) {
  const lines = [`Change ${c.name} from ${v.tag} to ${tag}?`, "",
    "It is stopped, made again on " + tag + " with the same settings, and watched for a minute. If it does not stay up, the old one is put back.",
    k === "major" ? "\nA new major version can change how the app keeps its data. Read its release notes, and have a backup, before you go ahead." : ""];
  if (!confirm(lines.join("\n"))) return;
  const r = await api("/api/containers/version", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: c.id, tag }) });
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  const { job } = await r.json();
  follow(job, `Change ${c.name} to ${tag}`, () => { load(); loadVersions(); });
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

/* ---- one container: 6.77.0 has its own page (overview, log, live use, console, settings, recreate) */
function openDetail(id) { location.href = "/container.html?id=" + encodeURIComponent(id); }

/* ---- 6.70.0: new container, download an image, remove (administrators) */
async function removeOne(c, btn) {
  const typed = prompt(`Remove the container "${c.name}"? Its own files are lost; its named volumes are kept.\n\nType its name to confirm:`);
  if (typed === null) return;
  btn.disabled = true;
  const r = await api("/api/containers/remove", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: c.id, name: typed.trim() }) });
  btn.disabled = false;
  if (!r.ok) { $("err").textContent = c.name + ": " + await errText(r); return; }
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
function addPort(v) {
  const h = inp("on this machine", "number"), c = inp("in the container", "number"), p = el("select"), on = el("select");
  h.min = c.min = 1; h.max = c.max = 65535;
  for (const v of ["tcp", "udp"]) p.append(new Option(v, v));
  // 6.81.0: where it listens: everywhere, this machine only, or the Quick VPN only (TCP)
  on.append(new Option("all addresses", ""), new Option("this machine only", "127.0.0.1"));
  if (vpnInfo && vpnInfo.vpn) on.append(new Option("VPN only (" + vpnInfo.address + ")", "vpn"));
  on.title = "Who can reach this port";
  p.onchange = () => { if (p.value === "udp" && on.value === "vpn") on.value = ""; on.querySelector('option[value="vpn"]')?.toggleAttribute("disabled", p.value === "udp"); };
  const row = lineRow($("nports"), [h, el("span", "→"), c, p, on]);
  row.get = () => ({ host: +h.value, container: +c.value, proto: p.value, ip: on.value });
  if (v) {                                          // 6.83.0: filled in from a template
    h.value = v.host; c.value = v.container; p.value = v.proto; p.onchange();
    on.value = [...on.options].some((o) => o.value === v.ip && !o.disabled) ? v.ip : "";
  }
  return row;
}
function addVol(v) {
  const s = inp("app_data or /srv/app", "", "wide"), t = inp("/data (in the container)", "", "wide"), lab = el("label"), ro = el("input");
  ro.type = "checkbox"; lab.append(ro, document.createTextNode(" read only"));
  const warn = el("span", "", "warn");
  const row = lineRow($("nvols"), [s, el("span", "→"), t, lab, warn]);
  const check = () => { warn.textContent = ro.checked && writable(t.value) ? "the container usually needs to write here" : ""; };
  ro.onchange = check; t.oninput = check;
  row.get = () => ({ source: s.value.trim(), target: t.value.trim(), read_only: ro.checked });
  row.src = s;
  if (v) { s.value = v.source; t.value = v.target; ro.checked = !!v.read_only; check(); }
  return row;
}
// 6.71.1: places an app writes its own files to; "read only" there usually stops it from starting or saving
function writable(target) {
  return /(^|\/)(config|configs|conf|data|cache|db|database|var|state|storage|app|uploads|logs?)(\/|$)/i.test((target || "").trim());
}
function addEnv(e) {
  const n = inp("NAME"), v = inp("value", "", "wide");
  const row = lineRow($("nenv"), [n, el("span", "="), v]);
  row.get = () => [n.value.trim(), v.value];
  if (e) { n.value = e.name; v.value = e.value; if (e.secret) v.title = "A new random password, made in this browser. Copy it before you start: afterwards only its name is shown."; }
  return row;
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
/* 7.9.24: when it runs: now and all the time, or on a schedule (a systemd calendar time) */
function schedValue() {
  const k = $("nsched").value, t = $("nschedtime").value || "03:00";
  return k === "hourly" ? "hourly" : k === "daily" ? `*-*-* ${t}:00` : k === "weekly" ? `${$("nschedday").value} *-*-* ${t}:00` : k === "custom" ? $("nschedcal").value.trim() : "";
}
function schedRows() {
  const k = $("nsched").value;
  $("nschedmore").hidden = !(k === "daily" || k === "weekly" || k === "custom");
  $("nschedday").hidden = k !== "weekly"; $("nschedtime").hidden = !(k === "daily" || k === "weekly"); $("nschedcal").hidden = k !== "custom";
  $("nschedhelp").hidden = !k;
  $("nschedlim").hidden = !k;                                                      // 7.9.34
  $("nretrywrap").hidden = !k || $("nretries").value === "0";
  if (k) $("nrestart").value = "no";                 // a job runs until it finishes
  $("nrestart").disabled = !!k;
}
$("nsched").onchange = schedRows;
$("nretries").onchange = schedRows;
/* 7.9.18: the health check's ready-made commands (they run in the container's sh) */
function healthHttp(p) { return `curl -fsS -o /dev/null http://localhost:${p}/ || wget -q -O /dev/null http://localhost:${p}/ || exit 1`; }
function healthTcp(p) { return `nc -z 127.0.0.1 ${p} 2>/dev/null || bash -c 'echo > /dev/tcp/127.0.0.1/${p}' 2>/dev/null || exit 1`; }
function healthRows() {
  const k = $("nhkind").value;
  $("nhportrow").hidden = !(k === "http" || k === "tcp"); $("nhcmdrow").hidden = k !== "cmd"; $("nhtimerow").hidden = $("nhhelp").hidden = !k;
  if (!$("nhportrow").hidden && !$("nhport").value) {
    const first = [...$("nports").children].map((r) => r.get()).find((p) => p.container);
    if (first) $("nhport").value = first.container;
  }
}
$("nhkind").onchange = healthRows;
function openForm() {
  $("pullbox").hidden = true; $("newform").hidden = false; $("nerr").textContent = "";
  $("nsvcrow").hidden = !(data && data.engine === "podman" && data.services);       // 7.9.17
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
  const j = js.find((x) => x.status === "running" && x.kind === "update-all") || js.find((x) => x.status === "running") || js[0];   // 7.9.109: the Update all, not its current step
  if (!j) return;
  const wasRunning = j.status === "running";       // 6.77.0: a job that already ended only shows its result here; it does not open a page
  follow(j.id, j.title, async (x) => { await load(); loadDash(); if (wasRunning && x.kind === "run" && x.status === "done" && x.result && x.result.id) openDetail(x.result.id); });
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
    shm_mb: $("nshm").value ? Math.round(+$("nshm").value) : null,
  };
  const hk = $("nhkind").value;                                                      // 7.9.18: a health check
  if (hk) {
    const port = Math.round(+$("nhport").value);
    if (hk !== "cmd" && !(port >= 1 && port <= 65535)) { $("nerr").textContent = "The health check needs the port inside the container."; return; }
    const cmd = hk === "http" ? healthHttp(port) : hk === "tcp" ? healthTcp(port) : $("nhcmd").value.trim();
    if (!cmd) { $("nerr").textContent = "Type the health check's command."; return; }
    spec.health = { cmd, interval: Math.round(+$("nhint").value || 30), retries: Math.round(+$("nhret").value || 3), start: Math.round(+$("nhstart").value || 0) };
  }
  const sched = schedValue();                                                       // 7.9.24
  if ($("nsched").value && !sched) { $("nerr").textContent = "Type the schedule, for example Mon..Fri *-*-* 02:30:00."; return; }
  if (sched) {
    spec.schedule = sched; spec.restart = "no";
    const t = Math.round(+$("ntimeout").value || 0), rt = +$("nretries").value, w = Math.round(+$("nretrywait").value || 5);   // 7.9.34
    if (!(t >= 0 && t <= 1440)) { $("nerr").textContent = "The time limit is 0 to 1440 minutes."; return; }
    if (rt && !(w >= 1 && w <= 120)) { $("nerr").textContent = "The wait between tries is 1 to 120 minutes."; return; }
    Object.assign(spec, { timeout: t, retries: rt, retry_wait: w });
  }
  if (sched && !spec.name) { $("nerr").textContent = "A container that runs on a schedule needs a name."; return; }
  if (!sched && !$("nsvcrow").hidden && $("nsvc").checked) spec.service = true;      // 7.9.17
  if (spec.service && !spec.name) { $("nerr").textContent = "A container that runs as a service needs a name."; return; }
  if (!spec.image) { $("nerr").textContent = "Choose an image."; return; }
  for (const p of spec.ports) if (!(p.host >= 1 && p.host <= 65535 && p.container >= 1 && p.container <= 65535)) { $("nerr").textContent = "Each port needs both numbers, from 1 to 65535."; return; }
  for (const v of spec.volumes) if (!v.source || !v.target.startsWith("/")) { $("nerr").textContent = "Each volume needs a name or folder, and a place in the container starting with /."; return; }
  const lines = [`Start a container from ${spec.image}` + (spec.name ? ` called ${spec.name}` : "") + "?"];
  if (spec.health) lines.push(`  health check every ${spec.health.interval} s: ${spec.health.cmd}`);
  if (spec.schedule) lines.push(`  not started now: it runs on the schedule ${spec.schedule}`);
  if (spec.schedule && spec.timeout) lines.push(`  stopped if a run takes more than ${spec.timeout} minutes`);
  if (spec.schedule && spec.retries) lines.push(`  a failed run is tried again up to ${spec.retries} times, ${spec.retry_wait} minutes apart`);
  if (spec.service) lines.push(`  as the service ap-${spec.name}.service` + (spec.restart === "no" ? "" : ", started at boot"));
  for (const p of spec.ports) lines.push(`  port ${p.host} on ${p.ip === "vpn" ? "the VPN only (" + vpnInfo.address + ")" : p.ip ? "this machine only" : "all addresses"} → ${p.container}/${p.proto}`);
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
    if (j.status === "done") {
      $("newform").hidden = true; await load(); loadDash();
      if (spec.ports.some((p) => p.ip === "vpn")) loadVpn();          // 6.81.0: stay, so the VPN address in the job's lines can be read
      else if (j.result && j.result.id) openDetail(j.result.id);
    }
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
$("newbtn").onclick = () => { $("tplbox").hidden = true; clearTemplate(); openForm(); };
$("pullbtn").onclick = () => { $("newform").hidden = true; $("tplbox").hidden = true; $("pullbox").hidden = false; $("pimage").focus(); };
$("pullcancel").onclick = () => { $("pullbox").hidden = true; };
$("ncancel").onclick = () => { $("newform").hidden = true; };
$("addport").onclick = () => addPort(); $("addvol").onclick = () => addVol(); $("addenv").onclick = () => addEnv();
$("ngo").onclick = startNew; $("pullgo").onclick = startPull;

$("q").addEventListener("input", draw);
$("qclear").onclick = () => { $("q").value = ""; draw(); $("q").focus(); };
(async () => {
  try { const s = await api("/api/system"); if (s.ok) { const d = await s.json(); isAdmin = !d.panel_role || d.panel_role === "admin"; canAct = isAdmin || d.panel_role === "operator"; } } catch (e) {}
  await load();
  $("adminbar").hidden = !isAdmin || !data || !data.running;
  loadDash(); loadStats();
  if (isAdmin) resumeJobs();
  drawUpdateBar();
  loadHealth(); setInterval(loadHealth, 60000);       // 6.84.0: container alerts
  if (isAdmin) loadAuto();                              // 6.88.0
  loadVersions();                                       // 7.9.107: administrators
  loadVpn();                                            // 7.9.22: everyone, for the Open buttons; the section is for administrators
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

/* ---- 6.80.0: which containers have a newer image (checked once a day; Check now for anyone who may act) */
let upd = null;
function ago(t) {
  const s = Math.max(0, Math.round(Date.now() / 1000 - t));
  return s < 120 ? "just now" : s < 7200 ? Math.round(s / 60) + " minutes ago" : s < 172800 ? Math.round(s / 3600) + " hours ago" : Math.round(s / 86400) + " days ago";
}
async function drawUpdateBar() {
  const r = await api("/api/containers/updates");
  if (!r.ok) return;
  upd = await r.json();
  const bar = $("updbar"); bar.hidden = !data || !data.running;
  const vals = Object.values(upd.containers || {});
  const n = vals.filter((x) => x.status === "update" || x.status === "downloaded").length, unk = vals.filter((x) => x.status === "unknown").length;
  $("updtext").textContent = upd.checking ? "Checking the registries for newer images…"
    : !upd.checked ? (upd.enabled ? "Not checked for newer images yet (the first check runs a few minutes after the panel starts)." : "Checking for newer images is off.")
    : (n ? `${n} container${n === 1 ? " has" : "s have"} a newer image` : "Every container runs the newest version of its image") +
      ` (checked ${ago(upd.checked)}${unk ? `; ${unk} could not be checked` : ""}).`;
  $("updtext").title = vals.filter((x) => x.status === "unknown").map((x) => x.ref + ": " + x.error).join("\n");
  $("updnow").disabled = !!upd.checking;
  $("updnow").hidden = !canAct;
  $("upddaily").checked = !!upd.enabled; $("updlab").hidden = !isAdmin;
  if (upd.checking) setTimeout(async () => { await drawUpdateBar(); if (!upd.checking) load(); }, 4000);
}
$("updnow").onclick = async () => {
  $("updnow").disabled = true; $("err").textContent = "";
  const r = await api("/api/containers/updates/check", { method: "POST" });
  if (!r.ok) { $("err").textContent = await errText(r); $("updnow").disabled = false; return; }
  drawUpdateBar();
  loadVersions(true);                                   // 7.9.107: newer versions too
};
$("upddaily").onchange = async () => {
  const r = await api("/api/containers/updates/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enabled: $("upddaily").checked }) });
  if (!r.ok) $("err").textContent = await errText(r);
  drawUpdateBar();
};

/* ---- 6.81.0: container ports on the Quick VPN only (administrators) */
function vpnOpen() {                                  // 7.9.22: what the Open buttons need: the VPN address and its working ports
  return vpnInfo && vpnInfo.vpn ? { address: vpnInfo.address, ports: vpnInfo.ports.filter((p) => p.active).map((p) => p.port) } : null;
}
async function loadVpn() {
  const r = await api("/api/containers/vpnports");
  if (!r.ok) return;
  vpnInfo = await r.json();
  if (data) draw();                                   // 7.9.22: the Open buttons of ports on the VPN
  $("vpnsec").hidden = !vpnInfo.vpn || !isAdmin;
  if (!vpnInfo.vpn || !isAdmin) return;
  $("vpnaddr").textContent = vpnInfo.address;
  const box = $("vpnlist"); box.replaceChildren();
  if (!vpnInfo.ports.length) box.append(el("p", "None yet.", "muted"));
  for (const p of vpnInfo.ports) {
    const row = el("p"), url = `https://${vpnInfo.address}:${p.port}`;
    row.append(el("b", String(p.port)), document.createTextNode(` → 127.0.0.1:${p.port} `),
      el("span", p.active ? (p.target ? "on the VPN" : "on the VPN, but nothing answers on 127.0.0.1:" + p.port + " yet") : "not listening",
         "state " + (p.active && p.target ? "up" : "amber")));
    row.append(document.createTextNode(` ${vpnInfo.address}:${p.port} `));
    const rm = el("button", "Remove"); rm.type = "button";
    rm.onclick = async () => {
      if (!confirm(`Stop passing port ${p.port} from the VPN? The container keeps running; it is then reachable from this server only.`)) return;
      const x = await api("/api/containers/vpnports/remove", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ port: p.port }) });
      if (!x.ok) $("err").textContent = await errText(x);
      loadVpn();
    };
    row.append(rm);
    row.title = "For a web app: " + url;
    box.append(row);
  }
}
$("vpnadd").onclick = async () => {
  const port = +$("vpnport").value;
  $("err").textContent = "";
  if (!(port >= 1 && port <= 65535)) { $("err").textContent = "Type a port from 1 to 65535."; return; }
  const r = await api("/api/containers/vpnports/add", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ port }) });
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  $("vpnport").value = ""; loadVpn();
};

/* ---- 6.83.0: app templates. A template only fills in the New container form above (built in; nothing is downloaded to
   list them). Folders go under /srv/apps/NAME and follow the name while it is changed; a password is made here, in the browser. */
let tpls = null, tplNow = null;
async function openTemplates() {
  $("newform").hidden = true; $("pullbox").hidden = true; $("tplbox").hidden = false; $("tplerr").replaceChildren();
  const r = await api("/api/containers/templates");
  if (!r.ok) { $("tplerr").textContent = await errText(r); return; }
  tpls = await r.json();
  drawTabs(); drawCats(); drawSource(); drawTemplates(); $("tplq").focus();
}
// 7.9.102: the store's tabs (where to look) and kinds (chips); the hidden selects keep the choice
function drawTabs() {
  for (const b of $("storetabs").children) b.setAttribute("aria-selected", String(b.dataset.from === $("tplfrom").value));
}
function sideBtn(label, n, on, fn) {
  const b = el("button", label); b.type = "button"; b.setAttribute("aria-pressed", String(on));
  if (n !== undefined) b.append(el("small", String(n)));
  b.onclick = fn; return b;
}
function drawCats() {                                 // the sidebar: kinds of app, or Docker Hub's filters and categories
  const side = $("storeside"), sel = $("tplcat");
  side.replaceChildren();
  if (isInst()) {                                     // 7.9.108
    const a = inst.data ? inst.data.apps : [], pick = (v) => () => { inst.show = v; drawCats(); drawInstalled(); };
    side.append(el("h4", "Show"),
      sideBtn("All", a.length, inst.show === "", pick("")),
      sideBtn("Running", a.filter((x) => x.state === "running").length, inst.show === "running", pick("running")),
      sideBtn("Stopped", a.filter((x) => x.state !== "running").length, inst.show === "stopped", pick("stopped")),
      sideBtn("With an update", a.filter(hasUpd).length, inst.show === "updates", pick("updates")));
    const from = { panel: "Panel templates", lsio: "LinuxServer.io", hub: "Docker Hub", other: "Other images" };
    side.append(el("h4", "From"));
    for (const [k, w] of Object.entries(from)) { const n = a.filter((x) => x.source === k).length; if (n) side.append(sideBtn(w, n, inst.show === "src:" + k, pick("src:" + k))); }
    return;
  }
  if ($("tplfrom").value === "hub") {
    side.append(el("h4", "Trusted content"),
      sideBtn("All images", undefined, !hub.official, () => { hub.official = false; hub.shown = 48; drawCats(); drawHub(); }),
      sideBtn("Docker Official Images", undefined, hub.official, () => { hub.official = true; hub.shown = 48; drawCats(); drawHub(); }));
    const pick = (k, v) => () => { hub[k] = v; hub.open = null; hub.shown = 48; drawCats(); drawHub(); };
    if (!hub.q && hub.browse && hub.browse.categories.length) {
      side.append(el("h4", "Categories"), sideBtn("All", undefined, !hub.cat, pick("cat", "")));
      for (const [c, n] of hub.browse.categories) side.append(sideBtn(c, n, hub.cat === c, pick("cat", c)));
    }
    if (!hub.q && hub.browse && hub.browse.publishers.length) {        // 7.9.103
      side.append(el("h4", "Publishers"), sideBtn("All", undefined, !hub.pub, pick("pub", "")));
      for (const [c, n] of hub.browse.publishers) side.append(sideBtn(c, n, hub.pub === c, pick("pub", c)));
    }
    return;
  }
  if (!tpls) return;
  const cats = categories();
  while (sel.options.length > 1) sel.remove(1);
  for (const c of cats) sel.append(new Option(c, c));
  if (!cats.includes(sel.value)) sel.value = "";
  const count = (c) => tpls.templates.filter((t) => fromHere(t) && (!c || t.category === c)).length;
  side.append(el("h4", "Categories"));
  for (const c of ["", ...cats]) side.append(sideBtn(c || "All kinds", count(c), sel.value === c, () => { sel.value = c; drawCats(); drawTemplates(); }));
}
for (const b of $("storetabs").children) b.onclick = () => { $("tplfrom").value = b.dataset.from; $("tplfrom").onchange(); };
// one app card, as on Docker Hub: what it is, logo and name, who made it, what it does, then numbers and a Get button
function ago(iso) {
  const t = Date.parse(iso || ""); if (!t) return "";
  const s = Math.max(0, (Date.now() - t) / 1000);
  return s < 3600 ? Math.max(1, Math.round(s / 60)) + "m" : s < 86400 ? Math.round(s / 3600) + "h" : s < 86400 * 365 ? Math.round(s / 86400) + "d" : Math.round(s / 86400 / 365) + "y";
}
function appCard(o) {
  const card = el("div", undefined, "appcard" + (o.off ? " off" : "")), row = el("div", undefined, "row1"), who = el("div");
  card.tabIndex = 0; card.setAttribute("role", "button"); card.title = o.hint || "";
  card.append(el("div", o.kind || "Image", "kind"));
  const t = el("div", o.title, "t");
  who.append(t, el("div", o.pub || "", "pub" + (o.pubOk ? " ok" : "")));
  row.append(DK.logoBox(o.icon, "box"), who);
  card.append(row, el("div", o.about || "", "a"));
  for (const w of o.warn || []) card.append(el("div", w, "u warn"));
  const foot = el("div", undefined, "foot");
  for (const f of o.foot || []) if (f) foot.append(typeof f === "string" ? el("span", f) : f);
  for (const l of o.links || []) {                   // 7.9.108: Open links of an installed app
    const a = el("a", l.label); a.href = l.href; a.target = "_blank"; a.rel = "noopener noreferrer"; a.onclick = (e) => e.stopPropagation(); foot.append(a);
  }
  foot.append(el("span", undefined, "grow"));
  const get = el("button", o.get || "Get", "getbtn" + (o.getClass ? " " + o.getClass : "")); get.type = "button";
  get.setAttribute("aria-label", (o.get || "Get") + " " + o.title);
  get.onclick = (e) => { e.stopPropagation(); o.onclick(); };
  foot.append(get); card.append(foot);
  card.onclick = o.onclick;
  card.onkeydown = (e) => { if ((e.key === "Enter" || e.key === " ") && e.target === card) { e.preventDefault(); o.onclick(); } };
  return card;
}
// the panel's own kinds first (in their order), then LinuxServer.io's, A to Z
function categories() {
  const own = [], more = [];
  for (const t of tpls.templates) { if (!fromHere(t)) continue; const l = t.source === "panel" ? own : more; if (!own.includes(t.category) && !more.includes(t.category)) l.push(t.category); }
  return [...own, ...more.sort((a, b) => a.localeCompare(b))];
}
function drawSource() {
  const p = $("tplsrc"), l = tpls.lsio || { count: 0 };
  p.replaceChildren();
  if (!l.count) { p.textContent = "The LinuxServer.io catalog is not available here."; }
  else p.append(document.createTextNode(`Also ${l.count} apps from the LinuxServer.io catalog (${l.source === "downloaded" ? "downloaded" : "the copy that came with the panel"}` +
    (l.updated ? `, list of ${l.updated.slice(0, 10)}` : "") + "), with the settings from their instructions. "));
  const b = el("button", "Update the list"); b.type = "button";
  b.title = "Downloads the newest list of images from api.linuxserver.io (nothing else is downloaded until you start an app)";
  b.onclick = async () => {
    b.disabled = true; b.textContent = "Downloading…";
    const r = await api("/api/containers/templates/refresh", { method: "POST" });
    if (!r.ok) { b.disabled = false; b.textContent = "Update the list"; $("tplerr").textContent = await errText(r); return; }
    await openTemplates();
  };
  p.append(b);
}
function fromHere(t) {                              // 7.9.102: From: all templates, LinuxServer.io only, or the panel's own only
  const f = $("tplfrom").value;
  return f === "all" || (f === "panel" ? t.source === "panel" : t.source !== "panel" && t.kind !== "stack");
}
function drawTemplates() {
  if ($("tplfrom").value === "hub") { drawHub(); return; }
  if (isInst()) { drawInstalled(); return; }
  const g = $("tplgrid"), q = $("tplq").value.trim().toLowerCase(), only = $("tplcat").value;
  g.replaceChildren();
  for (const cat of categories()) {
    if (only && cat !== only) continue;
    const list = tpls.templates.filter((t) => t.category === cat && fromHere(t) && (!q || [t.title, t.about, t.category, t.image].join(" ").toLowerCase().includes(q)))
      .sort((a, b) => (a.source === "panel" ? 0 : 1) - (b.source === "panel" ? 0 : 1) || (a.source === "panel" ? 0 : a.title.localeCompare(b.title)));
    if (!list.length) continue;
    const head = el("div", cat, "tplcat"); head.append(el("small", list.length + (list.length === 1 ? " app" : " apps"))); g.append(head);
    for (const t of list) {
      const warn = [];
      if (t.needs.length) warn.push("Needs " + t.needs.join(", ") + (t.stack_ok ? ": as a stack" : ": not from here"));
      if (t.in_use.length) warn.push("Already here: " + t.in_use.join(", "));
      g.append(appCard({ kind: t.kind === "stack" ? "Stack · app + database" : t.source === "panel" ? "Template" : "LinuxServer.io", title: t.title, icon: t.icon,
        pub: t.source === "panel" ? "AdminPanel" : "linuxserver.io", pubOk: t.source !== "panel", about: t.about, warn, hint: t.image,
        foot: [t.image.split("/").pop().split(":")[0]], off: t.needs.length && !t.stack_ok,
        get: t.kind === "stack" || (t.needs.length && t.stack_ok) ? "Stack" : t.needs.length ? "Info" : "Get", getClass: t.needs.length && !t.stack_ok ? "alt" : "",
        onclick: () => t.kind === "stack" ? makeStack(t) : t.needs.length ? cannotUse(t) : useTemplate(t) }));
    }
  }
  if (!g.children.length) g.append(el("p", "No app matches.", "muted"));
}
// 6.85.0: an app that needs privileged mode, the host's network, a capability or a device is not started from this form
function cannotUse(t) {
  const e = $("tplerr"), a = el("a", "its instructions"); a.href = t.docs; a.target = "_blank"; a.rel = "noopener noreferrer";
  e.replaceChildren(document.createTextNode(`${t.title} needs ${t.needs.join(", ")}. The New container form does not offer that, because it gives a ` +
    "container more of this machine. "));
  if (t.stack_ok) {                                  // 6.86.0: a capability the stacks allow: the Stacks editor, after reading its instructions
    const b = el("button", "Make it a stack"); b.type = "button"; b.onclick = () => makeStack(t);
    e.append(document.createTextNode("A stack may ask for it: read "), a, document.createTextNode(" first, then "), b);
  } else e.append(document.createTextNode("Stacks refuse it too. Read "), a, document.createTextNode(" if you want to set it up on the command line."));
  e.scrollIntoView({ block: "nearest" });
}
/* 6.86.0: a template as a stack. The server writes the Compose file (with any passwords it needs); this page hands it to
   the Stacks editor on the Compose tab through this tab's sessionStorage, where it is read once and removed. Nothing is
   saved or started until Save and deploy there. */
function stackName(t) {
  const base = (t.kind === "stack" ? t.id.replace(/^stack-/, "") : t.source === "panel" ? t.id : t.title).toLowerCase().replace(/[^a-z0-9_-]+/g, "-").replace(/^[-_]+/, "").slice(0, 60) || "app";
  return freeName(base);
}
async function makeStack(t) {
  $("tplerr").replaceChildren();
  const name = t === tplNow && $("nname").value.trim() && /^[a-z0-9][a-z0-9_-]{0,63}$/.test($("nname").value.trim()) ? $("nname").value.trim() : stackName(t);
  const r = await api("/api/containers/templates/stack", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: t.id, name }) });
  const err = t === tplNow ? $("nerr") : $("tplerr");
  if (!r.ok) { err.textContent = await errText(r); return; }
  const d = await r.json();
  try { sessionStorage.setItem("ap-stack-draft", JSON.stringify({ name: d.name, yaml: d.yaml, vpn_ports: d.vpn_ports, title: t.title })); }
  catch (e) {                                        // no storage here: show the file to copy instead
    const ta = el("textarea"); ta.value = d.yaml; ta.rows = 16; ta.style.width = "100%"; ta.readOnly = true;
    err.replaceChildren(document.createTextNode("This browser would not pass the file to the Compose tab. Copy it from here into New stack there:"), ta);
    return;
  }
  location.href = "/compose.html#new-stack";
}
function secret() {
  const a = new Uint8Array(24); crypto.getRandomValues(a);
  return btoa(String.fromCharCode(...a)).replace(/[+/=]/g, "").slice(0, 24);
}
function freeName(id) {
  const names = new Set(((data && data.containers) || []).map((c) => c.name));
  let n = id, i = 2;
  while (names.has(n)) n = id + "-" + i++;
  return n;
}
function clearTemplate() { tplNow = null; hubNow = null; $("ntpl").hidden = true; $("ntpl").replaceChildren(); }
function tplNotice() {
  const t = tplNow, box = $("ntpl"), name = $("nname").value.trim() || "NAME";
  box.replaceChildren();
  const head = el("p"); head.append(el("b", t.title), document.createTextNode(" — " + t.about + " "));
  const a = el("a", "Its instructions"); a.href = t.docs; a.target = "_blank"; a.rel = "noopener noreferrer"; head.append(a);
  box.append(head);
  if (t.note) box.append(el("p", t.note.replaceAll("NAME", name)));
  const web = t.ports.filter((p) => p.web);
  if (web.length) box.append(el("p", "Its page: " + web.map((p) => `port ${p.host} (${p.web})`).join(" or ") + ". The container's page opens when it has started."));
  for (const p of t.ports) if (p.moved) box.append(el("p", `Port ${p.container}/${p.proto} is in use on this machine already, so ${p.host} is suggested instead.`, "muted"));
  if (web.some((p) => p.ip === "")) box.append(el("p", tpls.vpn ? "" : "Quick VPN is not set up, so its page is on all addresses: anyone who can reach this server can open it. " +
    "Choose \u201cthis machine only\u201d and put it behind a website (Websites page), or set up Quick VPN first.", "warn"));
  if (t.env.some((e) => e.secret)) box.append(el("p", "A new random password is filled in below. Copy it now: once the container runs, only its name is shown.", "warn"));
  if (t.in_use.length) box.append(el("p", "This app runs here already as " + t.in_use.join(", ") + ". A second one needs its own name, ports and folders (filled in).", "warn"));
  const what = [...t.ports.filter((p) => p.about).map((p) => `Port ${p.host} → ${p.container}/${p.proto}: ${p.about}`),
    ...t.volumes.filter((v) => v.about).map((v) => `${v.source.replaceAll("{name}", name)} → ${v.target}: ${v.about}`)];
  if (what.length) { const ul = el("ul"); for (const w of what) ul.append(el("li", w)); box.append(el("p", "Filled in:"), ul); }
  const sb = el("button", "Make it a stack instead"); sb.type = "button"; sb.onclick = () => makeStack(t);    // 6.86.0
  const sp = el("p"); sp.append(sb, document.createTextNode(" — the same app as a Compose file in the Stacks editor, to change before you deploy it."));
  box.append(sp);
  if (t.extras.length) {                            // 6.85.0: what its instructions mention but the form leaves to you
    const ul = el("ul"); for (const w of t.extras) ul.append(el("li", w));
    box.append(el("p", "Also in its instructions, not filled in (add what you need):"), ul);
  }
  box.hidden = false;
}
function useTemplate(t) {
  $("tplbox").hidden = true;
  clearTemplate(); openForm();
  tplNow = t;
  const name = freeName(t.source === "panel" ? t.id : t.title);      // a LinuxServer.io app is named as LinuxServer.io names it
  $("nports").replaceChildren(); $("nvols").replaceChildren(); $("nenv").replaceChildren();
  $("nimage").value = t.image; $("nname").value = name; $("nrestart").value = "unless-stopped"; $("nnet").value = "";
  for (const k of ["nmem", "ncpus", "nuser", "ncmd"]) $(k).value = "";
  $("nhkind").value = ""; $("nhport").value = ""; $("nhcmd").value = ""; healthRows();               // 7.9.18
  $("nsched").value = ""; schedRows();                                                              // 7.9.24
  $("nshm").value = t.shm_mb || "";
  for (const p of t.ports) addPort(p);
  for (const v of t.volumes) { const row = addVol({ ...v, source: v.source.replaceAll("{name}", name) }); row.tpl = v.source; row.last = row.src.value; }
  for (const e of t.env) addEnv({ ...e, value: e.secret ? secret() : e.value });
  if (!t.ports.length) addPort();
  tplNotice();
  $("newform").scrollIntoView({ block: "start" });
  $("nname").focus();
}
$("nname").addEventListener("input", () => {
  if (hubNow && !tplNow) {                          // 7.9.102: the folders filled in from a Docker Hub image follow the name
    const name = $("nname").value.trim() || "app";
    for (const row of $("nvols").children) if (row.tpl && row.src.value === row.last) row.src.value = row.last = row.tpl.replaceAll("{name}", name);
    return;
  }
  if (!tplNow) return;
  const name = $("nname").value.trim() || (tplNow.source === "panel" ? tplNow.id : tplNow.title);
  for (const row of $("nvols").children) {
    if (!row.tpl || row.src.value !== row.last) continue;          // a folder changed by hand is left alone
    row.src.value = row.last = row.tpl.replaceAll("{name}", name);
  }
  tplNotice();
});
$("tplbtn").onclick = openTemplates;
$("tplcancel").onclick = () => { $("tplbox").hidden = true; };
$("tplq").addEventListener("input", () => { if (isInst()) drawInstalled(); else if (tpls && $("tplfrom").value !== "hub") drawTemplates(); });
$("tplq").addEventListener("keydown", (e) => { if (e.key === "Enter" && $("tplfrom").value === "hub") { e.preventDefault(); hubSearch(1); } });
$("tplcat").onchange = () => { if (tpls) drawTemplates(); };
$("tplfrom").onchange = () => {                       // 7.9.102: where to look
  const isHub = $("tplfrom").value === "hub", q = $("tplq").value.trim();
  $("tplhelp").hidden = $("tplsrc").hidden = isHub || isInst(); $("hubhelp").hidden = !isHub;
  $("tplq").placeholder = isHub ? "Search Docker Hub, then press Enter…" : isInst() ? "Search what is installed…" : "Search apps…";
  $("tplq").setAttribute("aria-label", isHub ? "Search Docker Hub" : "Search the app templates");
  $("tplerr").replaceChildren();
  drawTabs(); drawCats();
  if (isHub) { if (q && q !== hub.q) hubSearch(1); else drawHub(); } else if (isInst()) drawInstalled(true); else if (tpls) drawTemplates();
  $("tplq").focus();
};

/* ---- 7.9.108: Installed. Every container as the store shows it: matched to a template (its title and what it is) or
   to Docker Hub by its image, with its state, Open links, an update or newer version, and Manage (its page). */
const isInst = () => $("tplfrom").value === "installed";
let inst = { data: null, show: "", busy: false };
const hasUpd = (x) => x.update === "update" || (x.newer && (x.newer.fix || x.newer.minor || x.newer.major));
async function drawInstalled(reload) {
  const g = $("tplgrid");
  if (reload || !inst.data) {
    if (inst.busy) return;
    inst.busy = true;
    if (!inst.data) g.replaceChildren(el("p", "Loading what is installed…", "muted"));
    try {
      const r = await api("/api/containers/templates/installed");
      if (!r.ok) { $("tplerr").textContent = await errText(r); return; }
      inst.data = await r.json();
    } finally { inst.busy = false; }
    drawCats();
  }
  if (!isInst()) return;
  g.replaceChildren();
  const d = inst.data, q = $("tplq").value.trim().toLowerCase();
  if (!d.running) { g.append(el("p", d.error || "Docker is not running.", "muted")); return; }
  const list = d.apps.filter((x) => (!q || (x.title + " " + x.name + " " + x.image + " " + x.stack).toLowerCase().includes(q)) &&
    (inst.show === "" || (inst.show === "running" ? x.state === "running" : inst.show === "stopped" ? x.state !== "running" :
      inst.show === "updates" ? hasUpd(x) : x.source === inst.show.slice(4))));
  if (!d.apps.length) { g.append(el("p", "Nothing is installed yet. Find an app in the other tabs.", "muted")); return; }
  if (d.counts && d.counts.updates) {                 // 7.9.109: Update all
    const bar = el("div", undefined, "updbar"), b = el("button", "Update all…");
    b.type = "button"; b.onclick = () => updateAll(b);
    bar.append(el("span", d.counts.updates === 1 ? "1 app has an update." : d.counts.updates + " apps have an update."), b);
    g.append(bar);
  }
  if (!list.length) { g.append(el("p", "No installed app matches.", "muted")); return; }
  let group = null;
  for (const x of list) {
    const gname = x.stack ? "Stack: " + x.stack : "Apps";
    if (gname !== group) {
      group = gname;
      const head = el("div", gname, "tplcat");
      const n = list.filter((y) => (y.stack ? "Stack: " + y.stack : "Apps") === gname).length;
      head.append(el("small", n + (n === 1 ? " container" : " containers") + (x.stack ? " · change it on the Stacks page" : "")));
      g.append(head);
    }
    const run = x.state === "running", dot = el("span", undefined, "st");
    dot.style.background = run ? (x.health === "unhealthy" ? "var(--warn)" : "var(--ok)") : "var(--muted)";
    const state = el("span"); state.append(dot, document.createTextNode(run ? (x.health === "unhealthy" ? "Unhealthy" : "Running") : "Stopped"));
    const nv = x.newer && (x.newer.fix || x.newer.minor || x.newer.major);
    const warn = [];
    if (nv) warn.push("New version " + nv.tag);
    else if (x.update === "update") warn.push("A newer build of " + (x.image.split(":").pop() || "its tag") + " is out");
    const kind = { panel: "Template", lsio: "LinuxServer.io", hub: "Docker Hub", other: "Image" }[x.source] || "Image";
    g.append(appCard({ kind, title: x.title, icon: x.icon, hint: x.image, pub: x.name + " · " + x.image, about: x.about || "", warn,
      foot: [state], links: x.open.slice(0, 2).map((o) => ({ label: "Open " + o.port, href: `${o.scheme}://${o.host || location.hostname}:${o.port}/` })),
      get: "Manage", getClass: "alt", onclick: () => openDetail(x.id) }));
  }
  g.append(el("p", "Manage opens the container's page: its logs, settings, Recreate, Change version and Remove. Newer versions show here once the Containers page has looked for them.", "help storemore"));
}

/* 7.9.109: Update all. The plan first (what each app gets, and what is left out and why), then one job that updates them
   one at a time, each watched and put back if it does not stay up. */
async function updateAll(btn) {
  btn.disabled = true;
  try {
    const r = await api("/api/containers/templates/update-all");
    if (!r.ok) { $("tplerr").textContent = await errText(r); return; }
    const p = await r.json();
    if (p.job) { follow(p.job, "Update all", afterUpdateAll); return; }
    if (!p.apps.length) {
      alert("Nothing can be updated here now." + (p.skipped.length ? "\n\n" + p.skipped.map((x) => `${x.title} (${x.name}): ${x.why}`).join("\n") : ""));
      return;
    }
    const lines = [p.apps.length === 1 ? "Update this app?" : `Update these ${p.apps.length} apps, one at a time?`, "",
      ...p.apps.map((x) => `• ${x.title} (${x.name}): ${x.why}`), "",
      p.apps.length === 1 ? "It is stopped, made again with the same settings, and watched. If it does not stay up, it is put back as it was." :
        "Each one is stopped, made again with the same settings, and watched. If it does not stay up, it is put back as it was, and the others still go ahead."];
    if (p.skipped.length) lines.push("", "Left out:", ...p.skipped.map((x) => `• ${x.title} (${x.name}): ${x.why}`));
    if (!confirm(lines.join("\n"))) return;
    const s = await api("/api/containers/templates/update-all", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ keys: p.apps.map((x) => x.key) }) });
    if (!s.ok) { $("tplerr").textContent = await errText(s); return; }
    const { job } = await s.json();
    follow(job, `Update ${p.apps.length} app${p.apps.length === 1 ? "" : "s"}`, afterUpdateAll);
    $("jobsec").scrollIntoView({ behavior: "smooth", block: "nearest" });
  } finally { btn.disabled = false; }
}
async function afterUpdateAll() { await load(); if (isInst()) drawInstalled(true); else inst.data = null; }

/* ---- 7.9.102: Docker Hub. Search its public images (on Enter), open one to see its tags, then Use it (the New container
   form, with the image) or Download only. Its ports and folders come from the image itself once it is downloaded. */
let hub = { q: "", page: 1, results: [], more: false, open: null, busy: false, official: false, cat: "", pub: "", view: "", shown: 48, browse: null };
const big = (n) => n >= 1e9 ? (n / 1e9).toFixed(1) + "B" : n >= 1e6 ? (n / 1e6).toFixed(1) + "M" : n >= 1e3 ? (n / 1e3).toFixed(1) + "K" : String(n);
const mb = (n) => !n ? "" : n >= 1e9 ? (n / 1e9).toFixed(2) + " GB" : Math.max(1, Math.round(n / 1e6)) + " MB";
async function hubSearch(page) {
  const q = $("tplq").value.trim();
  if (!q) { hub.q = ""; hub.open = null; drawCats(); drawHub(); return; }
  if (hub.busy) return;
  hub.busy = true; $("tplerr").replaceChildren();
  if (page === 1) { hub = { ...hub, q, results: [], open: null }; $("tplgrid").replaceChildren(el("p", "Searching Docker Hub…", "muted")); }
  try {
    const r = await api("/api/containers/hub/search?" + new URLSearchParams({ q, page }));
    if (!r.ok) { $("tplerr").textContent = await errText(r); if (page === 1) $("tplgrid").replaceChildren(); return; }
    const d = await r.json();
    hub.results = page === 1 ? d.results : hub.results.concat(d.results.filter((x) => !hub.results.some((y) => y.name === x.name)));
    hub.page = page; hub.more = d.more; hub.count = d.count;
    drawCats(); drawHub();
  } finally { hub.busy = false; }
}
async function hubBrowse() {                         // before a search: Docker's official images, most downloaded first
  if (hub.browse || hub.busy) return;
  hub.busy = true;
  try {
    const r = await api("/api/containers/hub/browse");
    if (!r.ok) { $("tplerr").textContent = await errText(r); return; }
    hub.browse = await r.json();
  } finally { hub.busy = false; }
  drawCats(); drawHub();
}
function hubCard(x) {
  return appCard({ kind: "Image", title: x.name, icon: x.icon, hint: x.image,
    pub: x.official ? "Docker Official Image" : "by " + (x.publisher || x.name.split("/")[0]), pubOk: x.official, about: x.description || "No description.",
    foot: [x.updated ? "⏱ " + ago(x.updated) : "", "⤓ " + big(x.pulls) + "+", "☆ " + big(x.stars)], onclick: () => hubTags(x, 1) });
}
function drawHub() {
  const g = $("tplgrid");
  g.replaceChildren();
  if (hub.open) {                                   // an image's own page, with a way back
    const back = el("button", "← Back to " + (hub.q ? "the results" : "Docker Hub")); back.type = "button"; back.className = "storeback";
    back.onclick = () => { hub.open = null; drawHub(); };
    g.append(back, hubTagBox());
    return;
  }
  if (!hub.q) {
    if (!hub.browse) { g.append(el("p", "Loading Docker Hub…", "muted")); hubBrowse(); return; }
    // 7.9.103: as on Docker Hub's front page: images of every publisher, most pulled first, in sections with View all
    const all = hub.browse.results.filter((x) => (!hub.official || x.official) && (!hub.cat || x.categories.includes(hub.cat)) && (!hub.pub || x.publisher === hub.pub));
    const section = (title, list, view, note, full) => {
      const head = el("div", title, "tplcat");
      if (note) head.append(el("small", note));
      if (list.length > 9 && !full) {
        const va = el("button", "View all " + list.length, "storeview"); va.type = "button";
        va.onclick = () => { hub.view = view; hub.shown = 48; drawHub(); $("tplbox").scrollIntoView({ block: "start" }); };
        head.append(va);
      }
      g.append(head);
      const n = full ? hub.shown : 9;
      for (const x of list.slice(0, n)) g.append(hubCard(x));
      if (full && list.length > n) {
        const m = el("button", `Show more (${list.length - n} left)`); m.type = "button"; m.onclick = () => { hub.shown += 48; drawHub(); };
        const p = el("p", undefined, "storemore"); p.append(m); g.append(p);
      }
    };
    if (hub.view || hub.cat || hub.pub || hub.official) {
      if (hub.view) { const back = el("button", "← Back to Docker Hub"); back.type = "button"; back.className = "storeback"; back.onclick = () => { hub.view = ""; drawHub(); }; g.append(back); }
      const title = hub.view === "others" ? "Popular apps from other publishers" : hub.view === "official" ? "Docker Official Images" :
        hub.pub ? (hub.pub === "Docker" ? "Docker Official Images" : "Images by " + hub.pub) : hub.cat || (hub.official ? "Docker Official Images" : "Most pulled images");
      const list = hub.view === "others" ? all.filter((x) => !x.official) : hub.view === "official" ? all.filter((x) => x.official) : all;
      section(title, list, "list", list.length + " images, most pulled first", true);
      if (!list.length) g.append(el("p", "None here. Search above for any other image.", "muted"));
      return;
    }
    section("Most pulled images", all, "list", "every publisher", false);
    section("Docker Official Images", all.filter((x) => x.official), "official", "kept by Docker", false);
    section("Popular apps from other publishers", all.filter((x) => !x.official), "others", "check who made one before you run it", false);
    g.append(el("p", `These are the most pulled images of Docker and ${hub.browse.publishers.length - 1} well-known publishers. Search above for any other image on Docker Hub.` +
      (hub.browse.missing ? ` (${hub.browse.missing} of them did not answer just now.)` : ""), "help storemore"));
    return;
  }
  const list = hub.results.filter((x) => !hub.official || x.official);
  const head = el("div", "Results for \u201c" + hub.q + "\u201d", "tplcat");
  head.append(el("small", hub.count > hub.results.length ? `${big(hub.count)} images, the first ${hub.results.length} shown` : hub.results.length + " images"));
  g.append(head);
  for (const x of list) g.append(hubCard(x));
  if (!list.length) g.append(el("p", hub.official && hub.results.length ? "No Docker Official Image among these. Choose All images." : "Docker Hub has no image matching that.", "muted"));
  if (hub.more) { const m = el("button", "More results"); m.type = "button"; m.onclick = () => hubSearch(hub.page + 1); const p = el("p", undefined, "storemore"); p.append(m); g.append(p); }
}
async function hubTags(x, page) {
  $("tplerr").replaceChildren();
  const r = await api("/api/containers/hub/tags?" + new URLSearchParams({ repo: x.name, page }));
  if (!r.ok) { $("tplerr").textContent = await errText(r); return; }
  const d = await r.json();
  hub.open = { item: x, arch: d.arch, page, more: d.more, tags: page === 1 ? d.tags : hub.open.tags.concat(d.tags) };
  drawHub();
  if (page === 1) $("tplbox").scrollIntoView({ block: "start" });
}
function hubTagBox() {
  const o = hub.open, x = o.item, box = el("div"); box.id = "hubtags";
  const head = el("div", undefined, "apphead"), meta = el("div", undefined, "grow"), h = el("h3", x.name);
  if (x.official) h.append(el("span", "Official", "badge ok"));
  meta.append(h, el("div", x.official ? "Docker Official Image" : "by " + x.name.split("/")[0], "muted"));
  const latest = o.tags.find((g) => g.name === "latest" && g.here) || o.tags.find((g) => g.here);
  const acts = el("div");
  if (latest) {
    const get = el("button", "Get " + latest.name, "getbtn primary"), dl = el("button", "Download only", "getbtn alt");
    get.type = dl.type = "button"; get.onclick = () => useHub(x, latest); dl.onclick = () => hubPull(latest);
    acts.append(get, document.createTextNode(" "), dl);
  }
  head.append(DK.logoBox(x.icon, "box"), meta, acts);
  box.append(head);
  const stats = el("div", undefined, "appstats");
  for (const [v, l] of [["★ " + big(x.stars), "Stars"], [big(x.pulls), "Downloads"], [o.arch, "This server"], [String(o.tags.length) + (o.more ? "+" : ""), "Versions"]]) {
    const d = el("div"); d.append(el("b", v), document.createTextNode(l)); stats.append(d);
  }
  box.append(stats);
  const about = el("p", x.description || "");
  const a = el("a", "Its page on Docker Hub"); a.href = x.page; a.target = "_blank"; a.rel = "noopener noreferrer"; about.append(document.createTextNode(" "), a);
  box.append(about);
  if (!x.official) box.append(el("p", `Not an official image: it was made by ${x.name.split("/")[0]}. Read its page and check who that is before you run it.`, "warn"));
  box.append(el("h4", "Versions"));
  if (!o.tags.length) { box.append(el("p", "It has no tags to download.", "muted")); return box; }
  const t = el("table"), hr = el("tr");
  for (const hh of ["Tag", "Updated", "Size", "Built for", ""]) hr.append(el("th", hh));
  t.append(hr);
  for (const g of o.tags) {
    const tr = el("tr"), use = el("button", "Get", "getbtn"), dl = el("button", "Download only", "getbtn alt"), td = el("td", undefined, "acts");
    use.type = dl.type = "button";
    use.onclick = () => useHub(x, g); dl.onclick = () => hubPull(g);
    if (!g.here) { use.disabled = dl.disabled = true; use.title = dl.title = `Not built for this server's processor (${o.arch}): it would not run here`; }
    const two = el("div"); two.append(use, dl); td.append(two);
    tr.append(el("td", g.name), el("td", (g.updated || "").slice(0, 10)), el("td", mb(g.size)),
      el("td", (g.archs.join(", ") || "not said") + (g.here ? "" : ` (not ${o.arch})`), "archs" + (g.here ? "" : " warn")), td);
    t.append(tr);
  }
  box.append(t, el("p", "Newest first.", "help"));
  if (o.more) { const m = el("button", "More versions"); m.type = "button"; m.onclick = () => hubTags(x, o.page + 1); box.append(m); }
  return box;
}
async function hubPull(g, after) {
  const r = await api("/api/containers/pull", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ image: g.image }) });
  if (!r.ok) { (after ? $("nerr") : $("tplerr")).textContent = await errText(r); return; }
  const { job } = await r.json();
  follow(job, "Download " + g.image, (j) => { loadDash(); fillChoices(); if (after && j.status === "done") after(); });
}
let hubNow = null;
function useHub(x, g) {
  $("tplbox").hidden = true;
  clearTemplate(); openForm();
  hubNow = { item: x, tag: g };
  const name = freeName(x.name.split("/").pop().toLowerCase().replace(/[^a-z0-9_.-]+/g, "-").replace(/^[^a-z0-9]+/, "").slice(0, 60) || "app");
  $("nports").replaceChildren(); $("nvols").replaceChildren(); $("nenv").replaceChildren();
  $("nimage").value = g.image; $("nname").value = name; $("nrestart").value = "unless-stopped"; $("nnet").value = "";
  for (const k of ["nmem", "ncpus", "nuser", "ncmd", "nshm"]) $(k).value = "";
  $("nhkind").value = ""; $("nhport").value = ""; $("nhcmd").value = ""; healthRows();
  $("nsched").value = ""; schedRows();
  addPort();
  hubNotice();
  $("newform").scrollIntoView({ block: "start" });
  $("nname").focus();
}
function hubNotice(filled) {
  const { item: x, tag: g } = hubNow, box = $("ntpl");
  box.replaceChildren();
  const head = el("p"); head.append(el("b", "From Docker Hub: " + x.name + ":" + g.name), document.createTextNode(" — " + (x.description || "") + " "));
  const a = el("a", "Its page"); a.href = x.page; a.target = "_blank"; a.rel = "noopener noreferrer"; head.append(a);
  box.append(head);
  if (!g.here) box.append(el("p", "This tag is not built for this server's processor, so it would not run here. Choose another tag.", "warn"));
  if (filled) box.append(el("p", filled));
  else {
    const b = el("button", "Download it and fill in its ports and folders"); b.type = "button";
    b.onclick = () => { b.disabled = true; b.textContent = "Downloading…"; hubPull(g, () => hubFill(x, g)); };
    const p = el("p"); p.append(document.createTextNode("Its ports and folders are not known until it is downloaded. "), b);
    box.append(p, el("p", "Or fill them in yourself from its page. Starting the container downloads it anyway.", "muted"));
  }
  box.hidden = false;
}
// after the download: the image's own EXPOSE and VOLUME lines, read with the Images page's inspect
async function hubFill(x, g) {
  if (!hubNow || hubNow.tag !== g) return;
  const r = await api("/api/containers/images");
  if (!r.ok) { $("nerr").textContent = await errText(r); return; }
  const short = x.name + ":" + g.name, names = [short, g.image, "docker.io/" + (x.name.includes("/") ? x.name : "library/" + x.name) + ":" + g.name];
  const im = ((await r.json()).images || []).find((i) => (i.tags || []).some((t) => names.includes(t)));
  if (!im) { $("nerr").textContent = "The image was downloaded, but it is not in the list of images. Fill in its ports and folders yourself."; return; }
  const ri = await api("/api/containers/images/inspect?" + new URLSearchParams({ id: im.id }));
  if (!ri.ok) { $("nerr").textContent = await errText(ri); return; }
  const c = await ri.json(), name = $("nname").value.trim() || "app";
  const ports = (c.ports || []).map((p) => /^(\d+)(?:\/(tcp|udp))?$/.exec(p)).filter(Boolean);
  const vols = (c.volumes || []).filter((v) => /^\/[^\s]*$/.test(v) && v !== "/");
  $("nports").replaceChildren(); $("nvols").replaceChildren();
  for (const m of ports) addPort({ host: +m[1], container: +m[1], proto: m[2] || "tcp", ip: tpls && tpls.vpn ? "vpn" : "" });
  if (!ports.length) addPort();
  for (const v of vols) {
    const tpl = "/srv/apps/{name}/" + (v.split("/").filter(Boolean).pop() || "data").replace(/[^A-Za-z0-9_.-]+/g, "_");
    const row = addVol({ source: tpl.replaceAll("{name}", name), target: v }); row.tpl = tpl; row.last = row.src.value;
  }
  const said = [ports.length ? "ports " + ports.map((m) => m[1] + "/" + (m[2] || "tcp")).join(", ") + " (on the same numbers here; change one that is taken)" : "no ports",
    vols.length ? "folders for " + vols.join(", ") + " under /srv/apps/" + name : "no folders it keeps data in"];
  hubNotice("Downloaded. The image says it uses " + said.join(" and ") + ": filled in below. Its own variables apply already; add yours under Environment." +
    (ports.length && !(tpls && tpls.vpn) ? " Its ports are on all addresses: choose \u201cthis machine only\u201d for one that should not be open to everyone." : ""));
  if (!vols.length) $("ntpl").append(el("p", "Without a folder or volume, its files are lost when it is removed: add one if it keeps data.", "warn"));
}

/* ---- 6.84.0: container alerts (unhealthy, restarting, out of memory, stopped with an error, high CPU or memory) */
let health = null;
async function loadHealth() {
  const r = await api("/api/containers/health");
  if (!r.ok) return;
  health = await r.json();
  if (!health || !health.settings) return;
  const f = (health.findings || []).filter((x) => !x.muted), list = $("hlist");
  $("hbar").hidden = false; $("hset").hidden = !isAdmin;
  $("htext").textContent = !health.settings.enabled ? "Container alerts are off." :
    !health.sampled ? "Container alerts are on; the first look is in a minute." :
    !health.ok ? "Container alerts are on, but Docker could not be asked: " + health.error :
    f.length ? `Container alerts: ${f.length} ${f.length === 1 ? "problem" : "problems"} now.` : "Container alerts are on: nothing wrong now.";
  list.replaceChildren();
  for (const x of f) {
    const li = el("li"), a = el("a", x.title); a.href = x.link;
    li.append(a, document.createTextNode(" — " + x.detail)); li.className = x.severity === "critical" ? "crit" : "warn";
    list.append(li);
  }
  list.hidden = !f.length;
}
function drawHealthForm() {
  const s = health.settings, box = $("hmuted");
  $("hon").checked = s.enabled; $("hcpu").value = s.cpu; $("hcpum").value = s.cpu_minutes; $("hmem").value = s.mem; $("hmemm").value = s.mem_minutes;
  box.replaceChildren(); $("herr").textContent = "";
  const names = [...new Set([...((data && data.containers) || []).map((c) => c.name), ...s.muted])].sort();
  if (!names.length) box.append(el("p", "No containers yet.", "muted"));
  for (const n of names) {
    const lab = el("label"), cb = el("input"); cb.type = "checkbox"; cb.value = n; cb.checked = s.muted.includes(n);
    lab.append(cb, document.createTextNode(" " + n)); lab.style.marginRight = "14px"; box.append(lab);
  }
}
$("hset").onclick = () => { if (!health) return; $("hform").hidden = !$("hform").hidden; if (!$("hform").hidden) drawHealthForm(); };
$("hclose").onclick = () => { $("hform").hidden = true; };
$("hsave").onclick = async () => {
  const body = { enabled: $("hon").checked, cpu: +$("hcpu").value, cpu_minutes: +$("hcpum").value, mem: +$("hmem").value, mem_minutes: +$("hmemm").value,
    muted: [...$("hmuted").querySelectorAll("input:checked")].map((c) => c.value) };
  const r = await api("/api/containers/health/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) { $("herr").textContent = await errText(r); return; }
  $("hform").hidden = true; await loadHealth();
};

/* ---- 6.88.0: automatic updates (administrators): which containers and stacks, when, and how long each is watched */
let auto = null;
async function loadAuto() {
  const r = await api("/api/containers/autoupdate");
  if (!r.ok) return;
  auto = await r.json();
  const s = auto.settings, n = s.containers.length + s.stacks.length, held = Object.keys(auto.held || {}).length;
  $("aubar").hidden = false;
  $("autext").textContent = auto.running ? "Automatic updates are running now…" :
    !s.enabled ? "Automatic updates are off." :
    `Automatic updates: daily at ${s.time}, for ${n} ${n === 1 ? "container or stack" : "containers and stacks"}` + (held ? `; ${held} rolled back and held` : "") + ".";
  if (auto.running) setTimeout(loadAuto, 5000);
  if (!$("auform").hidden) drawAutoLists();
}
function tick(box, name, on, extra) {
  const lab = el("label"), cb = el("input"); cb.type = "checkbox"; cb.value = name; cb.checked = on;
  lab.append(cb, document.createTextNode(" " + name + (extra ? " " + extra : ""))); lab.style.marginRight = "14px"; box.append(lab);
}
async function drawAutoForm() {
  const s = auto.settings;
  $("auon").checked = s.enabled; $("autime").value = s.time; $("auwait").value = s.wait; $("auerr").textContent = "";
  const cs = $("aucs"); cs.replaceChildren();
  const own = ((data && data.containers) || []).filter((c) => !c.project).map((c) => c.name);
  const sched = new Set(((data && data.containers) || []).filter((c) => c.schedule).map((c) => c.name));   // 7.9.26
  for (const n of [...new Set([...own, ...s.containers])].sort())
    tick(cs, n, s.containers.includes(n), !own.includes(n) ? "(gone)" : sched.has(n) ? "(on a schedule: updated between its runs)" : "");
  if (!cs.children.length) cs.append(el("p", "No containers outside stacks.", "muted"));
  const st = $("austs"); st.replaceChildren();
  let names = [];
  try { const r = await api("/api/compose/stacks"); if (r.ok) names = ((await r.json()).stacks || []).map((x) => x.name); } catch (e) {}
  for (const n of [...new Set([...names, ...s.stacks])].sort()) tick(st, n, s.stacks.includes(n), names.includes(n) ? "" : "(gone)");
  if (!st.children.length) st.append(el("p", "No stacks.", "muted"));
  drawAutoLists();
}
function drawAutoLists() {
  const hb = $("auheld"); hb.replaceChildren();
  for (const [key, h] of Object.entries(auto.held || {})) {
    const p = el("p", undefined, "warn"), b = el("button", "Try again"); b.type = "button";
    b.onclick = async () => {
      const r = await api("/api/containers/autoupdate/release", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ key }) });
      if (!r.ok) { $("auerr").textContent = await errText(r); return; }
      await loadAuto();
    };
    p.append(document.createTextNode(`Held: ${key.slice(2)} was rolled back on ${new Date(h.t * 1000).toLocaleString()} (${h.why || "it did not stay up"}). `), b);
    hb.append(p);
  }
  const ul = $("auhist"); ul.replaceChildren();
  for (const x of (auto.history || []).slice(0, 15)) {
    const what = x.kind === "skip" ? `skipped ${x.name}: ${x.why}` : x.ok ? `updated ${x.kind} ${x.name}` :
      x.rolled_back ? `rolled back ${x.kind} ${x.name}: ${x.why}` : `could not update ${x.kind} ${x.name}: ${x.why}`;
    const li = el("li", new Date(x.t * 1000).toLocaleString() + " — " + what);
    if (!x.ok) li.className = x.rolled_back ? "warn" : "crit";
    ul.append(li);
  }
  if (!ul.children.length) ul.append(el("li", "None yet."));
}
$("auset").onclick = async () => { if (!auto) return; $("auform").hidden = !$("auform").hidden; if (!$("auform").hidden) await drawAutoForm(); };
$("auclose").onclick = () => { $("auform").hidden = true; };
$("ausave").onclick = async () => {
  const body = { enabled: $("auon").checked, time: $("autime").value || "04:00", wait: +$("auwait").value || 90,
    containers: [...$("aucs").querySelectorAll("input:checked")].map((c) => c.value), stacks: [...$("austs").querySelectorAll("input:checked")].map((c) => c.value) };
  const r = await api("/api/containers/autoupdate/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) { $("auerr").textContent = await errText(r); return; }
  $("auerr").textContent = ""; await loadAuto();
};
$("aurun").onclick = async () => {
  const r = await api("/api/containers/autoupdate/run", { method: "POST" });
  if (!r.ok) { $("auerr").textContent = await errText(r); return; }
  setTimeout(loadAuto, 800);
};
