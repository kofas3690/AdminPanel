const $ = (id) => document.getElementById(id);
let poll = null;

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  return r;
}
async function errText(r) {
  try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {}
  return "Request failed (" + r.status + ")";
}
const send = (method, path, body) => api(path, { method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
function fmtBytes(n) {
  const u = ["B", "kB", "MB", "GB", "TB"]; let i = 0;
  while (n >= 1000 && i < u.length - 1) { n /= 1000; i++; }
  return (i === 0 || n >= 100 ? n.toFixed(0) : n.toFixed(1)) + " " + u[i];
}
const when = (s) => new Date(s * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
function kv(tb, k, v, cls) { const tr = el("tr"); tr.append(el("th", k)); tr.append(el("td", v, cls)); tb.append(tr); }
const hh = (h) => String(h).padStart(2, "0") + ":00";

for (let h = 0; h < 24; h++) $("hour").append(new Option(hh(h), String(h)));

function drawState(d) {
  const tb = $("state"); tb.replaceChildren();
  const c = d.config;
  const sched = c.schedule === "off" ? "Off: only when you press the button"
    : (c.schedule === "daily" ? "Every day" : "Every week") + ", from " + hh(c.hour) + ". Keeps " + c.keep + " copies.";
  kv(tb, "Schedule", sched);
  if (d.running) kv(tb, "Last backup", "Running now…");
  else if (!d.last) kv(tb, "Last backup", "No backup has run yet");
  else if (d.last.ok) kv(tb, "Last backup", when(d.last.t) + ", " + fmtBytes(d.last.size) + (d.last.warning ? " (a file changed while it was read)" : ""), "ok");
  else kv(tb, "Last backup", "Failed on " + when(d.last.t) + ": " + (d.last.error || "unknown error"), "bad");
  const disk = c.dest.startsWith("mnt:");
  const label = c.dest === "local" ? "This machine" : disk ? "Disk /mnt/" + c.dest.slice(4) : "Network share \"" + c.dest + "\"";
  if (c.dest !== "local" && !d.dest_ready) kv(tb, "Stored on", label + ": " + (disk ? "not mounted right now. Mount it on the Storage page." : "not connected right now. It is connected automatically when a backup starts."), "bad");
  else kv(tb, "Stored on", label);
  if (d.dest_ready) kv(tb, "Free space", fmtBytes(d.free) + " of " + fmtBytes(d.total) + " on the backup " + (c.dest === "local" || disk ? "disk" : "share"));
  $("now").disabled = d.running;
  $("nowmsg").textContent = d.running ? "A backup is running." : "";
}

function drawCopies(d) {
  const tb = $("copies"); tb.replaceChildren();
  const list = d.archives.slice().reverse();
  if (!list.length) { const tr = el("tr"), td = el("td", "No copies yet.", "muted"); td.colSpan = 4; tr.append(td); tb.append(tr); }
  for (const a of list) {
    const tr = el("tr");
    const nm = el("td", a.name);
    if (a.checked_t) nm.append(el("div", (a.checked_ok ? "Checked fine " : "DAMAGED when checked ") + when(a.checked_t), a.checked_ok ? "muted" : "pill bad"));
    tr.append(el("td", when(a.t)), el("td", fmtBytes(a.size)), nm);
    const td = el("td"), v = el("button", "Check"), x = el("button", "Delete");
    v.onclick = async () => {
      v.disabled = true; v.textContent = "Checking…"; $("err").textContent = "";
      const r = await send("POST", "/api/backup/verify", { name: a.name });
      if (r.ok) { const j = await r.json(); v.textContent = "OK, " + j.entries + " items"; }
      else { $("err").textContent = await errText(r); v.textContent = "Check"; v.disabled = false; }
    };
    x.onclick = async () => {
      if (!confirm("Delete the copy from " + when(a.t) + "?")) return;
      const r = await send("POST", "/api/backup/delete", { name: a.name });
      if (!r.ok) $("err").textContent = await errText(r);
      load(false);
    };
    const br = el("button", "Browse and restore"); br.onclick = () => openBrowse(a);
    td.append(v, " ", br, " ", x); tr.append(td); tb.append(tr);
  }
  const r = $("restore"); r.replaceChildren();
  r.append("Use Browse and restore to look inside a copy and restore all of it or chosen files into a protected folder (see Restored folders below).");
}

async function fillDest(current, targets) {
  const sel = $("dest");
  while (sel.options.length > 1) sel.remove(1);
  try {
    const r = await api("/api/shares");
    if (r.ok) for (const s of (await r.json()).shares) if (s.access === "backup") sel.append(new Option("Network share: " + s.name + " (" + s.server + ")", s.name));
  } catch (e) {}
  for (const t of targets || []) sel.append(new Option("Disk " + t.path + " (" + t.fstype + ", " + fmtBytes(t.free) + " free)", t.name));
  if (current !== "local" && ![...sel.options].some((o) => o.value === current)) sel.append(new Option((current.startsWith("mnt:") ? "Disk /mnt/" + current.slice(4) : "Network share: " + current) + " (not available)", current));
  sel.value = current;
}

async function load(fillForm) {
  const r = await api("/api/backup");
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  const d = await r.json();
  drawState(d); drawCopies(d); loadRestores();
  if (fillForm) {
    $("sources").value = d.config.sources.join("\n");
    $("exclude").value = (d.config.exclude || []).join("\n");
    await fillDest(d.config.dest, d.targets);
    $("schedule").value = d.config.schedule; $("hour").value = String(d.config.hour); $("keep").value = d.config.keep;
  }
  clearTimeout(poll);
  if (d.running) poll = setTimeout(() => load(false), 3000);
}

$("now").onclick = async () => {
  $("err").textContent = "";
  const r = await send("POST", "/api/backup/start");
  if (!r.ok) $("err").textContent = await errText(r);
  setTimeout(() => load(false), 1200);
};
$("form").addEventListener("submit", async (e) => {
  e.preventDefault(); $("err").textContent = ""; $("savemsg").textContent = "";
  const sources = $("sources").value.split("\n").map((s) => s.trim()).filter(Boolean);
  const exclude = $("exclude").value.split("\n").map((s) => s.trim()).filter(Boolean);
  const r = await send("PUT", "/api/backup/settings", { schedule: $("schedule").value, hour: Number($("hour").value), keep: Number($("keep").value), sources, exclude, dest: $("dest").value });
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  $("savemsg").textContent = "Saved.";
  load(false);
});
load(true);

// What makes a backup big: measure, then add a folder to the "leave out" box (it is saved with Save settings)
function drawSizes(d) {
  const tb = $("sizes"); tb.replaceChildren();
  for (const f of d.folders) {
    const tr = el("tr");
    tr.append(el("td", f.path, f.skipped ? "muted" : undefined));
    tr.append(el("td", fmtBytes(f.bytes)));
    const td = el("td");
    if (f.skipped) td.append(el("span", "left out", "muted"));
    else {
      const b = el("button", "Leave out"); b.type = "button";
      b.onclick = () => {
        const have = $("exclude").value.split("\n").map((s) => s.trim()).filter(Boolean);
        if (!have.includes(f.path)) have.push(f.path);
        $("exclude").value = have.join("\n");
        $("measuremsg").textContent = "Added. Press Save settings to keep the change.";
        $("exclude").scrollIntoView({ block: "center" });
      };
      td.append(b);
    }
    tr.append(td); tb.append(tr);
  }
  $("measuremsg").textContent = "Total " + fmtBytes(d.total) + (d.left_out_bytes ? ", of which " + fmtBytes(d.left_out_bytes) + " is left out." : ".");
}
$("measure").onclick = async () => {
  $("err").textContent = ""; $("measure").disabled = true; $("measuremsg").textContent = "Measuring…";
  try {
    const r = await api("/api/backup/sizes");
    if (!r.ok) { $("err").textContent = await errText(r); $("measuremsg").textContent = ""; return; }
    drawSizes(await r.json());
  } finally { $("measure").disabled = false; }
};

// Browse a copy and restore into a protected folder
let current = null;
const picked = new Set();

function openBrowse(a) {
  current = a; picked.clear();
  $("browse").hidden = false; $("browsehead").textContent = "Copy from " + when(a.t);
  $("bfilter").value = ""; $("rmsg").textContent = "";
  search(); $("browse").scrollIntoView();
}
function updatePicked() {
  $("rsel").disabled = picked.size === 0 || picked.size > 50;
  $("rsel").textContent = "Restore selected" + (picked.size ? " (" + picked.size + ")" : "");
}
async function search() {
  $("err").textContent = ""; $("bnote").textContent = "Reading the copy… large copies can take a minute."; $("blist").replaceChildren();
  const r = await send("POST", "/api/backup/contents", { name: current.name, filter: $("bfilter").value });
  if (!r.ok) { $("bnote").textContent = ""; $("err").textContent = await errText(r); return; }
  const d = await r.json(), box = $("blist");
  $("bnote").textContent = d.total + " items in the copy" + ($("bfilter").value ? ", " + d.matched + " match" : "") + (d.truncated ? "; showing the first " + d.shown.length + ", narrow the search to see others" : "") + ". Tick up to 50.";
  for (const m of d.shown) {
    const row = el("label"); row.style.display = "block";
    const cb = document.createElement("input"); cb.type = "checkbox"; cb.checked = picked.has(m.name);
    cb.onchange = () => { cb.checked ? picked.add(m.name) : picked.delete(m.name); updatePicked(); };
    row.append(cb, " " + m.name + (m.kind === "d" ? "/" : m.kind === "f" ? "  (" + fmtBytes(m.size) + ")" : m.kind === "l" ? "  (link)" : ""));
    box.append(row);
  }
  if (!d.shown.length) box.append(el("span", "Nothing matches.", "muted"));
  updatePicked();
}
async function doRestore(paths, btn) {
  const what = paths.length ? paths.length + " chosen item" + (paths.length === 1 ? "" : "s") : "everything in this copy";
  if (!confirm("Restore " + what + " into a protected folder on this machine? Your live files are not touched.")) return;
  $("err").textContent = ""; $("rmsg").textContent = "Restoring… this can take a while."; btn.disabled = true;
  const r = await send("POST", "/api/backup/restore", { name: current.name, paths });
  if (!r.ok) $("rmsg").textContent = ""; 
  if (!r.ok) $("err").textContent = await errText(r);
  else { const j = await r.json(); $("rmsg").textContent = "Restored " + j.restored + " item" + (j.restored === 1 ? "" : "s") + " to " + j.folder + (j.skipped ? ". Skipped " + j.skipped + " unsafe or unreadable item(s) (for example links pointing outside the folder)." : "."); }
  updatePicked(); $("rall").disabled = false; loadRestores();
}
$("bform").onsubmit = (e) => { e.preventDefault(); search(); };
$("bclose").onclick = () => { $("browse").hidden = true; current = null; };
$("rsel").onclick = () => doRestore([...picked], $("rsel"));
$("rall").onclick = () => doRestore([], $("rall"));

async function loadRestores() {
  const r = await api("/api/backup/restores");
  const tb = $("restores"); tb.replaceChildren();
  if (!r.ok) return;
  const d = await r.json();
  if (!d.restores.length) { const tr = el("tr"), td = el("td", "Nothing restored.", "muted"); td.colSpan = 5; tr.append(td); tb.append(tr); }
  for (const x of d.restores) {
    const tr = el("tr");
    tr.append(el("td", x.name.replace("adminpanel-backup-", "")), el("td", String(x.files)), el("td", fmtBytes(x.size)));
    const f = el("td"); f.append(el("code", x.path)); tr.append(f);
    const ac = el("td"), b = el("button", "Delete");
    b.onclick = async () => {
      if (!confirm("Delete the restored folder " + x.name + " and everything in it?")) return;
      const rr = await send("POST", "/api/backup/restore/delete", { name: x.name });
      if (!rr.ok) $("err").textContent = await errText(rr);
      loadRestores();
    };
    ac.append(b); tr.append(ac); tb.append(tr);
  }
}

async function loadPhoneSwitch() {
  try {
    const r = await api("/api/backup/phone");
    if (r.ok) $("phonerestore").checked = !!(await r.json()).enabled;
  } catch (e) { /* the box stays unticked */ }
}
$("phonerestore").onchange = async () => {
  const box = $("phonerestore"), want = box.checked;
  box.disabled = true;
  try {
    const r = await send("PUT", "/api/backup/phone", { enabled: want });
    if (!r.ok) { box.checked = !want; $("err").textContent = await errText(r); }
  } catch (e) { box.checked = !want; $("err").textContent = "Could not reach the panel."; }
  box.disabled = false;
};
async function loadDeleteSwitch() {
  try {
    const r = await api("/api/backup/phone/delete");
    if (r.ok) $("phonedelete").checked = !!(await r.json()).enabled;
  } catch (e) { /* the box stays unticked */ }
}
$("phonedelete").onchange = async () => {
  const box = $("phonedelete"), want = box.checked;
  box.disabled = true;
  try {
    const r = await send("PUT", "/api/backup/phone/delete", { enabled: want });
    if (!r.ok) { box.checked = !want; $("err").textContent = await errText(r); }
  } catch (e) { box.checked = !want; $("err").textContent = "Could not reach the panel."; }
  box.disabled = false;
};
loadPhoneSwitch();
loadDeleteSwitch();

/* ---- 6.94.0: scheduled container and stack backups (administrators; the section stays hidden for others) */
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
let cbData = null, cbPoll = null;
function cbBox(holder, value, label, checked, title) {
  const l = el("label"); const b = el("input"); b.type = "checkbox"; b.value = value; b.checked = checked;
  l.append(b, " " + label); if (title) l.title = title; holder.append(l); return b;
}
async function cbLoad() {
  let r;
  try { r = await api("/api/containers/backups/schedule"); } catch (e) { return; }
  if (!r.ok) return;                                          // not an administrator, or Docker backups not offered
  cbData = await r.json();
  const s = cbData.settings;
  $("cbsched").hidden = false;
  $("cbon").checked = s.enabled; $("cbtime").value = s.time; $("cbstop").checked = s.stop; $("cbkeep").value = s.keep;
  const days = $("cbdays"); days.replaceChildren(el("span", "on ", "muted"));
  DAYS.forEach((d, i) => cbBox(days, String(i), d, s.days.includes(i)));
  let ctrs = [], stacks = [];
  try { const x = await api("/api/containers"); if (x.ok) ctrs = (await x.json()).containers || []; } catch (e) {}
  try { const x = await api("/api/compose/stacks"); if (x.ok) stacks = ((await x.json()).stacks || []).map((y) => y.name); } catch (e) {}
  const names = [...new Set([...ctrs.map((c) => c.name), ...s.containers])].sort();
  const cb = $("cbctrs"); cb.replaceChildren();
  if (!names.length) cb.append(el("span", "No containers.", "muted"));
  for (const n of names) {
    const c = ctrs.find((x) => x.name === n);
    cbBox(cb, n, n + (c ? (c.project ? " (Compose project " + c.project + ")" : "") : " (gone)"), s.containers.includes(n),
      c && c.project ? "Part of a Compose project: if it is a stack written in the panel, choosing the stack also saves its file and folder" : "");
  }
  const allStacks = [...new Set([...stacks, ...s.stacks])].sort();
  const sb = $("cbstacks"); sb.replaceChildren();
  if (!allStacks.length) sb.append(el("span", "No stacks written in the panel.", "muted"));
  for (const n of allStacks) cbBox(sb, n, n + (stacks.includes(n) ? "" : " (gone)"), s.stacks.includes(n));
  cbDrawState();
}
function cbDrawState() {
  const d = cbData;
  const f = $("cbfail"); f.replaceChildren();
  for (const [k, v] of Object.entries(d.failed || {})) f.append(el("p", "Failed: " + k.slice(2) + " on " + when(v.t) + ": " + v.why, "bad"));
  const tb = $("cbhist"); tb.replaceChildren();
  if (!d.history.length) { const tr = el("tr"); const td = el("td", "No scheduled backup has run yet.", "muted"); td.colSpan = 3; tr.append(td); tb.append(tr); }
  for (const h of d.history.slice(0, 20)) {
    const tr = el("tr");
    tr.append(el("td", when(h.t)), el("td", (h.kind === "stack" ? "Stack " : "") + h.name),
      el("td", h.ok ? "Saved, " + fmtBytes(h.size || 0) : "Failed: " + h.why, h.ok ? "ok" : "bad"));
    tb.append(tr);
  }
  $("cbrun").disabled = d.running;
  $("cbmsg").textContent = d.running ? "Backing up now…" : "";
  clearTimeout(cbPoll);
  if (d.running) cbPoll = setTimeout(async () => {
    try { const r = await api("/api/containers/backups/schedule"); if (r.ok) { cbData = await r.json(); cbDrawState(); } } catch (e) {}
  }, 5000);
}
function cbChecked(id) { return [...$(id).querySelectorAll("input:checked")].map((b) => b.value); }
$("cbsave").onclick = async () => {
  const days = cbChecked("cbdays").map(Number);
  if (!days.length) { $("cbmsg").textContent = "Choose at least one day."; return; }
  const body = { enabled: $("cbon").checked, time: $("cbtime").value, days, stop: $("cbstop").checked, keep: Number($("cbkeep").value) || 10,
    containers: cbChecked("cbctrs"), stacks: cbChecked("cbstacks") };
  const r = await send("PUT", "/api/containers/backups/schedule", body);
  $("cbmsg").textContent = r.ok ? "Saved." : await errText(r);
  if (r.ok) cbLoad();
};
$("cbrun").onclick = async () => {
  const r = await send("POST", "/api/containers/backups/schedule/run");
  if (!r.ok) { $("cbmsg").textContent = await errText(r); return; }
  setTimeout(cbLoad, 800);
};
cbLoad();

/* ---- 6.99.0: copy the backups to another server (administrators; the section stays hidden for others) */
let off = null;
async function offLoad() {
  let r;
  try { r = await api("/api/backup/offsite"); } catch (e) { return; }
  if (!r.ok) return;
  off = await r.json();
  const c = off.config;
  $("offsite").hidden = false;
  if ($("ohour").options.length === 0) for (let h = 0; h < 24; h++) { const o = el("option", String(h).padStart(2, "0") + ":00"); o.value = h; $("ohour").append(o); }
  $("ohost").value = c.host; $("oport").value = c.port; $("ouser").value = c.user; $("opath").value = c.path; $("ohour").value = c.hour;
  $("oon").checked = c.enabled; $("omirror").checked = c.mirror; $("orrsync").checked = c.rrsync; $("obw").value = c.bwlimit_kb;
  offDraw();
}
function offDraw() {
  const c = off.config;
  $("okeyline").textContent = off.public_key ? off.authorized_keys_line : "Save the settings once: a key is then made for this.";
  const u = c.user || "backups", f = c.path && c.path.startsWith("/") ? c.path : "/home/" + u + "/" + (off.hostname || "this-server");
  $("osetup").textContent = off.public_key ? [
    "# on the other server, once:",
    `sudo adduser --disabled-password --gecos "" ${u}      # if the user is not there yet`,
    (apInstall("rsync") + "                              ").slice(0, 55) + "# brings rrsync",
    `sudo -u ${u} mkdir -p ${f} ~${u}/.ssh`,
    `echo '${c.rrsync ? `command="rrsync -wo ${f}",restrict` : "restrict"} ${off.public_key}' | sudo -u ${u} tee -a ~${u}/.ssh/authorized_keys`,
  ].join("\n") : "";
  $("otrusted").textContent = off.trusted ? `Trusted: ${off.trusted.key_type} ${off.trusted.fingerprint}` : c.host ? "Its key is not trusted yet: nothing is copied until it is." : "";
  $("otrusted").className = off.trusted ? "ok" : "warn";
  $("oforget").hidden = !off.trusted;
  const tb = $("ohist"); tb.replaceChildren();
  if (!off.history.length) { const tr = el("tr"); const td = el("td", "No copy yet.", "muted"); td.colSpan = 2; tr.append(td); tb.append(tr); }
  for (const h of off.history) {
    const tr = el("tr");
    tr.append(el("td", when(h.t)), el("td", h.ok ? `Copied: ${h.sent_files} file(s) sent (${fmtBytes(h.sent_bytes || 0)}), ${h.deleted} removed there; the backups here come to ${fmtBytes(h.total_bytes || 0)}` : "Failed: " + h.error, h.ok ? "ok" : "bad"));
    tb.append(tr);
  }
  $("orun").disabled = off.running || !off.trusted;
  $("otest").disabled = !off.trusted;
  rkDraw();
}

/* ---- 7.1.0: getting a backup back with a read-only restore key */
function rkDraw() {
  const c = off.config, has = !!off.restore_key, u = c.user || "backups";
  $("orkmake").hidden = has; $("orkmake").disabled = !c.host || !off.trusted;
  for (const id of ["orkcopy", "orklist", "orkforget"]) $(id).hidden = !has;
  $("orkline").hidden = !has;
  if (!has) {
    $("orkstate").textContent = !c.host || !off.trusted ? "First set the server (step 1) and trust its key (step 3)." : "No restore key now: none is kept until you need one.";
    $("orkstate").className = "muted"; $("oremotewrap").hidden = true;
  } else {
    $("orkstate").textContent = `Restore key made ${when(off.restore_key_t)}. Add the line on the other server, then List the backups there. When you have what you need, remove it there and Forget the restore key.`;
    $("orkstate").className = Date.now() / 1000 - off.restore_key_t > 86400 ? "warn" : "muted";
    const mark = "adminpanel-restore@" + (off.hostname || "");
    $("orkline").textContent = [
      "# on the other server, to allow reading back (as an administrator there):",
      `echo '${off.restore_line}' | sudo -u ${u} tee -a ~${u}/.ssh/authorized_keys`,
      "# and afterwards, to take it away again:",
      `sudo -u ${u} sed -i '/${mark.replace(/[.\/]/g, "\\$&")}/d' ~${u}/.ssh/authorized_keys`,
    ].join("\n");
  }
  const tb = $("ohist");
  for (const f of off.fetched || []) {
    const tr = el("tr");
    tr.append(el("td", when(f.t)), el("td", f.ok ? `Brought back: ${f.name} (${fmtBytes(f.size || 0)})` : `Bringing back ${f.name} failed: ${f.error}`, f.ok ? "ok" : "bad"));
    tb.append(tr);
  }
}
$("orkmake").onclick = async () => {
  const r = await send("POST", "/api/backup/offsite/restore-key");
  $("orkmsg").textContent = r.ok ? "" : await errText(r);
  offLoad();
};
$("orkcopy").onclick = async () => { try { await navigator.clipboard.writeText($("orkline").textContent); $("orkcopy").textContent = "Copied"; } catch (e) {} };
$("orkforget").onclick = async () => {
  if (!confirm("Forget the restore key here? Remove its line on the other server too (the second command shown).")) return;
  await send("POST", "/api/backup/offsite/restore-key/forget"); $("oremotewrap").hidden = true; offLoad();
};
$("orklist").onclick = async () => {
  $("orkmsg").textContent = "Asking the other server…";
  const r = await api("/api/backup/offsite/remote");
  if (!r.ok) { $("orkmsg").textContent = await errText(r); return; }
  const d = await r.json(), tb = $("oremote"); tb.replaceChildren(); $("orkmsg").textContent = "";
  $("oremotewrap").hidden = false;
  if (!d.files.length) { const tr = el("tr"); const td = el("td", "No backups there.", "muted"); td.colSpan = 4; tr.append(td); tb.append(tr); }
  for (const f of d.files.slice().reverse()) {
    const tr = el("tr"), act = el("td");
    if (f.here) act.append(el("span", "Here already", "muted"));
    else if (!d.dest_ready) act.append(el("span", "The backup place is not connected", "warn"));
    else {
      const b = el("button", "Bring it back"); b.type = "button";
      b.onclick = () => rkFetch(f, b);
      act.append(b);
    }
    tr.append(el("td", (f.kind === "container" ? "Container or stack: " : "This server: ") + f.name), el("td", fmtBytes(f.size)), el("td", when(f.t)), act);
    tb.append(tr);
  }
};
async function rkFetch(f, btn) {
  if (!confirm(`Bring ${f.name} (${fmtBytes(f.size)}) back into the backup place? Nothing here is replaced.`)) return;
  btn.disabled = true;
  const r = await send("POST", "/api/backup/offsite/fetch", { name: f.name });
  if (!r.ok) { $("orkmsg").textContent = await errText(r); btn.disabled = false; return; }
  const jid = (await r.json()).job, box = $("ofjob"); box.hidden = false;
  for (;;) {
    const x = await api("/api/containers/jobs/" + jid);
    if (!x.ok) { box.textContent = await errText(x); break; }
    const j = await x.json(); box.textContent = (j.lines || []).join("\n");
    if (j.status !== "running") { $("orkmsg").textContent = j.status === "done" ? "It is back: put it back from Copies above." : "Failed: " + (j.error || ""); break; }
    await new Promise((ok) => setTimeout(ok, 1500));
  }
  load(false); offLoad(); $("orklist").click();
}
$("osave").onclick = async () => {
  const body = { enabled: $("oon").checked, host: $("ohost").value.trim(), port: Number($("oport").value) || 22, user: $("ouser").value.trim(),
    path: $("opath").value.trim(), hour: Number($("ohour").value), mirror: $("omirror").checked, bwlimit_kb: Number($("obw").value) || 0, rrsync: $("orrsync").checked };
  const r = await send("PUT", "/api/backup/offsite", body);
  $("omsg").textContent = r.ok ? "Saved." : await errText(r);
  if (r.ok) offLoad();
};
$("ocopy").onclick = async () => { try { await navigator.clipboard.writeText($("osetup").textContent || $("okeyline").textContent); $("ocopy").textContent = "Copied"; } catch (e) {} };
$("oscan").onclick = async () => {
  const box = $("okeys"); box.replaceChildren(el("p", "Asking it…", "muted"));
  const r = await send("POST", "/api/backup/offsite/scan", { host: $("ohost").value.trim(), port: Number($("oport").value) || 22 });
  if (!r.ok) { box.replaceChildren(el("p", await errText(r), "bad")); return; }
  const d = await r.json(); box.replaceChildren();
  if (off.config.host !== $("ohost").value.trim() || off.config.port !== (Number($("oport").value) || 22)) box.append(el("p", "Save the server and port first, then trust its key.", "warn"));
  for (const k of d.keys) {
    const row = el("p"); row.append(el("code", `${k.key_type} ${k.fingerprint}`), " ");
    const b = el("button", "This is it: trust it"); b.type = "button";
    b.onclick = async () => {
      const x = await send("POST", "/api/backup/offsite/trust", { fingerprint: k.fingerprint });
      if (!x.ok) { box.append(el("p", await errText(x), "bad")); return; }
      box.replaceChildren(); offLoad();
    };
    row.append(b); box.append(row);
  }
};
$("oforget").onclick = async () => { if (!confirm("Forget the other server's key? Nothing is copied until it is trusted again.")) return; await send("POST", "/api/backup/offsite/forget"); offLoad(); };
$("otest").onclick = async () => {
  $("otmsg").textContent = "Testing…";
  const r = await send("POST", "/api/backup/offsite/test");
  $("otmsg").textContent = r.ok ? "It logs in and can write there." : await errText(r);
};
$("orun").onclick = async () => {
  $("otmsg").textContent = ""; $("orun").disabled = true;
  const r = await send("POST", "/api/backup/offsite/run");
  if (!r.ok) { $("otmsg").textContent = await errText(r); $("orun").disabled = false; return; }
  const jid = (await r.json()).job, box = $("ojob"); box.hidden = false;
  for (;;) {
    const x = await api("/api/containers/jobs/" + jid);
    if (!x.ok) { box.textContent = await errText(x); break; }
    const j = await x.json(); box.textContent = (j.lines || []).join("\n");
    if (j.status !== "running") { $("otmsg").textContent = j.status === "done" ? "Done." : "Failed: " + (j.error || ""); break; }
    await new Promise((ok) => setTimeout(ok, 1500));
  }
  offLoad();
};
offLoad();
