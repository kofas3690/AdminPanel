const $ = (id) => document.getElementById(id);
let found = null;           // {url, fp, version} of the server being added
let busy = false;

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  return r;
}
async function errText(r) {
  try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {}
  return "Request failed (" + r.status + ")";
}
const post = (path, obj) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(obj) });
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
};
function say(text, bad) { const m = $("msg"); m.textContent = text || ""; m.className = bad ? "bad" : "muted"; }
const colonFp = (h) => h.toUpperCase().match(/.{2}/g).join(":");

function pill(st) {
  if (st === "up") return el("span", "pill on", "Up");
  if (st === "cert_changed") return el("span", "pill bad", "Certificate changed");
  if (st === "not_adminpanel") return el("span", "pill bad", "Not AdminPanel");
  return el("span", "pill off", "Down");
}

function openLink(url) {
  // Only an https address that this server itself checked and stored is ever turned into a link.
  if (!/^https:\/\/[^\s"'<>]+$/.test(url)) return el("span", "muted", url);
  const a = el("a", "", url.replace(/^https:\/\//, "").replace(/\/$/, ""));
  a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer";
  return a;
}

/* 6.52.0: the version cell says whether that server is behind the newest AdminPanel known here, and links to its own
   Software updates page, where it shows the exact command. Since 6.61.0 such a server can also be updated from here
   when it is on the remote list (see updateParts). */
function versionCell(ver, behind, url) {
  const td = el("td", "", ver || "");
  if (behind) {
    td.append(document.createTextNode(" "), el("span", "pill bad", "Behind"));
    if (url && /^https:\/\/[^\s"'<>]+$/.test(url)) {
      const a = el("a", "", "How to update");
      a.href = url.replace(/\/$/, "") + "/updates.html#panel"; a.target = "_blank"; a.rel = "noopener noreferrer";
      td.append(document.createTextNode(" "), a);
    }
  }
  return td;
}

/* 6.61.0: a server that is also on the remote list (adminpanel-setup add-host) can be updated from here: its package
   lists are refreshed, then its updates installed (AdminPanel too), as that server's own update job. The work runs on
   this server in the background; the row shows how it is going. */
const upd = {};               // remote id -> last known state
let updTimer = null;

function updateParts(h, td) {
  const st = upd[h.remote];
  const running = st && st.state === "running";
  if (h.behind && !running && batch.state !== "running") {
    const b = el("button", "", "Update now");
    b.addEventListener("click", () => startUpdate(h));
    td.append(document.createTextNode(" "), b);
  }
  if (st && st.state && st.state !== "none") {
    const line = el("div", st.state === "failed" ? "bad" : "muted");
    if (running) line.textContent = (st.words || "Starting") + "…";
    else if (st.state === "done") line.textContent = "Updated" + (st.version ? " to " + st.version : "") + ".";
    else line.textContent = "Update failed: " + (st.error || "");
    td.append(line);
    if ((running || st.state === "failed") && st.tail && st.tail.length) {
      const d = el("details"); d.append(el("summary", "", "Last lines"));
      const pre = el("pre", "updtail", st.tail.join("\n")); d.append(pre); td.append(d);
    }
  } else if (!upd[h.remote]) {
    fetchUpdate(h.remote);
  }
}

async function fetchUpdate(rid) {
  try {
    const r = await api("/api/remote/updates?host=" + encodeURIComponent(rid));
    if (!r.ok) return;
    const st = await r.json();
    const was = upd[rid] && upd[rid].state;
    upd[rid] = st;
    if (st.state !== "none" && (was !== st.state || st.state === "running")) renderLast();
    if (st.state === "running") pollSoon();
    if (was === "running" && st.state === "done") setTimeout(load, 3000);   // its version, after the panel there restarts
  } catch (e) {}
}

function pollSoon() {
  if (updTimer) return;
  updTimer = setTimeout(() => {
    updTimer = null;
    for (const [rid, st] of Object.entries(upd)) if (st && st.state === "running") fetchUpdate(rid);
  }, 5000);
}

async function startUpdate(h) {
  const typed = prompt("Update " + h.name + " now?\n\nIt refreshes the package lists there, then installs all its updates, " +
    "AdminPanel too. The panel there restarts during it. Its users may notice services restarting.\n\nType its name (" + h.name + ") to confirm.");
  if (typed === null) return;
  const r = await post("/api/remote/updates", { host: h.remote, confirm: typed });
  if (!r.ok) { say(await errText(r), true); return; }
  say((await r.json()).message || "");
  upd[h.remote] = { state: "running", words: "Starting" };
  renderLast();
  pollSoon();
}

/* 6.67.0: whose clock is off. Every web server sends its time with each answer (the Date header), so this page compares
   each server's clock with this one's without asking anything new. More than 2 minutes apart: sign-in codes fail. */
function skewWords(s) {
  const a = Math.abs(s);
  const amount = a < 120 ? `${a} s` : a < 7200 ? `${Math.floor(a / 60)} min` : `${Math.floor(a / 3600)} h ${Math.floor((a % 3600) / 60)} min`;
  return amount + (s < 0 ? " behind" : " ahead of");
}
function clockLink(url) {
  const a = el("a", "", "Date & time");
  a.href = url.replace(/\/$/, "") + "/clock.html"; a.target = "_blank"; a.rel = "noopener noreferrer";
  return a;
}
function clockParts(h, td) {
  if (!h.clock_off || typeof h.skew !== "number") return;
  const box = el("div", "muted");
  box.append(el("span", "pill bad", "Clock"), document.createTextNode(" " + skewWords(h.skew) + " this server's "));
  if (/^https:\/\/[^\s"'<>]+$/.test(h.url)) box.append(clockLink(h.url));
  if (h.remote) {                 // 6.68.0: on the remote list: restart its network time from here, over the bridge
    const b = el("button", "", clockBusy[h.remote] ? "Restarting network time..." : "Restart network time");
    b.disabled = !!clockBusy[h.remote];
    b.title = "Restarts the time service there and corrects its clock as soon as a time server answers. " +
      "It needs 'sudo adminpanel-setup remote-clock on' on that server once.";
    b.onclick = () => resyncClock(h);
    box.append(document.createTextNode(" "), b);
  }
  td.append(box);
}
const clockBusy = {};
async function resyncClock(h) {
  if (!confirm("Restart network time on " + h.name + "?\n\nIts time service restarts and its clock is corrected as soon as a " +
    "time server answers (up to about 20 seconds). Nothing else there changes.")) return;
  clockBusy[h.remote] = true; renderLast();
  try {
    const r = await post("/api/remote/clock/resync", { host: h.remote });
    if (!r.ok) { say(await errText(r), true); return; }
    say((await r.json()).message || "");
    await load();
  } finally {
    delete clockBusy[h.remote]; renderLast();
  }
}
function clockSummary(data) {
  const s = $("csum");
  if (!s) return;
  const me = data.self.clock;
  const off = data.hosts.filter((h) => h.clock_off);
  if (me && me.problem) {
    s.textContent = `This server's clock: ${me.title}. Fix it on its Date & time page first; until then the other servers' clocks are not compared.`;
    s.className = "warn"; return;
  }
  if (!off.length) {
    const up = data.hosts.filter((h) => typeof h.skew === "number").length;
    s.textContent = up ? `The clocks of all ${up + 1} servers that answered agree within 2 minutes${me && me.synced ? "; this server's clock is synchronized" : ""}.` : "";
    s.className = "muted"; return;
  }
  s.textContent = `${off.length} server${off.length === 1 ? "'s clock is" : "s' clocks are"} more than 2 minutes from this server's: ` +
    off.map((h) => `${h.name} (${skewWords(h.skew)})`).join(", ") + ". Sign-in codes fail there; its Date & time page can fix it.";
  s.className = "warn";
}
function selfClock(td, me) {
  if (!me || !me.problem) return;
  const box = el("div", "muted");
  box.append(el("span", "pill bad", "Clock"), document.createTextNode(" " + me.title + " "), clockLink(location.origin));
  td.append(box);
}

let lastData = null;
function renderLast() { if (lastData) render(lastData); }

function summary(data) {
  const s = $("vsum");
  if (!s) return;
  const all = 1 + data.hosts.length;
  if (!data.newest) { s.textContent = ""; return; }
  if (!data.behind) { s.textContent = all > 1 ? `All ${all} servers that answered run AdminPanel ${data.newest}, the newest known here.` : `This server runs AdminPanel ${data.newest}, the newest known here.`; s.className = "muted"; return; }
  const can = data.hosts.filter((h) => h.behind && h.remote).length;
  s.textContent = `${data.behind} of ${all} server${all === 1 ? "" : "s"} ${data.behind === 1 ? "runs" : "run"} an older AdminPanel than ${data.newest}. ` +
    (can ? `Update now updates a server that is also on the remote list; ` : "") + `How to update opens a server's own Software updates page.`;
  s.className = "warn";
}

/* 6.62.1: update all behind (on the remote list), one after another, on this server in the background. */
let batch = { state: "none" };
let batchTimer = null;

async function fetchBatch() {
  try {
    const r = await api("/api/remote/updates/all");
    if (!r.ok) return;
    const was = batch.state;
    batch = await r.json();
    if (batch.state === "running") {
      for (const id of batch.ids || []) fetchUpdate(id);
      clearTimeout(batchTimer); batchTimer = setTimeout(fetchBatch, 5000);
    } else if (was === "running") {
      setTimeout(load, 3000);
    }
    renderLast();
  } catch (e) {}
}

function batchParts(data) {
  const box = $("updall");
  if (!box) return;
  box.replaceChildren();
  if (batch.state === "running") {
    const names = batch.names || [];
    const p = el("p", "", `Updating ${(batch.at || 0) + 1} of ${names.length}: ${names[batch.at || 0] || ""}` + (batch.stop ? " (stopping after this one)" : ""));
    box.append(p);
    if (!batch.stop) {
      const b = el("button", "", "Stop after this server");
      b.addEventListener("click", async () => { const r = await post("/api/remote/updates/all/stop", {}); say(r.ok ? (await r.json()).message : await errText(r), !r.ok); fetchBatch(); });
      box.append(b);
    }
    return;
  }
  if (batch.state === "finished" && batch.note) box.append(el("p", "muted", batch.note));
  const can = data.hosts.filter((h) => h.behind && h.remote && !(upd[h.remote] && upd[h.remote].state === "running"));
  if (can.length >= 2) {
    const b = el("button", "", `Update all behind (${can.length})`);
    b.addEventListener("click", () => startAll(can));
    box.append(b);
  }
}

async function startAll(list) {
  const names = list.map((h) => h.name).join(", ");
  const typed = prompt(`Update ${list.length} servers, one after another?\n\n${names}\n\nEach refreshes its package lists, then installs all its updates, AdminPanel too; its panel restarts. ` +
    "It stops at the first one that fails. It runs on this server, so you can close the page.\n\nType update all to confirm.");
  if (typed === null) return;
  const r = await post("/api/remote/updates/all", { hosts: list.map((h) => h.remote), confirm: typed });
  if (!r.ok) { say(await errText(r), true); return; }
  say((await r.json()).message || "");
  fetchBatch();
}

function render(data) {
  lastData = data;
  const rows = $("rows");
  rows.replaceChildren();
  const me = el("tr");
  const n = el("td"); n.append(el("strong", "", data.self.name), document.createTextNode(" "), el("span", "muted", "(this server)"));
  me.append(n, el("td", "muted", "this page"), (() => { const t = el("td"); t.append(el("span", "pill on", "Up")); selfClock(t, data.self.clock); return t; })(),
            versionCell(data.self.version, data.self.behind, location.origin), el("td"));
  rows.append(me);
  for (const h of data.hosts) {
    const tr = el("tr");
    tr.append(el("td", "", h.name));
    const a = el("td"); a.append(openLink(h.url)); tr.append(a);
    const s = el("td"); s.append(pill(h.status));
    if (h.status === "down" && h.error) s.append(document.createTextNode(" "), el("span", "muted", h.error));
    clockParts(h, s);
    tr.append(s);
    const vc = versionCell(h.version, h.behind, h.url);
    if (h.remote) updateParts(h, vc);
    tr.append(vc);
    const act = el("td", "act");
    if (h.status === "cert_changed") {
      const b = el("button", "", "Trust new certificate");
      b.addEventListener("click", () => trustNew(h));
      act.append(b, document.createTextNode(" "));
    }
    const rm = el("button", "", "Remove");
    rm.addEventListener("click", () => remove(h));
    act.append(rm);
    tr.append(act);
    rows.append(tr);
  }
  summary(data);
  clockSummary(data);
  batchParts(data);
  if (!data.hosts.length) {
    const tr = el("tr"); const td = el("td", "muted", "No other servers yet. Use “Add a server” below.");
    td.colSpan = 5; tr.append(td); rows.append(tr);
  }
}

async function load() {
  try {
    const r = await api("/api/fleet/hosts");
    if (!r.ok) { say(await errText(r), true); return; }
    render(await r.json());
  } catch (e) { /* redirected to the login page */ }
}

async function remove(h) {
  if (!confirm("Remove " + h.name + " from this list? The server itself is not changed.")) return;
  const r = await api("/api/fleet/hosts/" + encodeURIComponent(h.id), { method: "DELETE" });
  if (!r.ok) { say(await errText(r), true); return; }
  say("Removed " + h.name + ".");
  load();
}

async function trustNew(h) {
  const ok = confirm(h.name + " now shows a different certificate:\n\n" + colonFp(h.fp) +
    "\n\nOnly accept it if you renewed or replaced that server's certificate yourself and this fingerprint matches.");
  if (!ok) return;
  const r = await post("/api/fleet/hosts/" + encodeURIComponent(h.id) + "/pin", { fp: h.fp });
  if (!r.ok) { say(await errText(r), true); return; }
  say("The new certificate for " + h.name + " is accepted.");
  load();
}

$("addbtn").addEventListener("click", () => { $("addbox").hidden = !$("addbox").hidden; if (!$("addbox").hidden) $("url").focus(); });

$("probe").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (busy) return;
  busy = true; $("probebtn").disabled = true; $("found").hidden = true; found = null; say("Looking…");
  try {
    const url = $("url").value.trim();
    const r = await post("/api/fleet/probe", { url });
    if (!r.ok) { say(await errText(r), true); return; }
    const j = await r.json();
    found = { url, fp: j.fp, version: j.version };
    $("fver").textContent = j.version;
    $("ffp").textContent = colonFp(j.fp);
    $("found").hidden = false;
    say("");
    $("name").focus();
  } catch (err) { /* redirected */ } finally { busy = false; $("probebtn").disabled = false; }
});

$("save").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!found) return;
  const r = await post("/api/fleet/hosts", { name: $("name").value.trim(), url: found.url, fp: found.fp });
  if (!r.ok) { say(await errText(r), true); return; }
  $("url").value = ""; $("name").value = ""; $("found").hidden = true; $("addbox").hidden = true; found = null;
  say("Server added.");
  load();
});

/* 6.63.0: scheduled updates */
function schedShow(s) {
  const sel = $("schedday");
  if (!sel.options.length) for (const [k, v] of Object.entries(s.days || {})) sel.append(new Option(v, k));
  $("schedon").checked = !!s.enabled;
  sel.value = s.day;
  $("schedtime").value = s.time;
  $("schedtz").textContent = s.tz || "local time";
  $("schedsum").textContent = s.enabled ? `${(s.days || {})[s.day] || s.day} at ${s.time}` + (s.next_text ? `, next ${s.next_text}` : "") : "off";
  const l = s.last;
  $("schedlast").textContent = l ? `Last run ${new Date(l.at * 1000).toLocaleString()}: ${l.note}` : "It has not run yet.";
}
async function schedLoad() {
  try { const r = await api("/api/remote/updates/schedule"); if (r.ok) schedShow(await r.json()); } catch (e) {}
}
$("schedsave").addEventListener("click", async () => {
  const r = await api("/api/remote/updates/schedule", { method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ enabled: $("schedon").checked, day: $("schedday").value, time: $("schedtime").value }) });
  if (!r.ok) { say(await errText(r), true); return; }
  schedShow(await r.json());
  say("Saved.");
});

load();
fetchBatch();
schedLoad();               // 6.62.1: an update of several servers that is running already
setInterval(() => { if (!document.hidden) load(); }, 30000);
