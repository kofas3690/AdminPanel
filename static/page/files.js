const $ = (id) => document.getElementById(id);
const JSON_H = { "Content-Type": "application/json" };
const S = { user: "", home: "/", path: "/", entries: [], view: [], sel: new Set(), anchor: -1,
            hist: [], hpos: -1, sort: { k: "name", asc: true }, hidden: false, clip: null,
            free: null, accounts: [], editing: null };

/* ---------------- helpers ---------------- */
const join = (a, b) => (a.endsWith("/") ? a : a + "/") + b;
const parentOf = (p) => { const i = p.lastIndexOf("/"); return i <= 0 ? "/" : p.slice(0, i); };
const Q = (o) => new URLSearchParams(o).toString();
const U = (op, extra) => "/api/fs/" + op + "?" + Q({ user: S.user, ...(extra || {}) });

async function A(url, opts) {
  const r = await fetch(url, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  return r;
}
async function errText(r) {
  try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {}
  return "Request failed (" + r.status + ")";
}
async function ok(r) {
  if (r.ok) return true;
  const t = await errText(r);
  if (t.startsWith("Not connected")) { showLogin(t); return false; }
  if (t.startsWith("sudo stopped working")) loadAccounts();     // 7.9.110: it turned itself off
  alert(t);
  return false;
}
const post = (op, body) => A(U(op), { method: "POST", headers: JSON_H, body: JSON.stringify(body) });

function fmtSize(n) {
  const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return (i ? n.toFixed(1) : Math.round(n)) + " " + u[i];
}
const fmtDate = (s) => (s ? new Date(s * 1000).toLocaleString() : "");
const status = (t) => { $("status").textContent = t; };

/* ---------------- icons (fixed artwork, not server data) ---------------- */
const SVG = {
  folder: '<svg viewBox="0 0 24 24"><path fill="#f4c145" d="M3 6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>',
  file: '<svg viewBox="0 0 24 24"><path fill="#9aa4b1" d="M6 2h8l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z"/><path fill="#c8ced6" d="M14 2v5h5z"/></svg>',
  text: '<svg viewBox="0 0 24 24"><path fill="#73bcf7" d="M6 2h8l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z"/><path fill="#fff" d="M7 11h10v1.5H7zm0 3h10v1.5H7zm0 3h6v1.5H7z"/></svg>',
  image: '<svg viewBox="0 0 24 24"><path fill="#7fd47a" d="M6 2h8l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z"/><circle cx="10" cy="12" r="1.6" fill="#fff"/><path fill="#fff" d="M6 19l4-4 2.5 2.5L15 15l3 4z"/></svg>',
  archive: '<svg viewBox="0 0 24 24"><path fill="#f08c4f" d="M6 2h8l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z"/><path fill="#fff" d="M10 4h2v2h-2zm0 3h2v2h-2zm0 3h2v2h-2zm0 3h2v4h-2z"/></svg>',
  link: '<svg viewBox="0 0 24 24"><path fill="#b39ddb" d="M6 2h8l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z"/><path fill="#fff" d="M8 16l6-6m0 0h-4m4 0v4" stroke="#fff" stroke-width="1.6" fill="none"/></svg>',
};
function icon(kind) {
  const s = document.createElement("span");
  s.className = "ico";
  s.innerHTML = SVG[kind] || SVG.file;
  return s;
}
const EXT = (n) => { const i = n.lastIndexOf("."); return i > 0 ? n.slice(i + 1).toLowerCase() : ""; };
const TEXT_EXT = new Set(("txt md markdown log conf cfg config ini json jsonc yaml yml xml html htm xhtml css scss sass less js mjs cjs jsx ts tsx py pyw sh bash zsh ksh service timer socket mount target path network netdev link desktop toml csv tsv sql env rc list sources repo gitignore gitattributes php rb go rs c h cpp cc hpp java kt swift lua pl pm properties patch diff mk make cmake gradle awk tf hcl vue svelte ps1 bat cmd").split(" "));
const IMG_EXT = new Set("png jpg jpeg gif webp bmp svg ico".split(" "));
const ARC_EXT = new Set("zip tar gz tgz xz bz2 7z rar zst deb".split(" "));
const isDirEntry = (e) => e.type === "dir" || e.link_dir;
function kindOf(e) {
  if (isDirEntry(e)) return "folder";
  if (e.type === "link") return "link";
  const x = EXT(e.name);
  if (IMG_EXT.has(x)) return "image";
  if (ARC_EXT.has(x)) return "archive";
  if (TEXT_EXT.has(x)) return "text";
  return "file";
}
function kindLabel(e) {
  if (isDirEntry(e)) return e.type === "link" ? "Link to folder" : "Folder";
  if (e.type === "link") return "Link";
  const x = EXT(e.name);
  return x ? x.toUpperCase() + " file" : "File";
}

/* ---------------- sign-in and accounts ---------------- */
function showLogin(msg, canCancel) {
  $("explorer").hidden = S.accounts.length === 0 || !canCancel ? true : $("explorer").hidden;
  $("loginbox").hidden = false;
  $("lmsg").textContent = msg || "";
  $("lcancel").hidden = !canCancel;
  try { if (!$("luser").value) $("luser").value = localStorage.getItem("fsUser") || ""; } catch (e) {}
  $("lpass").value = "";
  ($("luser").value ? $("lpass") : $("luser")).focus();
}

/* After three wrong passwords the server makes you wait. The Connect button counts the seconds down. */
let waitTimer = null, waitLeft = 0;
function startWait(seconds) {
  const btn = document.querySelector("#lform button.primary");
  const label = btn.dataset.label || btn.textContent;
  btn.dataset.label = label;
  clearInterval(waitTimer);
  waitLeft = seconds;
  const tick = () => {
    if (waitLeft <= 0) {
      clearInterval(waitTimer);
      btn.disabled = false; btn.textContent = label; $("lmsg").textContent = "";
      return;
    }
    btn.disabled = true; btn.textContent = "Wait " + waitLeft + " s";
    waitLeft--;
  };
  tick();
  waitTimer = setInterval(tick, 1000);
}
/* Shows why a connect attempt failed (the server's own words, including how many tries are left). */
async function showConnectError(r) {
  $("lmsg").textContent = await errText(r);
  const wait = parseInt(r.headers.get("Retry-After") || "0", 10);
  if (wait > 0) startWait(wait);
}

$("lform").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (waitLeft > 0) return;
  const user = $("luser").value.trim(), password = $("lpass").value;
  $("lmsg").textContent = "Connecting\u2026";
  const r = await A("/api/fs/connect", { method: "POST", headers: JSON_H, body: JSON.stringify({ user, password }) });
  $("lpass").value = "";
  if (!r.ok) { await showConnectError(r); return; }
  const d = await r.json();
  $("lmsg").textContent = "";
  await enter(d.user, d.home);
});
$("lcancel").onclick = () => { $("loginbox").hidden = true; $("explorer").hidden = false; };
$("addacct").onclick = () => showLogin("", true);

async function loadAccounts() {
  const r = await A("/api/fs/accounts");
  S.accounts = r.ok ? await r.json() : [];
  const sel = $("acct");
  sel.replaceChildren();
  for (const a of S.accounts) {
    const o = document.createElement("option");
    o.value = a.user; o.textContent = a.user;
    sel.appendChild(o);
  }
  sel.value = S.user;
  showSudo();
}

/* ---------------- 7.9.110: sudo ---------------- */
let sudoTimer = null;
function showSudo() {
  const a = S.accounts.find((x) => x.user === S.user);
  const on = !!(a && a.sudo);
  $("sudobtn").textContent = on ? "Stop sudo" : "Use sudo\u2026";
  $("sudobadge").hidden = $("sudobar").hidden = !on;
  clearInterval(sudoTimer);
  if (!on) return;
  const until = Date.now() + a.sudo_left * 1000;
  const tick = () => {
    const left = Math.max(0, Math.round((until - Date.now()) / 60000));
    $("sudobadge").textContent = "sudo \u00b7 " + (left ? left + " min left" : "ending");
    if (Date.now() >= until) { clearInterval(sudoTimer); loadAccounts(); }
  };
  tick();
  sudoTimer = setInterval(tick, 15000);
}
$("sudobtn").onclick = async () => {
  const a = S.accounts.find((x) => x.user === S.user);
  if (a && a.sudo) {
    await A(U("sudo"), { method: "POST", headers: JSON_H, body: JSON.stringify({ on: false }) });
    await loadAccounts();
    await go(S.path, false);
    return;
  }
  $("sudouser").textContent = $("sudouser2").textContent = S.user;
  $("sudopass").value = ""; $("sudomsg").textContent = "";
  $("sudodlg").showModal();
  $("sudopass").focus();
};
$("sudocancel").onclick = () => $("sudodlg").close();
$("sudoform").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("sudogo").disabled = true; $("sudomsg").textContent = "Checking with sudo\u2026";
  try {
    const r = await A(U("sudo"), { method: "POST", headers: JSON_H, body: JSON.stringify({ on: true, password: $("sudopass").value }) });
    $("sudopass").value = "";
    if (!r.ok) { $("sudomsg").textContent = await errText(r); return; }
    $("sudodlg").close();
    await loadAccounts();
    await go(S.path, false);
  } finally { $("sudogo").disabled = false; }
});

async function enter(user, home) {
  S.user = user; S.home = home; S.hist = []; S.hpos = -1; S.clip = null;
  try { localStorage.setItem("fsUser", user); } catch (e) {}
  $("loginbox").hidden = true;
  $("explorer").hidden = false;
  await loadAccounts();
  buildTree();
  await go(home);
}

$("acct").onchange = () => {
  const a = S.accounts.find((x) => x.user === $("acct").value);
  if (a) enter(a.user, a.home);
};
$("disc").onclick = async () => {
  await A(U("disconnect"), { method: "POST" });
  await loadAccounts();
  if (S.accounts.length) enter(S.accounts[0].user, S.accounts[0].home);
  else { $("explorer").hidden = true; S.user = ""; showLogin(""); }
};

/* ---------------- navigation ---------------- */
async function go(path, push = true) {
  const r = await A(U("list", { path }));
  if (!(await ok(r))) return false;
  const d = await r.json();
  S.path = d.path; S.entries = d.items; S.free = d.free; S.sel.clear(); S.anchor = -1;
  if (push) { S.hist = S.hist.slice(0, S.hpos + 1); S.hist.push(S.path); S.hpos = S.hist.length - 1; }
  $("filter").value = "";
  renderAddr(); render(); markTree();
  if (d.truncated) status("Only the first 5000 entries are shown.");
  return true;
}
const refresh = () => go(S.path, false);
const up = () => { if (S.path !== "/") go(parentOf(S.path)); };
const back = () => { if (S.hpos > 0) { S.hpos--; go(S.hist[S.hpos], false); } };
const fwd = () => { if (S.hpos < S.hist.length - 1) { S.hpos++; go(S.hist[S.hpos], false); } };
$("back").onclick = back; $("fwd").onclick = fwd; $("up").onclick = up; $("refresh").onclick = refresh;

function renderAddr() {
  const bar = $("addr");
  bar.replaceChildren();
  const crumb = (text, path) => {
    const a = document.createElement("a");
    a.className = "crumb"; a.textContent = text;
    a.onclick = (e) => { e.stopPropagation(); go(path); };
    bar.appendChild(a);
  };
  crumb("/", "/");
  let acc = "";
  for (const part of S.path.split("/").filter(Boolean)) {
    acc += "/" + part;
    const sep = document.createElement("span");
    sep.className = "sep"; sep.textContent = "\u203a";
    bar.appendChild(sep);
    crumb(part, acc);
  }
}
$("addr").addEventListener("click", () => {
  const bar = $("addr");
  const inp = document.createElement("input");
  inp.value = S.path;
  bar.replaceChildren(inp);
  inp.focus(); inp.select();
  inp.onkeydown = async (e) => {
    if (e.key === "Enter") { const p = inp.value.trim(); if (!(await go(p.startsWith("/") ? p : "/" + p))) renderAddr(); }
    else if (e.key === "Escape") renderAddr();
  };
  inp.onblur = () => renderAddr();
});

/* ---------------- folder tree ---------------- */
function makeNode(path, label) {
  const wrap = document.createElement("div");
  wrap.className = "node";
  const row = document.createElement("div");
  row.className = "row"; row.dataset.path = path;
  const tg = document.createElement("span");
  tg.className = "tg"; tg.textContent = "\u25b8";
  row.append(tg, icon("folder"), document.createTextNode(label));
  const kids = document.createElement("div");
  kids.className = "kids"; kids.hidden = true;
  let loaded = false;
  async function expand() {
    if (!loaded) {
      loaded = true; tg.textContent = "\u2026";
      const r = await A(U("list", { path, dirs_only: "1" }));
      if (r.ok) {
        const items = (await r.json()).items.filter((x) => !x.name.startsWith(".")).sort((a, b) => a.name.localeCompare(b.name));
        for (const x of items) kids.appendChild(makeNode(join(path, x.name), x.name));
      } else { tg.textContent = "\u00b7"; return; }
    }
    kids.hidden = false;
    tg.textContent = kids.childElementCount ? "\u25be" : "";
  }
  tg.onclick = (e) => {
    e.stopPropagation();
    if (kids.hidden) expand(); else { kids.hidden = true; tg.textContent = "\u25b8"; }
  };
  row.onclick = () => go(path);
  wrap.append(row, kids);
  wrap.expand = expand;
  return wrap;
}
function buildTree() {
  const t = $("tree");
  t.replaceChildren();
  const lab = (text) => { const d = document.createElement("div"); d.className = "label"; d.textContent = text; t.appendChild(d); };
  lab("Places");
  for (const [name, path] of [["Home", S.home], ["Computer (/)", "/"], ["etc", "/etc"], ["var/log", "/var/log"],
                              ["srv", "/srv"], ["home", "/home"], ["tmp", "/tmp"]]) {
    const row = document.createElement("div");
    row.className = "node";
    const r = document.createElement("div");
    r.className = "row";
    r.append(icon("folder"), document.createTextNode(name));
    r.onclick = () => go(path);
    row.appendChild(r);
    t.appendChild(row);
  }
  {                                                    // 7.9.123
    const row = document.createElement("div"), r = document.createElement("div");
    row.className = "node"; r.className = "row";
    r.append(icon("folder"), document.createTextNode("Recycle bin"));
    r.onclick = () => $("binbtn").click();
    row.appendChild(r); t.appendChild(row);
  }
  lab("Folders");
  const root = makeNode("/", "/");
  t.appendChild(root);
  root.expand();
}
function markTree() {
  document.querySelectorAll("#tree .row").forEach((r) => r.classList.toggle("on", r.dataset.path === S.path));
}

/* ---------------- list ---------------- */
function render() {
  const q = $("filter").value.trim().toLowerCase();
  const rows = S.entries.filter((e) => (S.hidden || !e.name.startsWith(".")) && (!q || e.name.toLowerCase().includes(q)));
  const k = S.sort.k, dir = S.sort.asc ? 1 : -1;
  rows.sort((a, b) => {
    if (isDirEntry(a) !== isDirEntry(b)) return isDirEntry(a) ? -1 : 1;
    let r;
    if (k === "size") r = a.size - b.size;
    else if (k === "mtime") r = a.mtime - b.mtime;
    else if (k === "type") r = kindLabel(a).localeCompare(kindLabel(b)) || a.name.localeCompare(b.name);
    else r = a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: "base" });
    return r * dir;
  });
  S.view = rows;
  const body = $("rows");
  const frag = document.createDocumentFragment();
  rows.forEach((e, i) => {
    const tr = document.createElement("tr");
    tr.dataset.i = i;
    const nameTd = document.createElement("td");
    nameTd.appendChild(icon(kindOf(e)));
    nameTd.append(e.name + (e.type === "link" && e.target ? "  \u2192  " + e.target : ""));
    tr.appendChild(nameTd);
    for (const t of [fmtDate(e.mtime), kindLabel(e), isDirEntry(e) ? "" : fmtSize(e.size), e.mode, e.owner]) {
      const td = document.createElement("td");
      td.textContent = t;
      tr.appendChild(td);
    }
    frag.appendChild(tr);
  });
  body.replaceChildren(frag);
  $("empty").hidden = rows.length > 0;
  $("empty").textContent = S.entries.length ? "No items match the filter" : "This folder is empty";
  paintSel();
}
document.querySelectorAll("#list th[data-k]").forEach((th) => {
  th.onclick = () => {
    const k = th.dataset.k;
    S.sort = { k, asc: S.sort.k === k ? !S.sort.asc : true };
    render();
  };
});
$("filter").oninput = render;
$("chkhidden").onchange = () => { S.hidden = $("chkhidden").checked; render(); };

const selected = () => S.view.filter((e) => S.sel.has(e.name));
function paintSel() {
  const clipPaths = S.clip && S.clip.user === S.user && S.clip.mode === "cut" ? new Set(S.clip.paths) : new Set();
  document.querySelectorAll("#rows tr").forEach((tr) => {
    const e = S.view[+tr.dataset.i];
    tr.classList.toggle("sel", S.sel.has(e.name));
    tr.classList.toggle("cut", clipPaths.has(join(S.path, e.name)));
  });
  const sel = selected(), n = sel.length;
  const bytes = sel.filter((e) => !isDirEntry(e)).reduce((a, e) => a + e.size, 0);
  status(`${S.view.length} item${S.view.length === 1 ? "" : "s"}` +
         (n ? ` \u00b7 ${n} selected${bytes ? " (" + fmtSize(bytes) + ")" : ""}` : "") +
         (S.free !== null ? ` \u00b7 ${fmtSize(S.free)} free` : ""));
  const writable = true;
  $("bdownload").disabled = !(n === 1 && !isDirEntry(sel[0]) && sel[0].type === "file");
  $("bcut").disabled = !n; $("bcopy").disabled = !n;
  $("bpaste").disabled = !(S.clip && S.clip.user === S.user);
  $("brename").disabled = n !== 1; $("bdelete").disabled = !n; $("bprops").disabled = n > 1;
  $("bzip").disabled = !n;                                  // 7.9.119
  $("bcmp").disabled = !(n && n < 3 && sel.every((e) => e.type === "file"));      // 7.9.134
  $("bunzip").disabled = !(n === 1 && isArchive(sel[0]));
}

function clickRow(e, i) {
  const name = S.view[i].name;
  if (e.shiftKey && S.anchor >= 0) {
    const [a, b] = [Math.min(S.anchor, i), Math.max(S.anchor, i)];
    S.sel = new Set(S.view.slice(a, b + 1).map((x) => x.name));
  } else if (e.ctrlKey || e.metaKey) {
    if (S.sel.has(name)) S.sel.delete(name); else S.sel.add(name);
    S.anchor = i;
  } else { S.sel = new Set([name]); S.anchor = i; }
  paintSel();
}
$("rows").addEventListener("click", (e) => { const tr = e.target.closest("tr"); if (tr) clickRow(e, +tr.dataset.i); });
$("rows").addEventListener("dblclick", (e) => { const tr = e.target.closest("tr"); if (tr) openEntry(S.view[+tr.dataset.i]); });
$("main").addEventListener("click", (e) => { if (!e.target.closest("tr")) { S.sel.clear(); paintSel(); } });

function openEntry(e) {
  if (isDirEntry(e)) go(join(S.path, e.name));
  else if (e.type === "file") {
    if (TEXT_EXT.has(EXT(e.name)) || (!IMG_EXT.has(EXT(e.name)) && !ARC_EXT.has(EXT(e.name)) && e.size <= 262144)) openEditor(e.name);
    else download(e.name);
  }
}

/* ---------------- actions ---------------- */
/* Downloads (6.47.1). The page fetches the file itself, so a download manager that grabs browser downloads without the
   sign-in cookie (and without trusting the panel's certificate) is never involved:
   1. Chrome, Edge, Brave... on a computer: you pick where to save, and the file streams straight to disk, any size.
   2. Other browsers, up to BLOB_MAX: the page holds the file, then hands it to the browser.
   3. Bigger than that: a one-time link (one use, one minute, this file only, from this computer).
   "Copy download link" gives that link to paste into a download manager. Every download is in the audit log. */
const BLOB_MAX = 200 * 1024 * 1024;
const entryOf = (name) => S.entries.find((x) => x.name === name);
async function fsError(r) {
  const t = await errText(r);
  if (t.startsWith("sudo stopped working")) { loadAccounts(); status(""); alert(t); return; }
  if (r.status === 409 || t.startsWith("Not connected")) { showLogin(t); return; }
  status(""); alert(t);
}
function saveUrl(url, name) {
  const a = document.createElement("a");
  a.href = url; a.download = name; a.rel = "noopener";
  document.body.appendChild(a); a.click(); a.remove();
}
async function makeLink(path) {
  const r = await post("link", { path });
  if (!r.ok) { await fsError(r); return null; }
  return r.json();
}
async function download(name) {
  const path = join(S.path, name), e = entryOf(name), size = e ? e.size || 0 : 0;
  let handle = null;
  if (typeof window.showSaveFilePicker === "function") {
    try { handle = await window.showSaveFilePicker({ suggestedName: name }); }
    catch (err) { if (err && err.name === "AbortError") return; handle = null; }   // cancelled, or not allowed here: use the next way
  }
  if (handle) {
    status("Downloading " + name + "\u2026");
    const r = await A(U("download", { path }));
    if (!r.ok) { await fsError(r); return; }
    let w = null;
    try {
      w = await handle.createWritable();
      const total = +r.headers.get("Content-Length") || size;
      let got = 0, shown = 0;
      const count = new TransformStream({ transform(chunk, c) {
        got += chunk.byteLength;
        if (total && Date.now() - shown > 500) { shown = Date.now(); status("Downloading " + name + ": " + Math.floor(got * 100 / total) + "% of " + fmtSize(total)); }
        c.enqueue(chunk);
      } });
      await r.body.pipeThrough(count).pipeTo(w);
      status("Downloaded " + name + " (" + fmtSize(got) + ")");
    } catch (err) {
      try { if (w) await w.abort(); } catch (x) {}
      status(""); alert("The download of " + name + " stopped before it finished. Try again.");
    }
    return;
  }
  if (size <= BLOB_MAX) {
    status("Downloading " + name + "\u2026");
    const r = await A(U("download", { path }));
    if (!r.ok) { await fsError(r); return; }
    let blob;
    try { blob = await r.blob(); }
    catch (err) { status(""); alert("The download of " + name + " stopped before it finished. Try again."); return; }
    const url = URL.createObjectURL(blob);
    saveUrl(url, name);
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    status("Downloaded " + name + " (" + fmtSize(blob.size) + ")");
    return;
  }
  const l = await makeLink(path);
  if (!l) return;
  saveUrl(l.url, name);
  status("Downloading " + name + " with a one-time link");
}
async function copyLink(name) {
  const l = await makeLink(join(S.path, name));
  if (!l) return;
  const url = location.origin + l.url;
  try { await navigator.clipboard.writeText(url); status("Download link copied. It works once, within " + l.expires_in + " seconds, from this computer."); }
  catch (err) { prompt("Copy this download link. It works once, within " + l.expires_in + " seconds, from this computer:", url); }
}
async function newItem(kind) {
  const n = prompt(kind === "folder" ? "New folder name:" : "New file name:");
  if (!n) return;
  const r = await post(kind === "folder" ? "mkdir" : "newfile", { path: join(S.path, n) });
  if (await ok(r)) await refresh();
}
async function renameSel() {
  const [e] = selected();
  if (!e) return;
  const nn = prompt(`Rename "${e.name}" to:`, e.name);
  if (!nn || nn === e.name) return;
  const r = await post("rename", { path: join(S.path, e.name), new_name: nn });
  if (await ok(r)) await refresh();
}
/* 7.9.123: Delete asks: into the recycle bin (put back from Bin), or for good. */
let DEL = [];
function deleteSel() {
  const sel = selected();
  if (!sel.length) return;
  askDelete(sel.map((e) => join(S.path, e.name)), sel.length === 1 ? sel[0].name + (isDirEntry(sel[0]) ? " and everything in it" : "")
    : `${sel.length} items: ${sel.slice(0, 4).map((e) => e.name).join(", ")}${sel.length > 4 ? "\u2026" : ""}`, "");
}
function askDelete(paths, what, why) {                 // why: these can't go in the bin
  DEL = paths;
  const a = S.accounts.find((x) => x.user === S.user), root = !!(a && a.sudo);
  $("delwhat").textContent = what; $("delmsg").textContent = why;
  $("delnote").textContent = why ? "Deleting them for good can't be undone."
    : `The recycle bin keeps deleted items for 30 days, so they can be put back. They still use disk space until then.${root ? " With sudo on, this goes to root's bin, which needs sudo to open." : ""}`;
  $("delbin").hidden = !!why;
  $("deldlg").showModal();
  $(why ? "delcancel" : "delbin").focus();
}
function delBusy(on) { for (const id of ["delbin", "delgood", "delcancel"]) $(id).disabled = on; }
$("delcancel").onclick = () => $("deldlg").close();
$("delbin").onclick = async () => {
  delBusy(true);
  try {
    const r = await post("bin/put", { paths: DEL });
    if (!r.ok) { $("delmsg").textContent = await errText(r); return; }
    const d = await r.json();
    $("deldlg").close();
    await refresh();
    const base = (p) => p.split("/").pop();
    if (d.moved.length) {
      status(`Moved ${d.moved.length === 1 ? base(d.moved[0].path) : d.moved.length + " items"} to the recycle bin. `);
      const u = document.createElement("button");
      u.type = "button"; u.className = "undo"; u.textContent = "Undo";
      u.onclick = async () => { u.disabled = true; await putBack(d.moved.map((x) => ({ store: d.sudo ? "root" : "yours", bin: x.bin, name: x.name }))); };
      $("status").append(u);
    }
    const disk = d.failed.filter((x) => x.disk), other = d.failed.filter((x) => !x.disk);
    if (other.length) alert("Not moved:\n" + other.slice(0, 10).map((x) => `${base(x.path)}: ${x.why}`).join("\n"));
    if (disk.length) askDelete(disk.map((x) => x.path), disk.slice(0, 4).map((x) => base(x.path)).join(", ") + (disk.length > 4 ? "\u2026" : ""), disk[0].why + ".");
  } finally { delBusy(false); }
};
$("delgood").onclick = async () => {
  delBusy(true);
  try {
    const r = await post("delete", { paths: DEL });
    if (!r.ok) { $("delmsg").textContent = await errText(r); await refresh(); return; }
    $("deldlg").close();
    await refresh();
    status(`Deleted ${DEL.length === 1 ? DEL[0].split("/").pop() : DEL.length + " items"} for good.`);
  } finally { delBusy(false); }
};
async function putBack(items, rename) {                // out of the bin; true when all of them are back
  const r = await post("bin/restore", { items, rename: !!rename });
  if (!r.ok) { alert(await errText(r)); return false; }
  const d = await r.json();
  await refresh();
  if (d.restored.length) status(`Put back ${d.restored.length === 1 ? d.restored[0] : d.restored.length + " items"}.`);
  const there = d.failed.filter((x) => x.there);
  if (there.length && !rename && confirm(`${there.slice(0, 5).map((x) => x.why).join("\n")}\n\nPut ${there.length === 1 ? "it" : "them"} back beside that, with (restored) in the name?`)) {
    const names = new Set(there.map((x) => x.name));
    return putBack(items.filter((x) => names.has(x.name)), true);
  }
  const bad = d.failed.filter((x) => !x.there);
  if (bad.length) alert("Not put back:\n" + bad.map((x) => `${x.name}: ${x.why}`).join("\n"));
  return !d.failed.length;
}
let BINN = 0;
$("binbtn").onclick = () => { $("bindlg").showModal(); loadBin(); };
$("binclose").onclick = () => $("bindlg").close();
async function loadBin() {
  const n = ++BINN;
  $("binmsg").textContent = "Looking\u2026";
  const r = await A(U("bin"));
  if (n !== BINN) return;
  if (!r.ok) { $("binmsg").textContent = await errText(r); $("bintable").hidden = $("binempty").hidden = true; return; }
  const d = await r.json(), some = d.items.length;
  $("binmsg").textContent = (some ? `${d.count.toLocaleString()} item${d.count === 1 ? "" : "s"}, about ${fmtSize(d.bytes)}. ` : "The recycle bin is empty. ")
    + `What is deleted here is kept for ${d.days} days, then removed the next time the bin is opened.` + (d.count > some ? ` The newest ${some.toLocaleString()} are shown.` : "")
    + (d.expired ? ` ${d.expired.toLocaleString()} older than that ${d.expired === 1 ? "was" : "were"} removed now.` : "") + (d.sudo ? "" : " Turn on sudo to see what was deleted with sudo.");
  const frag = document.createDocumentFragment();
  for (const x of d.items) {
    const item = { store: x.store, bin: x.bin, name: x.name }, tr = el("tr"), nm = el("td"), act = el("td", undefined, "nw");
    const shown = x.path ? x.path.split("/").pop() : x.name;
    nm.append(icon(x.dir ? "folder" : kindOf({ name: shown, type: "file" })), shown);
    if (x.store === "root") nm.append(el("small", "deleted with sudo"));
    const btn = (label, fn) => { const b = el("button", label); b.type = "button"; b.setAttribute("aria-label", `${label}: ${shown}`); b.onclick = async () => { b.disabled = true; try { await fn(); } finally { b.disabled = false; } }; return b; };
    act.append(btn("Put back", async () => { await putBack([item]); await loadBin(); }), " ", btn("Delete for good", async () => {
      if (!confirm(`Delete ${shown} for good? This can't be undone.`)) return;
      await purgeBin({ items: [item] });
    }));
    tr.append(nm, el("td", x.path ? parentOf(x.path) : "not known"), el("td", x.when ? when(x.when) : "", "nw"), el("td", x.size == null || x.size < 0 ? "large" : fmtSize(x.size), "nw"),
      el("td", x.days == null ? "until emptied" : x.days === 1 ? "1 day" : `${x.days} days`, "nw"), act);
    frag.append(tr);
  }
  $("binrows").replaceChildren(frag);
  $("bintable").hidden = $("binempty").hidden = !some;
  $("binempty").onclick = async () => { if (confirm(`Delete all ${d.count.toLocaleString()} items in the recycle bin for good? This can't be undone.`)) await purgeBin({ all: true }); };
}
async function purgeBin(body) {
  $("binmsg").textContent = "Deleting\u2026";
  const r = await post("bin/purge", body);
  if (!r.ok) alert(await errText(r));
  else { const d = await r.json(); if (d.failed.length) alert("Not deleted:\n" + d.failed.slice(0, 10).map((x) => `${x.name}: ${x.why}`).join("\n")); }
  await loadBin();
}
function clipSet(mode) {
  const sel = selected();
  if (!sel.length) return;
  S.clip = { user: S.user, mode, paths: sel.map((e) => join(S.path, e.name)) };
  paintSel();
  status(`${sel.length} item${sel.length === 1 ? "" : "s"} ${mode === "cut" ? "cut" : "copied"}`);
}
async function paste() {
  if (!S.clip || S.clip.user !== S.user) return;
  const op = S.clip.mode === "cut" ? "move" : "copy";
  status(op === "move" ? "Moving\u2026" : "Copying\u2026");
  const r = await post(op, { paths: S.clip.paths, dest: S.path, auto_rename: op === "copy" });
  if ((await ok(r)) && op === "move") S.clip = null;
  await refresh();
}

/* upload */
function uploadOne(file, overwrite) {
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", U("upload", { path: join(S.path, file.name), overwrite: overwrite ? "true" : "false" }));
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) status(`Uploading ${file.name}: ${Math.round(100 * e.loaded / e.total)}%`);
    };
    xhr.onload = () => resolve({ status: xhr.status, body: xhr.responseText });
    xhr.onerror = () => resolve({ status: 0, body: "" });
    xhr.send(file);
  });
}
function detailOf(res) {
  try { const j = JSON.parse(res.body); if (typeof j.detail === "string") return j.detail; } catch (e) {}
  if (res.status === 413) return "file too large (check the nginx upload limit)";
  if (res.status === 0) return "network error (a folder can't be uploaded)";
  return "HTTP " + res.status;
}
async function uploadFiles(files) {
  for (const f of files) {
    let res = await uploadOne(f, false);
    if (res.status === 409 && /already exists/.test(detailOf(res))) {
      if (!confirm(`"${f.name}" already exists. Replace it?`)) continue;
      res = await uploadOne(f, true);
    }
    if (res.status === 401) { location.href = "/login.html"; return; }
    if (res.status === 409 && detailOf(res).startsWith("Not connected")) { showLogin(detailOf(res)); return; }
    if (res.status !== 200) alert(`Upload of "${f.name}" failed: ` + detailOf(res));
  }
  await refresh();
}
$("bupload").onclick = () => $("picker").click();
$("picker").onchange = async () => { const f = Array.from($("picker").files); $("picker").value = ""; await uploadFiles(f); };
const main = $("main");
main.addEventListener("dragover", (e) => { if (e.dataTransfer && Array.from(e.dataTransfer.types).includes("Files")) { e.preventDefault(); main.classList.add("drag"); } });
main.addEventListener("dragleave", () => main.classList.remove("drag"));
main.addEventListener("drop", (e) => {
  main.classList.remove("drag");
  if (e.dataTransfer && e.dataTransfer.files.length) { e.preventDefault(); uploadFiles(Array.from(e.dataTransfer.files)); }
});

/* editor: the code editor from editor.js, in a dialog */
let ED = null;                                             // made the first time a file is opened
function editor() {
  if (!ED) {
    ED = CodeEditor.attach($("ehost"), {
      onSave: () => saveEditor(),
      onChange: (ed) => { $("edirty").hidden = !ed.dirty; },
    });
  }
  return ED;
}
async function openEditor(name) {
  const path = join(S.path, name);
  const r = await A(U("read", { path }));
  if (!r.ok) {
    const t = await errText(r);
    if (t.startsWith("Not connected")) { showLogin(t); return; }
    if (r.status === 415 || r.status === 413) { if (confirm(t + "\n\nDownload it instead?")) download(name); return; }
    alert(t); return;
  }
  const d = await r.json();
  S.editing = { path, version: d.version };
  $("etitle").textContent = path;
  $("emsg").textContent = "";
  $("echeck").hidden = true;
  $("ereload").hidden = true; offerReload(null);
  // 7.9.112: with sudo, what saving does: keeps a copy of the old version, and checks it first
  const safe = [];
  if (d.check) safe.push(`Checked with ${d.check} when you save` + (d.check_when === "post" ? " (the old text is put back if it fails)" : ""));
  if (d.backup) safe.push(`a copy of the old version is kept in ${d.backups}`);
  $("esafe").textContent = safe.length ? safe.join("; ").replace(/^a/, "A") + "." : "";
  $("ehistbtn").hidden = !d.backup;                     // 7.9.113
  showHistory(false);
  $("edirty").hidden = true;
  openDialog();
  const ed = editor();                                     // attached while the dialog is open, so sizes are real
  ed.setText(d.text, path);                                // the whole path, so /etc/nginx/... is recognised
  ed.focus();
  openDialog();                                            // again: putting the text in must not leave it behind the page
}
/* Open the dialog on top of everything. A dialog that is open but no longer modal has lost the browser's
   top layer, and then it sits in the page instead of over it, so it is closed and opened again. The scroll
   position is put back because focusing inside a dialog in that state scrolls the page to it. */
function openDialog() {
  const d = $("editor"), y = scrollY, x = scrollX;
  if (d.open && !(d.matches && d.matches(":modal"))) d.close();
  if (!d.open) { try { d.showModal(); } catch (e) { d.show(); } }
  if (scrollY !== y || scrollX !== x) scrollTo(x, y);
}
async function saveEditor(force) {
  const e = S.editing;
  if (!e || !ED) return;
  $("emsg").textContent = "Saving\u2026";
  $("echeck").hidden = true;
  const r = await A(U("write"), { method: "PUT", headers: JSON_H,
    body: JSON.stringify({ path: e.path, text: ED.getText(), version: e.version, force: force === true }) });
  if (r.status === 422) {                                  // 7.9.112: its check found a problem: not saved
    let j = {};
    try { j = (await r.clone().json()).detail || {}; } catch (x) {}
    if (j && j.check) {
      if (j.version) e.version = j.version;
      $("emsg").textContent = "Not saved";
      $("echeckhead").textContent = j.message;
      $("echeckout").textContent = j.output || "(it said nothing more)";
      $("echeckhint").textContent = j.force ? "Fix the text and save again. Save anyway only if you are sure: the service may not start with it." :
        "Fix the text and save again. A sudoers file is never saved unchecked, because a mistake there can take away sudo.";
      $("eforce").hidden = !j.force;
      $("echeck").hidden = false;
      return;
    }
  }
  if (!r.ok) { $("emsg").textContent = await errText(r); return; }
  const d = await r.json();
  e.version = d.version;
  ED.markSaved();
  $("edirty").hidden = true;
  $("emsg").textContent = "Saved " + new Date().toLocaleTimeString() + (d.checked ? `, checked with ${d.checked}` : "") +
    (d.backup ? `. The old version is in ${d.backup}` : "") + (d.note ? ". " + d.note : "");
  offerReload(d.reload);
  refresh();
}

/* 7.9.116: after a checked save of a service's settings, make the service use them: checked once more, reloaded (never
   restarted), then watched for a few seconds; its last log lines if it did not stay up. */
function offerReload(r) {
  const b = $("erbtn");
  b.hidden = !r;
  if (!r) return;
  b.textContent = r.what === "daemon-reload" ? "Tell systemd (daemon-reload)" : `Reload ${r.name} now`;
  b.disabled = false;
}
$("erbtn").onclick = async () => {
  const e = S.editing, b = $("erbtn");
  if (!e) return;
  b.disabled = true; const label = b.textContent; b.textContent = "Reloading\u2026";
  $("ereload").hidden = true; $("echeck").hidden = true;
  try {
    const r = await A(U("reload"), { method: "POST", headers: JSON_H, body: JSON.stringify({ path: e.path }) });
    let d;
    if (r.status === 422) {
      const j = ((await r.json()) || {}).detail || {};
      d = { ok: false, message: j.message || "Not reloaded", log: j.output || "" };
    } else if (!r.ok) d = { ok: false, message: await errText(r), log: "" };
    else d = await r.json();
    $("erhead").textContent = d.message;
    $("erlog").textContent = d.log || ""; $("erlog").hidden = !d.log;
    $("ereload").classList.toggle("bad", !d.ok);
    $("ereload").hidden = false;
    b.hidden = d.ok;
  } finally { b.disabled = false; b.textContent = label; }
};
$("erclose").onclick = () => { $("ereload").hidden = true; editor().focus(); };
/* 7.9.113: earlier versions. The copies kept before saves with sudo, each compared with the file as it is now; Restore
   puts one in the editor and saves it, so it is checked like any save and the version it replaces is kept too. */
let HIST = { id: "", text: "" };
function showHistory(on) {
  $("ehist").hidden = !on;
  $("ehost").hidden = on;
  $("ehistbtn").classList.toggle("on", on);
  if (!on) HIST = { id: "", text: "" };
}
function when(t) { return new Date(t * 1000).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }); }
let HCOPIES = [];
async function openHistory() {
  const e = S.editing;
  if (!e) return;
  showHistory(true);
  $("ehrestore").hidden = true;
  $("ehlist").replaceChildren(); $("ehdiff").replaceChildren(el("div", "Loading\u2026", "empty"));
  $("ehsub").textContent = "";
  const r = await A(U("history", { path: e.path }));
  if (!r.ok) { $("ehdiff").replaceChildren(el("div", await errText(r), "empty")); return; }
  const h = await r.json();
  HCOPIES = h.copies;
  $("ehsub").textContent = `the last ${h.keep} saves are kept, in ${h.yours} (yours)` + (h.sudo ? ` and ${h.system} (saves with sudo)` : "; turn on sudo to see versions saved with sudo too");
  if (!h.copies.length) { $("ehdiff").replaceChildren(el("div", "No earlier version is kept yet. One is kept each time this file is saved here.", "empty")); return; }
  for (const cp of h.copies) {
    const li = el("li"), b = el("button");
    b.type = "button"; b.append(document.createTextNode(when(cp.when)), el("small", fmtSize(cp.size) + (cp.where === "system" ? " \u00b7 saved with sudo" : "")));
    b.onclick = () => { for (const x of $("ehlist").querySelectorAll("button")) x.classList.toggle("on", x === b); showDiff(cp, ""); };
    li.append(b); $("ehlist").append(li);
  }
  $("ehlist").querySelector("button").click();
}
async function showDiff(cp, against) {
  const e = S.editing;
  HIST = { id: cp.id, text: "" };
  $("ehrestore").hidden = true;
  $("ehdiff").replaceChildren(el("div", "Comparing\u2026", "empty"));
  const r = await A(U("history/diff", against ? { path: e.path, id: cp.id, against } : { path: e.path, id: cp.id }));
  if (HIST.id !== cp.id) return;
  if (!r.ok) { $("ehdiff").replaceChildren(el("div", await errText(r), "empty")); return; }
  const d = await r.json();
  $("ehrestore").hidden = d.same && !against;
  // 7.9.120: compare with the file now, or with another kept version
  const pick = el("select"); pick.setAttribute("aria-label", "Compare with");
  const o0 = el("option", "the file now"); o0.value = ""; pick.append(o0);
  for (const x of HCOPIES) if (x.id !== cp.id) { const o = el("option", when(x.when)); o.value = x.id; pick.append(o); }
  pick.value = against;
  pick.onchange = () => showDiff(cp, pick.value);
  const other = against ? when(HCOPIES.find((x) => x.id === against).when) : "Now";
  const bar = el("div", undefined, "ehcmp"); bar.append("Compare with ", pick);
  if (d.same) { $("ehdiff").replaceChildren(bar, el("div", against ? "These two versions are the same." : "This version is the same as the file now.", "empty")); return; }
  const t = el("table"), head = el("tr"), cols = el("colgroup");
  for (const w of ["3.4em", "", "3.4em", ""]) { const c = el("col"); if (w) c.style.width = w; cols.append(c); }
  t.append(cols);
  head.append(el("th", ""), el("th", `${when(cp.when)} (${d.removed} line${d.removed === 1 ? "" : "s"} not in the other)`), el("th", ""), el("th", `${other} (${d.added} line${d.added === 1 ? "" : "s"} not in this version)`));
  const thead = el("thead"); thead.append(head); t.append(thead);
  const body = el("tbody");
  d.hunks.forEach((rows, i) => {
    if (i > 0 || (rows[0] && (rows[0].an || rows[0].bn) > 1)) { const g = el("tr", undefined, "gap"); const td = el("td", "\u22ef"); td.colSpan = 4; g.append(td); body.append(g); }
    for (const x of rows) {
      const tr = el("tr", undefined, x.op);
      tr.append(el("td", x.an == null ? "" : String(x.an), "n"), el("td", x.a == null ? "" : x.a, "a"), el("td", x.bn == null ? "" : String(x.bn), "n"), el("td", x.b == null ? "" : x.b, "b"));
      body.append(tr);
    }
  });
  t.append(body);
  $("ehdiff").replaceChildren(bar, t);
}
$("ehistbtn").onclick = () => ($("ehist").hidden ? openHistory() : (showHistory(false), editor().focus()));
$("ehback").onclick = () => { showHistory(false); editor().focus(); };
$("ehrestore").onclick = async () => {
  const e = S.editing, id = HIST.id;
  if (!e || !id) return;
  if (ED && ED.dirty && !confirm("The editor has changes that are not saved. Restoring replaces them. Go on?")) return;
  if (!confirm("Put this version back? It is saved and checked like any save, and the version it replaces is kept too.")) return;
  const r = await A(U("history/copy", { path: e.path, id }));
  if (!r.ok) { alert(await errText(r)); return; }
  const c = await r.json();
  showHistory(false);
  editor().setText(c.text, e.path);
  $("edirty").hidden = false;
  await saveEditor();
};

function closeEditor() {
  if (ED && ED.dirty && !confirm("This file has changes that are not saved. Close it anyway?")) return;
  $("editor").close();
}
$("esave").onclick = () => saveEditor();
$("eforce").onclick = () => { if (confirm("Save this text although its check found a problem? The service may not start or reload with it.")) saveEditor(true); };
$("echeckclose").onclick = () => { $("echeck").hidden = true; editor().focus(); };
$("eclose").onclick = closeEditor;
$("efind").onclick = () => editor().find(false);
$("ebig").onclick = () => { $("editor").classList.toggle("big"); editor().focus(); };
$("editor").addEventListener("cancel", (e) => { e.preventDefault(); closeEditor(); });   // Esc
addEventListener("beforeunload", (e) => {
  if (ED && ED.dirty && $("editor").open) { e.preventDefault(); e.returnValue = ""; }
});

/* properties */
async function props(name) {
  const path = name ? join(S.path, name) : S.path;
  const r = await A(U("info", { path }));
  if (!(await ok(r))) return;
  const d = await r.json();
  $("ptitle").textContent = d.name;
  const body = $("pbody");
  body.replaceChildren();
  const row = (k, v) => {
    const tr = document.createElement("tr");
    const a = document.createElement("td"); a.textContent = k;
    const b = document.createElement("td");
    if (v instanceof Node) b.appendChild(v); else b.textContent = v;
    tr.append(a, b); body.appendChild(tr);
    return b;
  };
  row("Location", d.path);
  row("Type", d.type === "dir" ? "Folder" : d.type === "link" ? "Link" : d.type === "file" ? "File" : "Special file");
  if (d.target) row("Points to", d.target);
  const sizeCell = row("Size", d.type === "dir" ? "" : fmtSize(d.size) + "  (" + d.size.toLocaleString() + " bytes)");
  if (d.type === "dir") {
    const b = document.createElement("button");
    b.textContent = "Calculate size";
    b.onclick = async () => {
      b.disabled = true; b.textContent = "Calculating\u2026";
      const rr = await A(U("info", { path, size: "true" }));
      if (rr.ok) { const dd = await rr.json(); sizeCell.textContent = dd.dir_size !== undefined ? fmtSize(dd.dir_size) : "unknown"; }
    };
    sizeCell.appendChild(b);
  }
  row("Modified", fmtDate(d.mtime));
  ownerRows(d, path, row);
  $("pdlg").showModal();
}
$("pclose").onclick = () => $("pdlg").close();

/* 7.9.111: owner, group and permissions, for one item or a folder and everything in it (with a preview first) */
const OWNERS = {};                                   // per account: {users, groups, sudo}
function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
function pickList(id, names) {
  let dl = $(id);
  if (!dl) { dl = el("datalist"); dl.id = id; document.body.append(dl); }
  dl.replaceChildren(...names.map((n) => { const o = el("option"); o.value = n; return o; }));
}
async function previewText(path) {
  const r = await A(U("ownership", { path }));
  if (!r.ok) return { text: await errText(r), n: 0 };
  const p = await r.json();
  const n = p.folders + p.files + p.links + p.other;
  const parts = [`${p.files.toLocaleString()} file${p.files === 1 ? "" : "s"}`, `${p.folders.toLocaleString()} folder${p.folders === 1 ? "" : "s"}`];
  if (p.links) parts.push(`${p.links.toLocaleString()} link${p.links === 1 ? "" : "s"}`);
  const now = p.owners.map((o) => `${o.count.toLocaleString()} ${o.owner}:${o.group}`).join(", ") + (p.owners_more ? `, and ${p.owners_more} more owners` : "");
  return { n, more: p.more, system: p.system,
    text: `${p.more ? "More than " : ""}${n.toLocaleString()} items (${parts.join(", ")}, counting the folder itself). Now: ${now}.` };
}
function ownerRows(d, path, row) {
  const isDir = d.type === "dir";
  // owner and group
  const cell = row("Owner", "");
  const ou = el("input"); ou.value = d.owner; ou.size = 12; ou.setAttribute("list", "fsusers"); ou.setAttribute("aria-label", "Owner"); ou.autocomplete = "off"; ou.style.width = "9em";
  const og = el("input"); og.value = d.group; og.size = 12; og.setAttribute("list", "fsgroups"); og.setAttribute("aria-label", "Group"); og.autocomplete = "off"; og.style.width = "9em";
  const ob = el("button", "Change owner");
  const orec = el("label", undefined, "prec"); const orecBox = el("input"); orecBox.type = "checkbox"; orec.append(orecBox, " And everything inside");
  const onote = el("div", "", "muted pnote");
  cell.append(ou, " : ", og, " ", ob);
  if (isDir) cell.append(el("br"), orec);
  cell.append(onote);
  (async () => {
    if (!OWNERS[S.user]) {
      const r = await A(U("owners"));
      if (r.ok) OWNERS[S.user] = await r.json();
    }
    const o = OWNERS[S.user];
    if (!o) return;
    pickList("fsusers", o.users.map((x) => x.name)); pickList("fsgroups", o.groups.map((x) => x.name));
    const a = S.accounts.find((x) => x.user === S.user);
    if (!(a && a.sudo)) onote.textContent = "Giving a file to another account needs sudo. Without it you can change the group to one of yours.";
  })();
  orecBox.onchange = async () => {
    if (!orecBox.checked) { onote.textContent = ""; return; }
    onote.textContent = "Counting what is inside\u2026";
    const p = await previewText(path);
    onote.textContent = p.system ? "This is a system folder: its whole content is not changed here. Choose a folder inside it." : p.text + " Links are changed themselves, never what they point to.";
  };
  ob.onclick = async () => {
    const owner = ou.value.trim() === d.owner ? "" : ou.value.trim(), group = og.value.trim() === d.group ? "" : og.value.trim();
    if (!owner && !group) { alert("Choose a new owner or group first."); return; }
    const to = (owner || d.owner) + ":" + (group || d.group);
    if (orecBox.checked) {
      const p = await previewText(path);
      if (!confirm(`Give ${d.name} and everything inside to ${to}?\n\n${p.text}`)) return;
    }
    ob.disabled = true; ob.textContent = orecBox.checked ? "Changing\u2026" : "Change owner";
    try {
      const rr = await post("chown", { path, owner, group, recursive: orecBox.checked });
      if (await ok(rr)) { ob.textContent = "Changed"; d.owner = owner || d.owner; d.group = group || d.group; refresh(); }
      else ob.textContent = "Change owner";
    } finally { ob.disabled = false; }
  };
  // permissions
  const permCell = row("Permissions", "");
  const inp = el("input"); inp.value = d.mode_octal; inp.size = 5; inp.maxLength = 4; inp.setAttribute("aria-label", isDir ? "Folder permissions" : "Permissions"); inp.style.width = "5.5em";
  const apply = el("button", "Apply");
  const prec = el("label", undefined, "prec"); const precBox = el("input"); precBox.type = "checkbox"; prec.append(precBox, " And everything inside: folders get this, files get ");
  const fin = el("input"); fin.value = "644"; fin.size = 5; fin.maxLength = 4; fin.disabled = true; fin.setAttribute("aria-label", "Permissions of the files inside"); fin.style.width = "5em";
  prec.append(fin);
  const pnote = el("div", "", "muted pnote");
  permCell.append(inp, " ", document.createTextNode(d.mode + "  "), apply);
  if (isDir) permCell.append(el("br"), prec);
  permCell.append(pnote);
  precBox.onchange = async () => {
    fin.disabled = !precBox.checked;
    if (!precBox.checked) { pnote.textContent = ""; return; }
    pnote.textContent = "Counting what is inside\u2026";
    const p = await previewText(path);
    pnote.textContent = p.system ? "This is a system folder: its whole content is not changed here. Choose a folder inside it." : p.text + " Links are left alone.";
  };
  apply.onclick = async () => {
    if (!/^[0-7]{3,4}$/.test(inp.value) || (precBox.checked && !/^[0-7]{3,4}$/.test(fin.value))) { alert("Use octal digits, for example 644 or 755"); return; }
    if (precBox.checked) {
      const p = await previewText(path);
      if (!confirm(`Set folders in ${d.name} to ${inp.value} and files to ${fin.value}?\n\n${p.text}`)) return;
    }
    apply.disabled = true;
    try {
      const rr = await post("chmod", precBox.checked ? { path, mode: inp.value, recursive: true, file_mode: fin.value } : { path, mode: inp.value });
      if (await ok(rr)) { apply.textContent = "Applied"; refresh(); }
    } finally { apply.disabled = false; }
  };
}

/* toolbar */
$("bfolder").onclick = () => newItem("folder");
$("bfile").onclick = () => newItem("file");
$("bdownload").onclick = () => { const [e] = selected(); if (e) download(e.name); };
$("bcut").onclick = () => clipSet("cut");
$("bcopy").onclick = () => clipSet("copy");
$("bpaste").onclick = paste;
$("brename").onclick = renameSel;
$("bdelete").onclick = deleteSel;

/* ---------------- 7.9.134: compare two files ---------------- */
// Arrows mark the changes to copy; nothing is written before Save, so a file is saved (and its old version kept) once.
let CMPPICK = null, CP = null;                         // the file picked to compare with the next one; the comparison shown
const cmpReady = (name) => !!CMPPICK && CMPPICK.user === S.user && CMPPICK.path !== join(S.path, name);
function compareSel() {
  const sel = selected();
  if (sel.length === 2) { openCompare(join(S.path, sel[0].name), join(S.path, sel[1].name)); return; }
  if (sel.length !== 1) return;
  const p = join(S.path, sel[0].name);
  if (cmpReady(sel[0].name)) { const a = CMPPICK.path; CMPPICK = null; openCompare(a, p); return; }
  CMPPICK = { user: S.user, path: p };
  status(`${sel[0].name} is picked. Now select the other file, in any folder, and press Compare.`);
}
$("bcmp").onclick = compareSel;
const cmpPost = (op, body) => A(U("compare" + op), { method: "POST", headers: JSON_H, body: JSON.stringify(body) });
function cmpSay(t, bad) { $("cmpmsg").textContent = t; $("cmpmsg").className = "fmsg " + (bad ? "crit" : "muted"); }
function openCompare(a, b) {
  CP = { a, b, d: null, to: new Map(), undo: [], busy: false };
  $("cmpspace").checked = false; $("cmpview").replaceChildren(); $("cmpundo").hidden = true; cmpSay("");
  $("cmpdlg").showModal(); loadCompare();
}
async function loadCompare() {
  const me = CP, top = $("cmpview").scrollTop;
  me.to.clear(); $("cmpout").hidden = true; $("cmpinfo").textContent = "Comparing\u2026"; cmpCount();
  const r = await cmpPost("", { a: me.a, b: me.b, space: $("cmpspace").checked });
  if (CP !== me) return;
  if (!r.ok) { me.d = null; $("cmpview").replaceChildren(el("div", await errText(r), "empty")); $("cmpinfo").textContent = ""; cmpCount(); return; }
  me.d = await r.json();
  drawCompare(); $("cmpview").scrollTop = top;
}
const nch = (n) => `${n.toLocaleString()} change${n === 1 ? "" : "s"}`;
function cmpNotes(d) {
  const nl = (x) => (x.crlf ? "Windows (CRLF)" : "Linux (LF)"), out = [];
  if (d.a.lines && d.b.lines && d.a.crlf !== d.b.crlf) out.push(`Line endings differ: ${nl(d.a)} on the left, ${nl(d.b)} on the right. Copied lines get those of the file they go to.`);
  if (d.a.ended !== d.b.ended) out.push(`The ${d.a.ended ? "right" : "left"} file has no line break at its end.`);
  return out;
}
function edges(a, b) {                                  // where two lines start and stop being different
  let i = 0, j = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  while (j < a.length - i && j < b.length - i && a[a.length - 1 - j] === b[b.length - 1 - j]) j++;
  return [i, j];
}
function cmpCell(cls, text, edge) {
  const td = el("td", undefined, cls);
  if (text == null) return td;
  if (!edge || (!edge[0] && !edge[1])) { td.append(text); return td; }
  td.append(text.slice(0, edge[0]), el("mark", text.slice(edge[0], text.length - edge[1])), text.slice(text.length - edge[1]));
  return td;
}
function drawCompare() {
  const d = CP.d, notes = cmpNotes(d);
  $("cmpinfo").textContent = d.same ? "" : [d.count ? `${nch(d.count)}: ${d.only_a.toLocaleString()} line${d.only_a === 1 ? "" : "s"} only on the left, ${d.only_b.toLocaleString()} only on the right.` : "", ...notes].filter(Boolean).join(" ");
  cmpCount();
  if (!d.count) {
    $("cmpview").replaceChildren(el("div", d.same ? "The two files are the same." : $("cmpspace").checked ? "The text is the same apart from spaces, line endings or the last line break." : "The text is the same. Only the line endings or the last line break differ.", "empty"));
    return;
  }
  const t = el("table"), cols = el("colgroup"), h = el("tr"), thead = el("thead"), body = el("tbody");
  for (const w of ["3.6em", "", "5.4em", "3.6em", ""]) { const c = el("col"); if (w) c.style.width = w; cols.append(c); }
  h.append(el("th", ""), el("th", d.a.path), el("th", ""), el("th", ""), el("th", d.b.path)); thead.append(h);
  let before = -1;
  d.groups.forEach((rows, gi) => {
    const r0 = rows[0];
    if (gi || (r0.an || r0.bn) > 1) { const g = el("tr", undefined, "gap"), td = el("td", "\u22ef"); td.colSpan = 5; g.append(td); body.append(g); }
    for (const x of rows) {
      const first = x.n !== null && x.n !== before, to = x.n === null ? undefined : CP.to.get(x.n), tr = el("tr", undefined, x.op + (first ? " first" : "")), m = el("td", undefined, "m");
      const edge = x.op === "chg" && !to ? edges(x.a, x.b) : null;
      let A1 = cmpCell("a", x.a, edge && [...edge]), B1 = cmpCell("b", x.b, edge && [...edge]);
      if (to === "b") B1 = x.a == null ? cmpCell("b goes", x.b) : cmpCell("b into", x.a);      // as it will be
      if (to === "a") A1 = x.b == null ? cmpCell("a goes", x.a) : cmpCell("a into", x.b);
      if (first) {
        for (const [dir, label, where] of [["a", "\u2190", "left"], ["b", "\u2192", "right"]]) {
          const b = el("button", label, to === dir ? "on" : ""); b.type = "button"; b.dataset.n = x.n; b.dataset.dir = dir;
          b.title = to === dir ? "Do not copy this change" : `Copy this change to the ${where}`; b.setAttribute("aria-label", b.title); b.setAttribute("aria-pressed", String(to === dir)); m.append(b);
        }
        before = x.n;
      }
      tr.append(el("td", x.an == null ? "" : String(x.an), "n"), A1, m, el("td", x.bn == null ? "" : String(x.bn), "n"), B1); body.append(tr);
    }
  });
  t.append(cols, thead, body);
  $("cmpview").replaceChildren(t);
  if (d.shown < d.count) $("cmpview").append(el("div", `The first ${nch(d.shown)} are shown. Copy all takes the other ${(d.count - d.shown).toLocaleString()} too.`, "empty"));
}
$("cmpview").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b || CP.busy) return;
  const n = +b.dataset.n, dir = b.dataset.dir, top = $("cmpview").scrollTop;
  if (CP.to.get(n) === dir) CP.to.delete(n); else CP.to.set(n, dir);
  drawCompare(); $("cmpview").scrollTop = top; $("cmpview").querySelector(`button[data-n="${n}"][data-dir="${dir}"]`)?.focus({ preventScroll: true });
});
const cmpTo = (dir) => [...CP.to].filter(([, x]) => x === dir).map(([n]) => n);
function cmpCount() {
  const has = CP.d && CP.d.count && !CP.busy, a = cmpTo("a").length, b = cmpTo("b").length, nm = (p) => p.split("/").pop();
  $("cmpallb").disabled = $("cmpalla").disabled = !has; $("cmpnone").disabled = !has || !(a + b);
  $("cmpsave").disabled = !has || !(a + b); $("cmpswap").disabled = $("cmpagain").disabled = $("cmpspace").disabled = $("cmpundo").disabled = CP.busy;
  $("cmpsave").textContent = !(a + b) ? "Save" : a && b ? "Save both files" : `Save ${nch(a + b)} to ${nm(a ? CP.a : CP.b)}`;
}
function cmpAll(dir) { CP.to.clear(); if (dir) for (let n = 0; n < CP.d.count; n++) CP.to.set(n, dir); const top = $("cmpview").scrollTop; drawCompare(); $("cmpview").scrollTop = top; }
$("cmpallb").onclick = () => cmpAll("b"); $("cmpalla").onclick = () => cmpAll("a"); $("cmpnone").onclick = () => cmpAll("");
const cmpLose = () => !CP.to.size || confirm("The changes marked to copy are not saved yet. Go on without them?");
$("cmpagain").onclick = () => { if (cmpLose()) { cmpSay(""); loadCompare(); } };
$("cmpspace").onchange = () => { if (cmpLose()) loadCompare(); else $("cmpspace").checked = !$("cmpspace").checked; };
$("cmpswap").onclick = () => { if (!cmpLose()) return; [CP.a, CP.b] = [CP.b, CP.a]; $("cmpview").scrollTop = 0; loadCompare(); };
$("cmpclose").onclick = () => { if (!CP.busy && cmpLose()) $("cmpdlg").close(); };
$("cmpdlg").addEventListener("cancel", (e) => { if (CP.busy || !cmpLose()) e.preventDefault(); });
function cmpReload(ok) {                                // a service whose checked settings changed can be reloaded here
  for (const [name, path] of new Map(ok.filter((x) => x.reload).map((x) => [x.reload.name, x.path]))) {
    const b = el("button", `Reload ${name}`); b.type = "button";
    b.onclick = async () => {
      b.disabled = true;
      const r = await A(U("reload"), { method: "POST", headers: JSON_H, body: JSON.stringify({ path }) });
      b.replaceWith(el("span", r.ok ? (await r.json()).message : await errText(r)));
    };
    $("cmpmsg").append(" ", b);
  }
}
async function cmpWrite(send, done) {
  const me = CP;
  me.busy = true; cmpCount(); cmpSay("Saving\u2026"); $("cmpout").hidden = true;
  let res = null;
  try {
    const r = await send();
    if (!r.ok) cmpSay(await errText(r), true); else res = (await r.json()).results;
  } catch (e) { cmpSay("The panel could not be reached. Press Refresh to see how the files are now.", true); }
  me.busy = false;
  if (!res) { cmpCount(); return null; }
  const ok = res.filter((x) => x.ok), bad = res.filter((x) => !x.ok), nm = (x) => x.path.split("/").pop();
  if (ok.length) { await loadCompare(); refresh(); } else cmpCount();
  cmpSay([ok.length ? `${done} ${ok.map(nm).join(" and ")}.` : "", ...bad.map((x) => `${nm(x)} was not changed: ${x.why}`), ...ok.map((x) => x.note)].filter(Boolean).join(" "), !!bad.length);
  const out = bad.map((x) => x.output).filter(Boolean)[0];
  $("cmpout").textContent = out || ""; $("cmpout").hidden = !out;
  cmpReload(ok);
  return res;
}
async function cmpSave(force) {
  const d = CP.d, body = { a: CP.a, b: CP.b, space: $("cmpspace").checked, version_a: d.a.version, version_b: d.b.version, to_a: cmpTo("a"), to_b: cmpTo("b"), force };
  const res = await cmpWrite(() => cmpPost("/save", body), "The old version is kept. Saved");
  if (!res) return;
  const ok = res.filter((x) => x.ok);
  if (ok.length) { CP.undo = ok.map((x) => ({ path: x.path, version: x.version, id: x.id })); $("cmpundo").hidden = false; }
  else if (res.some((x) => x.force)) {
    const b = el("button", "Save anyway", "danger"); b.type = "button";
    b.onclick = () => { if (confirm("Save although the check found a problem? The service may not start with it.")) cmpSave(true); };
    $("cmpmsg").append(" ", b);
  }
}
$("cmpsave").onclick = () => cmpSave(false);
$("cmpundo").onclick = async () => {
  if (!cmpLose()) return;
  const res = await cmpWrite(() => repPost("/undo", { files: CP.undo }), "Put back");
  if (res && res.some((x) => x.ok)) { CP.undo = []; $("cmpundo").hidden = true; }
};

/* ---------------- 7.9.132: share a file by link ---------------- */
let SHP = "";                                          // the file the open window would share
async function openShare() {
  const sel = selected(), f = sel.length === 1 && sel[0].type === "file" ? sel[0] : null;
  SHP = f ? join(S.path, f.name) : "";
  $("shform").hidden = !f; $("shname").textContent = f ? f.name : ""; $("shpw").value = ""; $("shnew").hidden = true; $("shurl").value = "";
  $("shmsg").textContent = f ? "" : "To share a file, select one first.";
  $("shtell").checked = false; $("shch").textContent = "";
  $("shdlg").showModal(); const ch = await listShares();
  if (ch) { $("shtell").checked = ch.length > 0; $("shch").textContent = ch.length ? `(by ${ch.map((c) => ({ telegram: "Telegram", whatsapp: "WhatsApp" })[c] || c).join(" and ")})` : "(no email or chat is set up yet: do that on the Alerts page)"; }
}
$("bshare").onclick = openShare;
$("shclose").onclick = () => $("shdlg").close();
$("shdlg").addEventListener("close", () => { $("shurl").value = ""; $("shpw").value = ""; });
const dayTime = (t) => new Date(t * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
function shownLink(token) {
  $("shurl").value = `${location.origin}/share.html#${token}`; $("shnew").hidden = false;
  $("shwarn").textContent = /^(localhost|127\.|\[::1\])/.test(location.hostname) ? "This address works only on this computer: open the panel at its network address and make the link there." : "";
  $("shurl").focus(); $("shurl").select();
}
$("shcopy").onclick = async () => {
  try { await navigator.clipboard.writeText($("shurl").value); $("shmsg").textContent = "Copied."; } catch (e) { $("shurl").select(); $("shmsg").textContent = "Press Ctrl+C to copy it."; }
};
$("shform").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("shgo").disabled = true; $("shmsg").textContent = "Copying the file\u2026";
  try {
    const r = await post("links", { path: SHP, hours: +$("shhours").value, most: +$("shmost").value, password: $("shpw").value, tell: $("shtell").checked });
    if (!r.ok) { $("shmsg").textContent = await errText(r); return; }
    const d = await r.json();
    $("shmsg").textContent = d.password ? "Send the password another way than the link." : "";
    $("shform").hidden = true; shownLink(d.token); await listShares();
  } finally { $("shgo").disabled = false; }
});
async function listShares() {
  const r = await A("/api/fs/links"), box = $("shlist");
  if (!r.ok) { box.textContent = await errText(r); return null; }
  const d = await r.json();
  box.replaceChildren();
  if (!d.links.length) box.append(el("p", "Nothing is shared by link.", "muted"));
  for (const x of d.links) {
    const row = el("div", undefined, "shl"), t = el("div"), again = el("button", "New link"), stop = el("button", "Cancel it", "danger");
    t.append(el("b", x.name), el("small", x.path), el("small", [fmtSize(x.size), `until ${dayTime(x.expires)}`, `${x.used}${x.most ? " of " + x.most : ""} download${x.used === 1 && !x.most ? "" : "s"}`, x.last ? `last ${dayTime(x.last)}` : "", x.password ? "with a password" : "no password", `by ${x.maker}`].filter(Boolean).join(" \u00b7 ")));
    again.type = stop.type = "button"; again.title = "Another link for the same file; the one sent before stops working";
    again.onclick = async () => {
      if (!confirm(`Make a new link for ${x.name}? The one sent before stops working.`)) return;
      const q = await A(`/api/fs/links/${x.id}/renew`, { method: "POST" });
      if (!q.ok) { $("shmsg").textContent = await errText(q); return; }
      $("shmsg").textContent = `A new link for ${x.name}.`; shownLink((await q.json()).token);
    };
    stop.onclick = async () => {
      if (!confirm(`Cancel the link to ${x.name}? It stops working at once.`)) return;
      const q = await A(`/api/fs/links/${x.id}`, { method: "DELETE" });
      $("shmsg").textContent = q.ok ? `${x.name} is not shared any more.` : await errText(q);
      $("shnew").hidden = true; listShares();
    };
    const tl = el("label"), ck = el("input"); ck.type = "checkbox"; ck.checked = x.tell; tl.title = "Send a message when it is downloaded"; tl.append(ck, "Message me");
    ck.onchange = async () => {
      const q = await A(`/api/fs/links/${x.id}`, { method: "PUT", headers: JSON_H, body: JSON.stringify({ tell: ck.checked }) });
      if (!q.ok) ck.checked = !ck.checked;
      $("shmsg").textContent = !q.ok ? await errText(q) : !ck.checked ? `No messages about ${x.name}.` : d.channels.length ? `You get a message when ${x.name} is downloaded.` : "It is on, but no email or chat is set up yet: do that on the Alerts page.";
    };
    row.append(t, tl, again, stop); box.append(row);
  }
  return d.channels;
}

/* ---------------- 7.9.119: compress and extract ---------------- */
// Done on the server by its own python3, as the account (or root, with sudo). Extract always makes a new folder, after
// showing what is inside; an archive with anything that would land outside it, or device files, is not extracted.
function isArchive(e) { return e && e.type === "file" && /\.(zip|tar|tgz|tbz2|txz|tar\.(gz|xz|bz2))$/i.test(e.name); }
function compressSel() {
  const sel = selected();
  if (!sel.length) return;
  const base = sel.length === 1 ? sel[0].name.replace(/\.[^.\/]{1,5}$/, "") || sel[0].name : (S.path.split("/").filter(Boolean).pop() || "files");
  $("zipwhat").textContent = sel.length === 1 ? `${sel[0].name}${isDirEntry(sel[0]) ? " and everything in it" : ""}` : `${sel.length} items: ${sel.slice(0, 4).map((e) => e.name).join(", ")}${sel.length > 4 ? "\u2026" : ""}`;
  $("zipname").value = base; $("zipmsg").textContent = "";
  $("zipdlg").showModal(); $("zipname").select();
}
$("bzip").onclick = compressSel;
$("zipcancel").onclick = () => $("zipdlg").close();
$("zipform").addEventListener("submit", async (e) => {
  e.preventDefault();
  const names = selected().map((x) => x.name);
  $("zipgo").disabled = true; $("zipmsg").textContent = "Compressing\u2026 (a big folder can take a few minutes)";
  try {
    const r = await post("compress", { path: S.path, names, name: $("zipname").value.trim(), format: $("zipfmt").value });
    if (!r.ok) { $("zipmsg").textContent = await errText(r); return; }
    const d = await r.json();
    $("zipdlg").close();
    await refresh();
    const nm = d.path.split("/").pop();
    S.sel = new Set([nm]); paintSel();
    status(`Made ${nm}: ${d.files.toLocaleString()} file${d.files === 1 ? "" : "s"}, ${fmtSize(d.size)}` + (d.skipped_links ? `. ${d.skipped_links} link${d.skipped_links === 1 ? " was" : "s were"} left out (a .zip can't hold links; .tar.gz can).` : "."));
  } finally { $("zipgo").disabled = false; }
});
let UNZIP = null;
async function extractOne(ent) {
  const path = join(S.path, ent.name);
  UNZIP = { path };
  $("unzipname").textContent = ent.name;
  $("unzipinfo").textContent = "Looking inside\u2026";
  $("unzipform").hidden = true; $("unzipclose").hidden = true;
  $("unzipdlg").showModal();
  const r = await A(U("archive", { path }));
  if (UNZIP.path !== path) return;
  if (!r.ok) { $("unzipinfo").textContent = await errText(r); $("unzipclose").hidden = false; return; }
  const d = await r.json();
  const box = $("unzipinfo"); box.replaceChildren();
  box.append(el("p", `${d.files.toLocaleString()} file${d.files === 1 ? "" : "s"} and ${d.dirs.toLocaleString()} folder${d.dirs === 1 ? "" : "s"}` +
    (d.links ? `, ${d.links} link${d.links === 1 ? "" : "s"}` : "") + `: ${fmtSize(d.size)} once extracted.`));
  if (d.top.length) {
    box.append(el("p", "At the top:"));
    const ul = el("ul"); for (const t of d.top) ul.append(el("li", t)); if (d.top_count > d.top.length) ul.append(el("li", `and ${d.top_count - d.top.length} more`));
    box.append(ul);
  }
  if (d.unsafe_count) {
    box.append(el("p", `It will not be extracted: ${d.unsafe_count} entr${d.unsafe_count === 1 ? "y" : "ies"} would land outside the new folder, or are device files or links out of it (for example ${d.unsafe[0]}).`, "bad"));
    $("unzipclose").hidden = false;
    return;
  }
  $("unzipdest").value = d.suggest; $("unzipmsg").textContent = "Nothing is written over: it all goes into this new folder, next to the archive.";
  $("unzipform").hidden = false; $("unzipdest").select();
}
$("bunzip").onclick = () => { const [e] = selected(); if (isArchive(e)) extractOne(e); };
$("unzipcancel").onclick = $("unzipclose2").onclick = () => $("unzipdlg").close();
$("unzipform").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("unzipgo").disabled = true; $("unzipmsg").textContent = "Extracting\u2026";
  try {
    const folder = $("unzipdest").value.trim();
    const r = await post("extract", { path: UNZIP.path, folder });
    if (!r.ok) { $("unzipmsg").textContent = await errText(r); return; }
    const d = await r.json();
    $("unzipdlg").close();
    await refresh();
    S.sel = new Set([folder]); paintSel();
    status(`Extracted ${d.files.toLocaleString()} file${d.files === 1 ? "" : "s"} (${fmtSize(d.size)}) into ${folder}.`);
  } finally { $("unzipgo").disabled = false; }
});
$("bprops").onclick = () => { const [e] = selected(); props(e ? e.name : null); };

/* context menu */
/* ---------------- 7.9.114: find ---------------- */
function openFind() {
  $("fwhere").textContent = S.path;
  $("fmsg").textContent = "";
  $("finddlg").showModal();
  $("fname").focus(); $("fname").select();
}
$("findbtn").onclick = openFind;
$("fclose").onclick = () => $("finddlg").close();
document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === "f" && !$("editor").open) { e.preventDefault(); openFind(); }
});
async function atResult(x, then) {                      // go to the result's folder, select it, then do something with it
  $("finddlg").close();
  if (!(await go(x.dir))) return;
  S.sel = new Set([x.name]); paintSel();
  const tr = [...document.querySelectorAll("#rows tr")].find((t) => S.view[+t.dataset.i].name === x.name);
  if (tr) tr.scrollIntoView({ block: "center" });
  if (then) then(x.name);
}
$("findform").addEventListener("submit", async (e) => {
  e.preventDefault();
  const body = { path: S.path, name: $("fname").value.trim(), kind: $("fkind").value, hidden: $("fhidden").checked, other_disks: $("fdisks").checked,
    contains: $("fcontains").value, match_case: $("fcase").checked };
  if (body.contains && body.kind === "any") body.kind = "file";
  const sz = $("fsize").value;
  if (sz === "empty") body.empty = true;
  else if (sz) { const [lo, hi] = sz.split("-"); if (lo) body.min_size = +lo; if (hi) body.max_size = +hi; }
  const age = $("fage").value;
  if (age) body[age[0] === "n" ? "newer_days" : "older_days"] = +age.slice(1);
  $("fgo").disabled = true; $("fmsg").textContent = "Looking\u2026"; $("ftable").hidden = true; $("repform").hidden = true;
  try {
    const r = await A(U("find"), { method: "POST", headers: JSON_H, body: JSON.stringify(body) });
    if (!r.ok) { $("fmsg").textContent = await errText(r); return; }
    const d = await r.json();
    const n = d.items.length;
    const notes = [];
    if (d.more) notes.push(`only the first ${n.toLocaleString()} are shown: narrow the search`);
    if (d.timed_out) notes.push("it stopped after a minute, so not everything was looked at");
    if (d.denied) { const a = S.accounts.find((x) => x.user === S.user); notes.push(`${d.denied.toLocaleString()} folder${d.denied === 1 ? "" : "s"} could not be read` + (a && a.sudo ? "" : " (turn on sudo to look in them)")); }
    if (d.contains) {                                   // 7.9.118: files with the text, and their lines
      if (d.more) notes[0] = `only the first ${n.toLocaleString()} files are shown: narrow the search`;
      $("fmsg").textContent = (n ? `"${d.contains}" in ${n.toLocaleString()} file${n === 1 ? "" : "s"} (${d.matches.toLocaleString()} line${d.matches === 1 ? "" : "s"}, at most ${d.per_file} per file), ${d.seconds} s`
        : `"${d.contains}" was not found (${d.seconds} s)`) + (notes.length ? ". " + notes.join("; ") + "." : ". Binary files and files over 10 MB are not searched.");
      drawGrep(d, body.match_case);
      REP = { find: d.contains, match_case: body.match_case, paths: d.items.map((x) => x.path) }; $("repform").hidden = !n;      // 7.9.131
      return;
    }
    $("fmsg").textContent = (n ? `${n.toLocaleString()} found in ${d.seconds} s` : `Nothing found (${d.seconds} s)`) + (notes.length ? ". " + notes.join("; ") + "." : ".");
    head(["Name", "Folder", "Size", "Changed", "Owner", ""]);
    const frag = document.createDocumentFragment();
    for (const x of d.items) {
      const tr = el("tr"), nm = el("td"), act = el("td", undefined, "fact");
      nm.append(icon(x.type === "dir" ? "folder" : kindOf({ name: x.name, type: x.type })), x.name);
      const dirTd = el("td", x.dir, "fdir"); dirTd.title = x.dir;
      const btn = (label, title, fn) => { const b = el("button", label); b.type = "button"; b.title = title; b.onclick = fn; return b; };
      act.append(btn("Show", "Go to its folder", () => atResult(x)));
      if (x.type === "dir") act.append(" ", btn("Open", "Open this folder", () => { $("finddlg").close(); go(x.path); }));
      else if (x.type === "file") {
        act.append(" ", btn("Open", "Open it", () => atResult(x, () => openEntry(entryOf(x.name) || x))));
        act.append(" ", btn("Download", "Download it", () => atResult(x, download)));
      }
      act.append(" ", btn("Properties", "Owner, permissions and more", () => atResult(x, props)));
      tr.append(nm, dirTd, el("td", x.type === "dir" ? "" : fmtSize(x.size)), el("td", fmtDate(x.mtime)), el("td", x.owner), act);
      tr.ondblclick = () => (x.type === "dir" ? ($("finddlg").close(), go(x.path)) : atResult(x, () => openEntry(entryOf(x.name) || x)));
      frag.append(tr);
    }
    $("frows").replaceChildren(frag);
    $("ftable").hidden = !n;
  } finally { $("fgo").disabled = false; }
});

/* ---------------- 7.9.131: replace in the files found ---------------- */
const REP_MOST = 200;                                  // as the server takes in one go
let REP = null;                                        // {find, match_case, paths} of the last Containing search
let RP = null;                                         // the open preview: {what, files, done: Map(path -> result), busy}
const repPost = (what, body) => A(U("replace" + what), { method: "POST", headers: JSON_H, body: JSON.stringify(body) });
const rsay = (t, bad) => { $("rmsg").textContent = t || ""; $("rmsg").className = "fmsg " + (bad ? "crit" : "muted"); };
const nfiles = (n) => `${n.toLocaleString()} file${n === 1 ? "" : "s"}`;
$("repform").addEventListener("submit", async (e) => {
  e.preventDefault();
  const what = { find: REP.find, put: $("rput").value, match_case: REP.match_case, whole: $("rwhole").checked };
  $("rgo").disabled = true;
  try {
    const r = await repPost("/preview", { ...what, paths: REP.paths.slice(0, REP_MOST) });
    if (!r.ok) { $("fmsg").textContent = await errText(r); return; }
    const d = await r.json();
    RP = { what, files: d.files, done: new Map(), busy: false };
    const notes = [];
    if (REP.paths.length > REP_MOST) notes.push(`These are the first ${REP_MOST} files found; search again afterwards for the rest.`);
    if (d.skipped.length) notes.push(`Left out: ${d.skipped.slice(0, 5).map((x) => `${x.path} (${x.why[0].toLowerCase() + x.why.slice(1)})`).join(", ")}${d.skipped.length > 5 ? ` and ${d.skipped.length - 5} more` : ""}.`);
    $("rtitle").textContent = what.put ? `Replace "${what.find}" with "${what.put}"` : `Take out "${what.find}"`;
    rsay(!d.files.length ? "Nothing to replace. " + notes.join(" ") : `${d.count.toLocaleString()} place${d.count === 1 ? "" : "s"} in ${nfiles(d.files.length)}. Nothing is changed yet. ${notes.join(" ")}`);
    drawRep(); $("repdlg").showModal();
  } finally { $("rgo").disabled = false; }
});
function drawRep() {
  const frag = document.createDocumentFragment();
  for (const f of RP.files) {
    const s = el("section"), h = el("h3"), l = el("label"), c = el("input"), res = el("span", undefined, "rres");
    c.type = "checkbox"; c.checked = true; c.value = f.path; c.onchange = countRep;
    l.append(c, f.path);
    h.append(l, el("small", `${f.count.toLocaleString()} place${f.count === 1 ? "" : "s"}${f.check ? ", checked with " + f.check : ""}`), res); s.append(h);
    for (const x of f.lines) {
      const row = el("div", undefined, "rln"), t = el("span");
      for (const [text, goes] of x.parts) { if (goes) { t.append(el("del", text)); if (RP.what.put) t.append(el("ins", RP.what.put)); } else t.append(text); }
      row.append(el("span", String(x.line)), t); s.append(row);
    }
    if (f.more) s.append(el("p", "More lines than are shown here change too.", "muted"));
    s.dataset.path = f.path; frag.append(s);
  }
  $("rlist").replaceChildren(frag); $("rundo").hidden = true;
  countRep();
}
const repBoxes = () => [...$("rlist").querySelectorAll("input[type=checkbox]")];
function countRep() { const n = repBoxes().filter((c) => c.checked && !c.disabled).length; $("rdo").textContent = `Replace in ${nfiles(n)}`; $("rdo").disabled = !n || RP.busy; $("rdo").hidden = !repBoxes().some((c) => !c.disabled); }
/* sends the files a few at a time, those with the same check together, so progress shows and no request is long */
function repParts(files) {
  const by = new Map(), out = [];
  for (const f of files) if (f.check) by.set(f.check, [...(by.get(f.check) || []), f]);
  const plain = files.filter((f) => !f.check);
  for (let i = 0; i < plain.length; i += 20) out.push(plain.slice(i, i + 20));
  return [...by.values(), ...out];
}
function showRep(r, undone) {
  const f = RP.files.find((x) => x.path === r.path), s = [...$("rlist").children].find((x) => x.dataset.path === r.path);
  if (!f || !s) return;
  RP.done.set(r.path, r);
  if (r.version) f.version = r.version;
  const res = s.querySelector(".rres"), box = s.querySelector("input");
  s.querySelector("pre")?.remove(); res.replaceChildren();
  if (r.ok) { box.disabled = !undone; res.append(el("span", undone ? "Put back" : "Replaced", "ok")); if (r.note) s.append(el("pre", r.note)); if (undone) RP.done.delete(r.path); return; }
  res.append(el("span", r.why, "crit"));
  if (r.output) s.append(el("pre", r.output));
}
async function runRep(parts, send, undone, doing) {
  RP.busy = true; $("rdo").disabled = $("rundo").disabled = true;
  let n = 0;
  const all = parts.reduce((a, p) => a + p.length, 0), got = [];
  try {
    for (const p of parts) {
      rsay(`${doing} ${n} of ${nfiles(all)}\u2026`);
      const r = await send(p);
      if (!r.ok) { rsay(`Stopped after ${nfiles(n)}: ${await errText(r)}`, true); return null; }
      for (const x of (await r.json()).results) { got.push(x); showRep(x, undone); }
      n += p.length;
    }
    return got;
  } catch (e) { rsay(`Stopped after ${nfiles(n)}: the panel could not be reached. Preview again to see what is left.`, true); return null; }
  finally { RP.busy = false; $("rundo").disabled = false; $("rundo").hidden = ![...RP.done.values()].some((x) => x.ok); countRep(); refresh(); }
}
const repSend = (force) => (p) => repPost("", { ...RP.what, force, files: p.map((f) => ({ path: f.path, version: f.version })) });
async function doRep(files, force) {
  const got = await runRep(repParts(files), repSend(force), false, "Replacing:");
  if (!got) return;
  const ok = got.filter((x) => x.ok), bad = got.length - ok.length;
  rsay(`Replaced in ${nfiles(ok.length)}. Each one\u2019s old version is kept.${bad ? ` ${nfiles(bad)} ${bad === 1 ? "was" : "were"} left as before; the reason is beside each.` : ""}`, !!bad);
  const anyway = got.filter((x) => !x.ok && x.force).map((x) => RP.files.find((f) => f.path === x.path)).filter(Boolean);
  if (anyway.length) {
    const b = el("button", `Replace in ${anyway.length === 1 ? "it" : "them"} anyway`, "danger"); b.type = "button";
    b.onclick = () => { if (confirm(`Change ${nfiles(anyway.length)} although the check found a problem? The service may not start with it.`)) doRep(anyway, true); };
    $("rmsg").append(" ", b);
  }
  for (const [name, path] of new Map(ok.filter((x) => x.reload).map((x) => [x.reload.name, x.path]))) {
    const b = el("button", `Reload ${name}`); b.type = "button";
    b.onclick = async () => {
      b.disabled = true;
      const r = await A(U("reload"), { method: "POST", headers: JSON_H, body: JSON.stringify({ path }) });
      b.replaceWith(el("span", r.ok ? (await r.json()).message : await errText(r)));
    };
    $("rmsg").append(" ", b);
  }
}
$("rdo").onclick = () => { const want = new Set(repBoxes().filter((c) => c.checked && !c.disabled).map((c) => c.value)); doRep(RP.files.filter((f) => want.has(f.path)), false); };
$("rundo").onclick = async () => {
  const files = RP.files.filter((f) => (RP.done.get(f.path) || {}).ok).map((f) => ({ ...f, id: RP.done.get(f.path).id }));
  if (!files.length || !confirm(`Put the old text back in ${nfiles(files.length)}?`)) return;
  const got = await runRep(repParts(files), (p) => repPost("/undo", { files: p.map((f) => ({ path: f.path, version: f.version, id: f.id })) }), true, "Putting back:");
  if (got) { const bad = got.filter((x) => !x.ok).length; rsay(`Put back in ${nfiles(got.length - bad)}.${bad ? ` ${nfiles(bad)} could not be; the reason is beside each.` : ""}`, !!bad); }
};
$("rclose").onclick = () => $("repdlg").close();
$("repdlg").addEventListener("cancel", (e) => { if (RP && RP.busy) e.preventDefault(); });

function marked(text, q, matchCase) {                  // the line, with the text found marked
  const td = el("td", undefined, "ftext"), hay = matchCase ? text : text.toLowerCase(), needle = matchCase ? q : q.toLowerCase();
  let i = 0;
  for (;;) {
    const j = needle ? hay.indexOf(needle, i) : -1;
    if (j < 0) { td.append(text.slice(i)); break; }
    td.append(text.slice(i, j), el("mark", text.slice(j, j + q.length)));
    i = j + q.length;
  }
  return td;
}
async function openAtLine(x, line) {
  await atResult(x, async () => { await openEditor(x.name); if (ED && $("editor").open) ED.goLine(line); });
}
function head(cols) { $("fhead").replaceChildren(...cols.map((c, i) => { const th = el("th", c); if (i === 2 && cols.length === 4) th.colSpan = 3; return th; })); }
function drawGrep(d, matchCase) {
  head(["Name", "Folder", "Found", ""]);
  const frag = document.createDocumentFragment();
  for (const x of d.items) {
    const tr = el("tr"), nm = el("td"), act = el("td", undefined, "fact");
    nm.append(icon(kindOf({ name: x.name, type: "file" })), x.name);
    const dirTd = el("td", x.dir, "fdir"); dirTd.title = x.dir;
    const btn = (label, title, fn) => { const b = el("button", label); b.type = "button"; b.title = title; b.onclick = fn; return b; };
    act.append(btn("Show", "Go to its folder", () => atResult(x)), " ", btn("Open", "Open it at the first line found", () => openAtLine(x, x.matches[0].line)));
    const info = el("td", `${x.matches.length}${x.matches.length >= d.per_file ? "+" : ""} line${x.matches.length === 1 ? "" : "s"}`); info.colSpan = 3; info.className = "muted";
    tr.append(nm, dirTd, info, act);
    frag.append(tr);
    x.matches.forEach((m, k) => {
      const h = el("tr", undefined, "fhit" + (k === x.matches.length - 1 ? " fhitlast" : ""));
      h.title = "Open at line " + m.line;
      h.onclick = () => openAtLine(x, m.line);
      const t = marked(m.text, d.contains, matchCase); t.colSpan = 5;
      h.append(el("td", String(m.line), "fln"), t);
      frag.append(h);
    });
  }
  $("frows").replaceChildren(frag);
  $("ftable").hidden = !d.items.length;
}

/* ---------------- 7.9.115: what is using space ---------------- */
let USE = { path: "", busy: 0 };
function openUsage(path) {
  $("usagedlg").showModal();
  measure(path || S.path);
  loadTips();
}

/* 7.9.117: ways to free space. Each uses the panel's own tool for it (Free up space, Journal, Docker clean-up), so it is
   done the same careful way as on those pages; old rotated logs are removed here, with sudo. Only those worth 1 MB. */
let TIPS = 0;
async function loadTips() {
  const n = ++TIPS, box = $("utiprows");
  $("utips").hidden = false; $("utipsum").textContent = "(looking\u2026)";
  box.replaceChildren();
  const tips = [];
  const MB = 1024 * 1024;
  const a = S.accounts.find((x) => x.user === S.user), sudo = !!(a && a.sudo);
  const add = (t) => { if (t.bytes >= MB || t.always) tips.push(t); };
  const act = (label, path, body, confirmText) => ({ label, run: async () => {
    if (!confirm(confirmText)) return false;
    const r = await A(path, { method: "POST", headers: JSON_H, body: JSON.stringify(body || {}) });
    if (!r.ok) { alert(await errText(r)); return false; }
    return true;
  } });
  const docker = A("/api/docker/cleanup").then((r) => (r.ok ? r.json() : null)).catch(() => null);   // can take long: added when it comes
  const [fsr, rot] = await Promise.all([
    A("/api/freespace").then((r) => (r.ok ? r.json() : null)).catch(() => null),
    A(U("rotated")).then((r) => (r.ok ? r.json() : null)).catch(() => null),
  ]);
  if (n !== TIPS) return;
  if (fsr) {
    add({ title: "Package cache", why: "Downloaded packages already installed. They are downloaded again if ever needed.", bytes: fsr.apt_cache_bytes || 0,
      ...act("Empty it", "/api/freespace/apt-clean", null, "Empty the package cache?") });
    const rem = fsr.removable || [];
    add({ title: `Packages nothing needs (${rem.length})`, why: "Usually old kernels: the one running and the newest stay.", bytes: rem.reduce((x, p) => x + (p.bytes || 0), 0),
      ...act("Remove them", "/api/freespace/autoremove", null, `Remove ${rem.length} package${rem.length === 1 ? "" : "s"} nothing needs (${rem.slice(0, 6).map((p) => p.name).join(", ")}${rem.length > 6 ? "\u2026" : ""})?`) });
    add({ title: "System journal", why: "Keep the last two weeks of logs, remove older ones.", bytes: fsr.journal_bytes || 0,
      ...act("Keep 2 weeks", "/api/logclean/vacuum", { mode: "time", value: 14 }, "Remove journal entries older than two weeks?") });
    add({ title: "Update kit folders", why: "Unpacked panel update kits, already applied.", bytes: fsr.kits_bytes || 0,
      ...act("Empty them", "/api/freespace/kits-clean", null, "Empty the update kit folders?") });
    add({ title: `Crash reports (${fsr.crash_count || 0})`, why: "Kept in /var/crash after a program crashed. Not needed once read or sent.", bytes: fsr.crash_bytes || 0,
      ...act("Remove them", "/api/freespace/crash-clean", null, "Remove the crash reports?") });
    const snaps = fsr.old_snaps || [];
    add({ title: `Old snap versions (${snaps.length})`, why: "snapd keeps the previous version of each snap. The versions in use stay.", bytes: snaps.reduce((x, p) => x + (p.bytes || 0), 0),
      ...act("Remove them", "/api/freespace/snap-old", null, "Remove the old snap versions?") });
  }
  if (rot) {
    const t = { title: `Old rotated logs in /var/log (${rot.count.toLocaleString()})`, why: "Copies logrotate already set aside (.gz, .1, .old). The logs being written stay." +
      (rot.denied && !sudo ? ` ${rot.denied} folders could not be read: turn on sudo to count them too.` : ""), bytes: rot.bytes };
    if (sudo) Object.assign(t, act("Remove them", U("rotated/clean"), null, `Remove ${rot.count.toLocaleString()} old rotated logs from /var/log?`));
    else t.note = "Turn on sudo to remove them";
    add(t);
  }
  const bn = await A(U("bin")).then((r) => (r.ok ? r.json() : null)).catch(() => null);      // 7.9.123
  if (n !== TIPS) return;
  if (bn) add({ title: `Recycle bin (${bn.count.toLocaleString()})`, why: "Deleted in the File manager, and can still be put back until it is emptied.", bytes: bn.bytes,
    ...act("Empty it", U("bin/purge"), { all: true }, `Delete all ${bn.count.toLocaleString()} items in the recycle bin for good?`) });
  drawTips(tips, true);
  const dk = await docker;
  if (n !== TIPS) return;
  if (dk && !dk.daemon_error) {
    const imgs = dk.images || [], cache = (dk.build_cache && dk.build_cache.entries) ? dk.build_cache.size : 0;
    add({ title: `Unused Docker images (${imgs.length})` + (cache ? " and build cache" : ""), why: "Not used by any container. Choose what goes on the Docker clean-up page.",
      bytes: imgs.reduce((x, i) => x + (i.size || 0), 0) + cache, link: "/dockerclean.html" });
  }
  drawTips(tips, false);
}
function drawTips(tips, more) {
  const box = $("utiprows");
  box.replaceChildren();
  tips.sort((x, y) => y.bytes - x.bytes);
  const total = tips.reduce((x, t) => x + t.bytes, 0);
  $("utipsum").textContent = (tips.length ? `(about ${fmtSize(total)})` : more ? "" : "(nothing worth cleaning)") + (more ? " (still measuring Docker\u2026)" : "");
  for (const t of tips) {
    const row = el("div", undefined, "utip"), txt = el("div");
    txt.append(el("span", t.title), el("small", t.why));
    let b;
    if (t.link) { b = el("a", "Open"); b.href = t.link; b.className = "btn"; }
    else if (t.run) {
      b = el("button", t.label); b.type = "button";
      b.onclick = async () => { b.disabled = true; b.textContent = "Working\u2026"; try { if (await t.run()) { loadTips(); measure(USE.path); } } finally { b.disabled = false; b.textContent = t.label; } };
    } else b = el("span", t.note || "", "muted");
    row.append(txt, el("b", fmtSize(t.bytes), "sz"), b);
    box.append(row);
  }
}
$("usagebtn").onclick = () => openUsage();
$("uclose").onclick = () => $("usagedlg").close();
$("uother").onchange = () => measure(USE.path);
function crumbs(path) {
  const box = $("ucrumbs"), parts = path.split("/").filter(Boolean);
  box.replaceChildren();
  const add = (label, p) => { const b = el("button", label); b.type = "button"; b.onclick = () => measure(p); box.append(b); };
  add("/", "/");
  parts.forEach((x, i) => { box.append(el("span", "\u203a")); add(x, "/" + parts.slice(0, i + 1).join("/")); });
}
async function measure(path) {
  const n = ++USE.busy;
  USE.path = path;
  crumbs(path);
  $("umsg").textContent = "Measuring " + path + "\u2026 (a big folder can take a minute)";
  $("utable").hidden = true;
  const r = await A(U("usage", { path, other_disks: $("uother").checked ? "true" : "false" }));
  if (n !== USE.busy) return;                           // another folder was asked for meanwhile
  if (!r.ok) { $("umsg").textContent = await errText(r); return; }
  const d = await r.json();
  if (d.disk) {
    const pct = d.disk.size ? Math.round(100 * d.disk.used / d.disk.size) : 0;
    $("uused").style.width = pct + "%";
    $("uused").parentElement.classList.toggle("full", pct >= 90);
    $("udisktext").textContent = `The disk at ${d.disk.mount}: ${fmtSize(d.disk.used)} used of ${fmtSize(d.disk.size)} (${pct}%), ${fmtSize(d.disk.avail)} free`;
    $("udisk").hidden = false;
  } else $("udisk").hidden = true;
  const notes = [];
  if (d.partial) notes.push("it stopped after two minutes, so this is what was measured so far");
  if (d.more) notes.push(`only the biggest ${d.items.length} are shown`);
  if (d.denied) { const a = S.accounts.find((x) => x.user === S.user); notes.push(`${d.denied.toLocaleString()} folder${d.denied === 1 ? "" : "s"} could not be read` + (a && a.sudo ? "" : " (turn on sudo to measure them)")); }
  $("umsg").textContent = `${fmtSize(d.total)} in ${d.path}, measured in ${d.seconds} s` + (notes.length ? ". " + notes.join("; ") + "." : ".");
  const big = d.items.length ? Math.max(d.items[0].size, 1) : 1, sys = new Set(d.system);
  const frag = document.createDocumentFragment();
  for (const x of d.items) {
    const tr = el("tr"), nm = el("td", undefined, "uname"), bar = el("td", undefined, "ubar"), act = el("td", undefined, "fact");
    const isDir = x.type === "dir";
    nm.append(icon(isDir ? "folder" : kindOf({ name: x.name, type: x.type })));
    if (isDir) { const b = el("button", x.name); b.type = "button"; b.title = "What is using space in " + x.path; b.onclick = () => measure(x.path); nm.append(b); }
    else nm.append(x.name);
    nm.title = x.path;
    const i = el("i"); i.style.width = Math.max(0.5, (100 * x.size) / big) + "%"; bar.append(i);
    const btn = (label, title, fn) => { const b = el("button", label); b.type = "button"; b.title = title; b.onclick = fn; return b; };
    act.append(btn("Show", "Go to it in the file list", () => { $("usagedlg").close(); atResult({ dir: d.path, name: x.name }); }));
    if (isDir) act.append(" ", btn("Find\u2026", "Find files in this folder", async () => { $("usagedlg").close(); if (await go(x.path)) openFind(); }));
    if (!sys.has(x.path)) act.append(" ", btn("Delete", "Delete it, for good", async () => {
      if (!confirm(`Delete ${x.path}${isDir ? " and everything in it" : ""} for good? It frees about ${fmtSize(x.size)}.`)) return;
      if (await ok(await post("delete", { paths: [x.path] }))) measure(d.path);
    }));
    tr.append(nm, bar, el("td", fmtSize(x.size), "usize"), el("td", d.total ? (100 * x.size / d.total).toFixed(x.size * 100 / d.total < 1 ? 1 : 0) + "%" : "", "upct"), act);
    frag.append(tr);
  }
  $("urows").replaceChildren(frag);
  $("utable").hidden = !d.items.length;
  if (!d.items.length) $("umsg").textContent += " It is empty.";
}

/* ---------------- 7.9.122: Git ---------------- */
// The repository this folder is in: its branch, what changed (and in what way), its history, commit and pull. git runs on
// the server as the account itself, never through sudo.
let GIT = null, GSEQ = 0;                            // {path, d, tab, sel: files ticked, cur: shown, log}
const gsay = (t, bad) => { $("gmsg").textContent = t || ""; $("gmsg").className = "fmsg " + (bad ? "crit" : "muted"); };
const plural = (n, w) => `${n.toLocaleString()} ${w}${n === 1 ? "" : "s"}`;
$("gitbtn").onclick = () => openGit(S.path);
$("gclose").onclick = () => $("gitdlg").close();
$("gitdlg").addEventListener("close", () => { GSEQ++; });
async function openGit(path) {
  GIT = { path, d: null, tab: "c", sel: new Set(), cur: "", log: null };
  $("gtext").value = "";
  if (!$("gitdlg").open) $("gitdlg").showModal();
  await loadGit("");
}
async function loadGit(said) {
  const g = GIT, n = ++GSEQ;
  if (!g.d) {
    for (const id of ["gbranch", "gfetch", "gpull", "gpush", "gtabs", "gbody", "gclone"]) $(id).hidden = true;
    $("gtitle").textContent = "Git"; $("gsync").textContent = ""; gsay("Looking\u2026");
  }
  const r = await A(U("git", { path: g.path }));
  if (n !== GSEQ) return;
  if (!r.ok) { gsay(await errText(r), true); return; }
  const d = await r.json(), first = !g.d;
  if (n !== GSEQ) return;
  $("gclone").hidden = d.repo;                                                          // 7.9.125
  if (!d.repo) { gsay(`${g.path} is not in a Git repository.`); deploysGone(); return; }
  g.d = d;
  const there = new Set(d.files.map((f) => f.path));
  // brand-new files start unticked, so a .env or a key is never committed by accident
  g.sel = first ? new Set(d.files.filter((f) => f.what !== "Conflict" && f.x !== "?").map((f) => f.path)) : new Set([...g.sel].filter((p) => there.has(p)));
  $("gtitle").textContent = d.root.split("/").pop() || "/"; $("gtitle").title = d.root;
  $("gbranch").textContent = d.branch || (d.head ? "detached at " + d.head.slice(0, 7) : "no branch"); $("gbranch").hidden = false;
  $("gsync").textContent = !d.upstream ? (d.branch ? "follows no remote branch" : "")
    : d.ahead || d.behind ? [d.ahead ? `${d.ahead} to push` : "", d.behind ? `${d.behind} to pull` : ""].filter(Boolean).join(", ") : `level with ${d.upstream} as last seen`;
  $("gfetch").hidden = !d.remotes.length; $("gpull").hidden = !d.upstream;
  $("gpush").hidden = !d.push || !d.head || !!d.state || !(d.push.new || d.ahead);       // 7.9.124
  $("gtabs").hidden = $("gbody").hidden = false;
  $("gident").hidden = !!(d.identity.name && d.identity.email);
  gsay(said || (d.state ? `This repository is in the middle of ${d.state}. Finish or abort it in the Terminal; until then it can't commit or pull here.`
    : d.sudo ? `Git runs as ${d.account}, not as root, even with sudo on.` : ""), !said && !!d.state);
  await gitTab(g.tab);
}
$("gtabc").onclick = () => gitTab("c");
$("gtabh").onclick = () => gitTab("h");
$("gtabb").onclick = () => gitTab("b");
$("gtabd").onclick = () => gitTab("d");
async function gitTab(tab) {
  GIT.tab = tab;
  $("gtabc").setAttribute("aria-selected", tab === "c"); $("gtabh").setAttribute("aria-selected", tab === "h"); $("gtabb").setAttribute("aria-selected", tab === "b"); $("gtabd").setAttribute("aria-selected", tab === "d");
  $("gnewform").hidden = tab !== "b" || !GIT.d.head || !!GIT.d.state;
  $("gallrow").hidden = tab !== "c" || !GIT.d.files.length;
  $("gform").hidden = tab !== "c" || !GIT.d.files.length || !!GIT.d.state;
  $("glist").replaceChildren();
  if (tab === "c") drawChanges(); else if (tab === "h") await drawLog(0); else if (tab === "b") await drawBranches(); else await drawDeploy();
}
function gitPick(b) { for (const x of $("glist").querySelectorAll("button")) x.classList.toggle("on", x === b); }
function gitEmpty(t) { $("gdiff").replaceChildren(el("div", t, "empty")); }
function gitTicks() {
  const can = GIT.d.files.filter((f) => f.what !== "Conflict"), n = GIT.sel.size;
  $("gall").checked = !!can.length && n === can.length; $("gall").indeterminate = n > 0 && n < can.length;
  $("gcount").textContent = `${plural(GIT.d.count, "changed file")}, ${n} chosen` + (GIT.d.more ? ` (the first ${GIT.d.files.length.toLocaleString()} shown)` : "");
  $("gcommit").textContent = n ? `Commit ${plural(n, "file")}` : "Commit"; $("gcommit").disabled = !n;
}
$("gall").onchange = () => {
  GIT.sel = new Set($("gall").checked ? GIT.d.files.filter((f) => f.what !== "Conflict").map((f) => f.path) : []);
  for (const x of $("glist").querySelectorAll("input:not(:disabled)")) x.checked = $("gall").checked;
  gitTicks();
};
function drawChanges() {
  const g = GIT;
  if (!g.d.files.length) { gitEmpty("Nothing has changed since the last commit."); return; }
  let show = null;
  for (const f of g.d.files) {
    const li = el("li", undefined, "grow"), t = el("input"), b = el("button");
    t.type = "checkbox"; t.checked = g.sel.has(f.path); t.disabled = f.what === "Conflict"; t.setAttribute("aria-label", "Commit " + f.path);
    t.onchange = () => { if (t.checked) g.sel.add(f.path); else g.sel.delete(f.path); gitTicks(); };
    b.type = "button"; b.append(f.path, el("small", f.what + (f.orig ? ` from ${f.orig}` : "")));
    b.onclick = () => { gitPick(b); g.cur = f.path; showGitDiff("git/diff", { path: g.path, file: f.path }, f.path); };
    li.append(t, b); $("glist").append(li);
    if (!show || f.path === g.cur) show = b;
  }
  gitTicks();
  show.click();
}
async function drawLog(skip) {
  const g = GIT, n = ++GSEQ;
  if (!skip) gitEmpty("Loading\u2026");
  const r = await A(U("git/log", { path: g.path, skip }));
  if (n !== GSEQ || g.tab !== "h") return;
  if (!r.ok) { gitEmpty(await errText(r)); return; }
  const d = await r.json();
  if (!skip && !d.commits.length) { gitEmpty("No commits yet."); return; }
  let first = null;
  for (const c of d.commits) {
    const li = el("li"), b = el("button");
    b.type = "button"; b.append(c.subject || "(no message)", el("small", `${c.author} \u00b7 ${when(c.when)} \u00b7 ${c.id.slice(0, 7)}${c.refs ? " \u00b7 " + c.refs : ""}`));
    b.onclick = () => { gitPick(b); showGitDiff("git/show", { path: g.path, id: c.id }, ""); };
    li.append(b); $("glist").append(li);
    first = first || b;
  }
  if (d.more) {
    const li = el("li"), b = el("button", "Older commits\u2026");
    b.type = "button"; b.onclick = () => { li.remove(); drawLog(skip + d.commits.length); };
    li.append(b); $("glist").append(li);
  }
  if (!skip) first.click();
}
async function showGitDiff(op, args, name) {
  const n = ++GSEQ;
  gitEmpty("Loading\u2026");
  const r = await A(U(op, args));
  if (n !== GSEQ) return;
  if (!r.ok) { gitEmpty(await errText(r)); return; }
  const d = await r.json(), box = $("gdiff"), out = document.createDocumentFragment();
  if (n !== GSEQ) return;
  if (d.folder) {
    gitEmpty(`${name} is a new folder. Committing it takes every file in it.`);
    if (!GIT.d.state) box.prepend(discardRow(name));
    return;
  }
  if (d.id) out.append(el("div", `${d.message}\n\n${d.author} <${d.email}>, ${when(d.when)}\n${d.id}`, "gmeta"));
  if (name && !GIT.d.state) out.append(discardRow(name));
  drawDiff(out, d.diff, name);
  if (d.cut) out.append(el("div", "This is long, so only the first part is shown.", "empty"));
  if (!d.diff) out.append(el("div", d.id ? "This commit changes no files." : "The text is the same (only its permissions or line endings may differ).", "empty"));
  box.replaceChildren(out); box.scrollTop = 0;
}
function drawDiff(out, text, name) {                   // a unified diff, one file after another
  let inHunk = false;
  const lines = text.split("\n"); if (lines[lines.length - 1] === "") lines.pop();
  for (const ln of lines) {
    if (ln.startsWith("diff --git ") || ln.startsWith("diff --cc ")) {
      inHunk = false;
      const m = ln.match(/ b\/(.*?)"?$/);
      out.append(el("div", name || (m ? m[1] : ln.slice(11)), "gfile"));
    } else if (ln.startsWith("@@")) { inHunk = true; out.append(el("div", ln, "gl h")); }
    else if (inHunk) out.append(el("div", ln, "gl" + (ln[0] === "+" ? " a" : ln[0] === "-" ? " d" : ln[0] === "\\" ? " h" : "")));
    else if (/^(new file|deleted file|old mode|new mode|rename |Binary )/.test(ln)) out.append(el("div", ln, "gl h"));
  }
}
$("gform").addEventListener("submit", async (e) => {
  e.preventDefault();
  const g = GIT, message = $("gtext").value.trim();
  if (!message) { gsay("Write a message that says what this commit changes.", true); $("gtext").focus(); return; }
  $("gcommit").disabled = true; gsay("Committing\u2026");
  try {
    const r = await post("git/commit", { path: g.path, files: [...g.sel], message, name: $("gname").value.trim(), email: $("gemail").value.trim() });
    if (!r.ok) { gsay(await errText(r), true); return; }
    const d = await r.json();
    $("gtext").value = "";
    await loadGit(`Committed ${plural(d.files, "file")} as ${d.id.slice(0, 7)}.`);
  } finally { if (GIT.d) gitTicks(); }
});
/* 7.9.127: deploys whose repository is not there any more, below Clone */
async function deploysGone() {
  $("gdgone").replaceChildren();
  const g = GIT, r = await A(U("git/deploy/gone"));
  if (!r.ok || GIT !== g) return;
  const d = await r.json();
  if (d.gone.length) $("gdgone").append(el("h3", "Deploys whose folder is gone"), el("p", "They still look for new commits, and fail. Remove them if the folder is not coming back.", "muted"));
  for (const x of d.gone) {
    const p = el("p", undefined, "ghrow"), b = el("button", "Remove\u2026", "danger");
    b.type = "button";
    b.onclick = async () => {
      if (!confirm(`Remove the deploy of ${x.root}? Its settings, its history and its sudo rule go.`)) return;
      b.disabled = true;
      const q = await post("git/deploy/remove", { path: x.root });
      b.disabled = false;
      if (!q.ok) { gsay(await errText(q), true); return; }
      gsay("Removed."); deploysGone();
    };
    p.append(el("span", x.root), b); $("gdgone").append(p);
  }
}

/* 7.9.126: deploy on push */
async function drawDeploy(show) {                    // show: the run to open (its time), "s": the settings, "new": the newest run
  const g = GIT, n = ++GSEQ;
  if (!show) gitEmpty("Loading\u2026");
  const r = await A(U("git/deploy", { path: g.path }));
  if (n !== GSEQ || g.tab !== "d") return;
  if (!r.ok) { gitEmpty(await errText(r)); return; }
  const d = await r.json();
  if (n !== GSEQ) return;
  $("glist").replaceChildren();
  let first = null;                                  // the newest run, or the one going on
  const add = (title, sub, open) => {
    const li = el("li"), b = el("button"); b.type = "button"; b.append(title, el("small", sub));
    b.onclick = () => { g.live = d.busy && b === first; gitPick(b); open(b); };
    li.append(b); $("glist").append(li); return b;
  };
  const c = d.deploy, set = add("Settings", !c ? "Not set up" : c.on ? `On: looks every ${c.every === 1 ? "minute" : c.every + " minutes"}` : "Off", () => deployForm(d));
  let want = null;
  if (d.busy) first = add(d.now ? d.now.subject || d.now.to.slice(0, 7) : "Looking at the remote", "Running now", () => d.now ? deployLog(d, d.now) : gitEmpty("Looking for new commits\u2026"));
  for (const x of d.runs) {
    const b = add(x.subject || (x.step === "pull" ? "Not pulled" : x.to.slice(0, 7)), `${x.ok ? "Worked" : x.back && x.back.ok ? "Failed, undone" : x.cleared ? "Was in the way" : "Failed"} \u00b7 ${when(x.t)}`, () => deployLog(d, x));
    if (!first) first = b;
    if (show === x.t) want = b;
  }
  (show === "new" ? first || set : want || set).click();
  if (d.busy) setTimeout(() => { if (GIT === g && g.live && g.tab === "d" && $("gitdlg").open) drawDeploy("new"); }, 2500);
  else if (g.asked !== undefined) {
    const x = d.runs[0];
    if ((x ? x.t : 0) === g.asked) gsay(d.fetch ? `The remote could not be reached: ${d.fetch}` : d.held ? "Looked just now: nothing new since it went back." : "Looked just now: nothing new.", !!d.fetch); else gsay(x.ok ? "Deployed." : x.why, !x.ok);
    g.asked = undefined;
  }
}
async function deployLog(d, x) {
  const g = GIT, n = ++GSEQ, box = $("gdiff"), acts = el("div", undefined, "gacts"), again = el("button", "Run again"), out = el("div", undefined, "gl");
  again.type = "button"; again.onclick = () => deployRun({ again: true }, again);
  const live = d.busy && d.now && d.now.t === x.t;
  box.replaceChildren(el("div", live ? "Running now" : x.ok ? "Worked" : x.back && x.back.ok ? "Failed, and undone" : x.cleared ? "Failed, and out of the way since" : "Failed", "gfile"),
    el("div", [live ? "" : x.why, x.back ? (x.back.ok ? `Went back to ${x.back.to.slice(0, 7)}.` : `It did not go back: ${x.back.why}`) : "", x.to ? `Commit ${x.to.slice(0, 7)}${x.subject ? ": " + x.subject : ""}` : "", `${when(x.t)}${live ? "" : `, ${plural(x.seconds, "second")}`}${x.by && x.by !== "check" ? " (" + x.by + ")" : ""}`].filter(Boolean).join("\n"), "gmeta"));
  if (!d.busy && d.deploy) {
    if (x.ok && x.to && x.to !== d.head) {           // 7.9.128
      const b = el("button", "Go back to this commit\u2026"); b.type = "button"; b.onclick = () => deployRun({ back: x.to }, b); acts.append(b);
    } else if (x.to && x.to !== d.head) {            // it is not here now: only the one that is held can be tried
      const b = el("button", "Deploy it anyway"); b.type = "button"; b.onclick = () => deployRun({ release: true }, b);
      if (x.to === d.held) acts.append(b);
    } else acts.append(again);
    if (acts.childNodes.length) box.append(acts);
  }
  if (!live && !x.log) return;
  box.append(out); out.textContent = "Loading\u2026";
  const r = await A(U("git/deploy/log", { path: g.path, t: x.t }));
  if (n !== GSEQ) return;
  out.textContent = r.ok ? (await r.json()).log : live ? "" : await errText(r);
  if (live) box.scrollTop = box.scrollHeight;
}
async function deployRun(how, btn) {
  if (how.again && !confirm("Run the command (and restart the service) for the commit that is here now, even if there is nothing new?")) return;
  if (how.back && !confirm(`Go back to ${how.back.slice(0, 7)}? The branch here moves back to it, then the command and the restart run again. The newer commits stay on the remote and are held: they are not pulled until someone pushes another one. What the command changed elsewhere, such as a database, is not undone.`)) return;
  btn.disabled = true; gsay(how.again || how.back ? "Starting\u2026" : "Looking for new commits\u2026");
  const g = GIT, was = await A(U("git/deploy", { path: g.path })), last = was.ok ? (await was.json()).runs[0] : null;
  const r = await post("git/deploy/run", { path: g.path, ...how });
  if (!r.ok) { btn.disabled = false; gsay(await errText(r), true); return; }
  await new Promise((ok) => setTimeout(ok, 1200));
  g.asked = last ? last.t : 0;
  if (GIT === g && g.tab === "d") drawDeploy("new");
}
function deployForm(d) {
  GSEQ++;
  const c = d.deploy || { on: true, every: 5, command: "", service: "", minutes: 10 }, f = el("form", undefined, "gdep"), box = $("gdiff");
  const field = (label, input, hint) => { const l = el("label", label); l.append(input); if (hint) l.append(el("small", hint)); return l; };
  const num = (v, max) => Object.assign(el("input"), { type: "number", min: 1, max, value: v, required: true });
  if (!d.branch || !d.upstream) { gitEmpty("This branch does not follow a branch of a remote, so there is nothing to look at. Push it first."); return; }
  const on = Object.assign(el("input"), { type: "checkbox", checked: c.on }), onl = el("label", undefined, "row"); onl.append(on, `Deploy new commits of ${c.branch || d.branch} by itself`);
  const every = num(c.every, 1440), cmd = Object.assign(el("textarea"), { rows: 4, maxLength: 5000, value: c.command, spellcheck: false, placeholder: "npm ci && npm run build" });
  const mins = num(c.minutes, 120), svc = Object.assign(el("input"), { type: "text", maxLength: 130, value: c.service, placeholder: "myapp.service", autocomplete: "off", spellcheck: false });
  const und = Object.assign(el("input"), { type: "checkbox", checked: !!c.undo }), undl = el("label", undefined, "row"); undl.append(und, "Go back by itself if the command or the restart fails");
  const go1 = el("button", "Save", "primary"), row = el("p", undefined, "ghrow"); row.append(go1);
  f.append(el("p", `When someone pushes to ${d.upstream}, this server pulls it, then runs your command. It looks at the remote every few minutes, so nothing has to reach this server from outside.`),
    el("p", `Anyone who can push to that branch can then run anything here that ${d.account} may. Turn it on only for a branch whose writers you trust.`, "muted"),
    onl, field("Look every (minutes)", every),
    field("Command to run after pulling (optional)", cmd, `Runs in the repository as ${d.account}, never as root. DEPLOY_OLD and DEPLOY_NEW hold the commits.`),
    field("Stop the command after (minutes)", mins),
    field("Service to restart after that (optional)", svc, d.sudo ? "Adds one sudo rule: this account may restart this service without a password, and nothing else." : "To choose or change it, turn on Use sudo in the File manager first. It adds one sudo rule, for restarting this service only."),
    undl, el("small", "To the last commit that worked, then the command and the restart run again. What the command changed elsewhere, such as a database, is not undone."), row);
  if (d.deploy) {
    const now = el("button", "Look now"), rm = el("button", "Remove\u2026", "danger"); now.type = rm.type = "button"; now.disabled = rm.disabled = d.busy; go1.disabled = d.busy;
    now.onclick = () => deployRun({}, now);
    if (d.held) {
      const p = el("p", undefined, "ghrow"), any = el("button", "Deploy it anyway"); any.type = "button"; any.disabled = d.busy;
      any.onclick = () => deployRun({ release: true }, any);
      p.append(el("span", `It went back, so ${d.held.slice(0, 7)} is held until there is another commit.`), any); f.prepend(p);
    }
    rm.onclick = async () => {
      if (!confirm("Remove this deploy? Its settings, its history and its sudo rule go. The repository stays as it is.")) return;
      rm.disabled = true;
      const r = await post("git/deploy/remove", { path: GIT.path });
      rm.disabled = false;
      if (!r.ok) { gsay(await errText(r), true); return; }
      gsay("Removed."); drawDeploy("s");
    };
    row.append(now, rm);
    const say = [d.checked ? `Last looked ${when(d.checked)}.` : "", d.fetch ? `The remote could not be reached: ${d.fetch}` : "",
      c.on && !d.cron ? (d.daemon ? "The line in this account\u2019s crontab is gone, so it does not start by itself. Save to put it back." : "cron is not running on this server, so it does not start by itself.") : "",
      c.branch !== d.branch ? `It is for ${c.branch}, but ${d.branch} is checked out, so nothing is pulled. Save to use ${d.branch}.` : ""].filter(Boolean);
    if (say.length) f.append(el("p", say.join(" "), d.fetch || say.length > 1 ? "crit" : "muted"));
  }
  f.onsubmit = async (e) => {
    e.preventDefault(); go1.disabled = true; gsay("Saving\u2026");
    const r = await post("git/deploy", { path: GIT.path, on: on.checked, every: +every.value, command: cmd.value, service: svc.value.trim(), minutes: +mins.value, undo: und.checked });
    go1.disabled = false;
    if (!r.ok) { gsay(await errText(r), true); return; }
    gsay(on.checked ? "Saved. It looks for new commits by itself from now on." : "Saved. It is off."); drawDeploy("s");
  };
  box.replaceChildren(f);
}

/* 7.9.125: sign in to GitHub with an SSH key, and clone */
$("gclone").addEventListener("submit", async (e) => {
  e.preventDefault();
  const address = $("gcaddr").value.trim(), g = GIT;
  if (!address) { gsay("Give the repository\u2019s address.", true); $("gcaddr").focus(); return; }
  $("gcgo").disabled = true; gsay("Cloning\u2026 A large repository can take minutes.");
  try {
    const r = await post("git/clone", { dir: g.path, address, name: $("gcname").value.trim() });
    if (!r.ok) { if (GIT === g) gsay(await errText(r), true); return; }
    const d = await r.json();
    $("gcaddr").value = $("gcname").value = "";
    if (S.path === g.path) refresh();
    if (GIT !== g || !$("gitdlg").open) { status(`Cloned into ${d.path}.`); return; }
    GIT = { path: d.path, d: null, tab: "c", sel: new Set(), cur: "", log: null };
    await loadGit(`Cloned into ${d.path}.`);
  } finally { $("gcgo").disabled = false; }
});
const ghsay = (t, bad) => { $("ghmsg").textContent = t || ""; $("ghmsg").className = "fmsg " + (bad ? "crit" : "muted"); };
$("ghbtn").onclick = () => { $("ghbody").hidden = true; $("ghdlg").showModal(); loadHub(""); };
$("ghclose").onclick = () => $("ghdlg").close();
async function loadHub(said) {
  if (!said) ghsay("Looking\u2026");
  const r = await A(U("git/signin", { path: GIT.path }));
  if (!r.ok) { ghsay(await errText(r), true); return; }
  const d = await r.json(), k = d.key;
  ghsay(said); $("ghbody").hidden = false; $("ghacc").textContent = d.account;
  $("ghkeysay").textContent = k ? `Git signs in with ${k.file} (${k.fingerprint}). Below is its public half; the private half stays on the server.`
    : (d.locked.length ? `${d.locked.join(", ")} has a passphrase, and no one can type it here. That key is left as it is; this makes a second one for GitHub.`
      : `This account has no SSH key yet.`) + " The new key has no passphrase, so the panel can use it.";
  $("ghmake").hidden = !!k; $("ghpub").hidden = !k; $("ghpub").value = k ? k.public : "";
  $("ghcopy").disabled = $("ghtest").disabled = !k;
  $("ghsaid").textContent = ""; $("ghrem").replaceChildren();
  if (d.remotes.length) $("ghrem").append(el("h3", "4. Use it for this repository"), el("p", "This repository talks to GitHub with an https address, which does not use the key.", "muted"));
  for (const m of d.remotes) {
    const p = el("p", undefined, "ghrow"), b = el("button", `Change ${m.name} to SSH`);
    b.type = "button"; b.disabled = !k;
    b.onclick = async () => {
      b.disabled = true;
      const q = await post("git/signin/remote", { path: GIT.path, remote: m.name });
      if (!q.ok) { ghsay(await errText(q), true); b.disabled = false; return; }
      await loadHub(`${m.name} is now ${(await q.json()).address}.`);
      loadGit("");
    };
    p.append(b, el("span", `${m.address} \u2192 ${m.ssh}`, "muted")); $("ghrem").append(p);
  }
}
$("ghmake").onclick = async () => {
  $("ghmake").disabled = true; ghsay("Making a key\u2026");
  try {
    const r = await post("git/signin/key", {});
    if (!r.ok) { ghsay(await errText(r), true); return; }
    await loadHub("The key is made. Add it on GitHub next.");
  } finally { $("ghmake").disabled = false; }
};
$("ghcopy").onclick = async () => {
  try { await navigator.clipboard.writeText($("ghpub").value); ghsay("Copied."); } catch (e) { $("ghpub").focus(); $("ghpub").select(); ghsay("Press Ctrl+C to copy it."); }
};
$("ghtest").onclick = async () => {
  const s = $("ghsaid");
  $("ghtest").disabled = true; s.className = "muted"; s.textContent = "Connecting to GitHub\u2026";
  try {
    const r = await post("git/signin/test", {});
    if (!r.ok) { s.className = "crit"; s.textContent = await errText(r); return; }
    const d = await r.json();
    s.className = d.ok ? "good" : "crit";
    s.textContent = !d.ok ? d.why : d.repo ? `It works, for ${d.name} only (a deploy key).` : `It works: GitHub knows this key as ${d.name}.`;
  } finally { $("ghtest").disabled = false; }
};

/* 7.9.124: discard, branches, fetch and push */
function discardRow(name) {
  const f = GIT.d.files.find((x) => x.path === name), row = el("div", undefined, "gacts");
  if (!f || f.what === "Conflict") return row;
  const isNew = "?ARC".includes(f.x) && f.what !== "Deleted", b = el("button", f.what === "Deleted" ? "Bring it back" : "Discard changes\u2026", f.what === "Deleted" ? "" : "danger");
  b.type = "button";
  b.onclick = async () => {
    if (f.what !== "Deleted" && !confirm(isNew ? `Discard ${name}? It is not in the last commit, so it goes to the recycle bin.` + (f.orig ? ` ${f.orig} comes back.` : "")
      : `Put ${name} back as it is in the last commit? The text it has now is kept in its versions (History in the editor).`)) return;
    b.disabled = true;
    const r = await post("git/discard", { path: GIT.path, files: [name] });
    b.disabled = false;
    if (!r.ok) { gsay(await errText(r), true); return; }
    const d = await r.json();
    if (d.failed.length) { gsay(`${d.failed[0].path}: ${d.failed[0].why}.`, true); return; }
    await loadGit(f.what === "Deleted" ? `${name} is back.` : isNew ? `${name} is in the recycle bin.` : `${name} is as in the last commit. What it was is in its versions.`);
    refresh();
  };
  row.append(b);
  return row;
}
async function drawBranches() {
  const g = GIT, n = ++GSEQ;
  gitEmpty("Loading\u2026");
  const r = await A(U("git/branches", { path: g.path }));
  if (n !== GSEQ || g.tab !== "b") return;
  if (!r.ok) { gitEmpty(await errText(r)); return; }
  const d = await r.json();
  if (n !== GSEQ) return;
  if (!d.branches.length) { gitEmpty("No branches yet: the first commit makes one."); return; }
  let show = null;
  for (const x of d.branches) {
    const li = el("li"), b = el("button"), cur = !x.remote && x.name === g.d.branch;
    b.type = "button"; b.append(x.name, el("small", [cur ? "you are on it" : x.remote ? "on the remote only" : "", x.when ? when(x.when) : ""].filter(Boolean).join(" \u00b7 ")));
    b.onclick = () => {
      gitPick(b); GSEQ++;
      const box = $("gdiff"), acts = el("div", undefined, "gacts"), go1 = el("button", x.remote ? "Make a branch here that follows it" : "Switch to it", "primary");
      go1.type = "button"; go1.onclick = () => switchTo(x.name, false, go1);
      box.replaceChildren(el("div", x.name, "gfile"), el("div", `Last commit: ${x.subject || "(no message)"}${x.when ? ", " + when(x.when) : ""}\n${x.remote ? "It is on the remote, not here yet." : x.upstream ? "Follows " + x.upstream : "Follows no remote branch"}`, "gmeta"));
      if (cur) acts.append("You are on this branch."); else if (!g.d.state) acts.append(go1);
      box.append(acts);
    };
    li.append(b); $("glist").append(li);
    if (!show || cur) show = b;
  }
  show.click();
}
async function switchTo(branch, create, btn) {
  btn.disabled = true; gsay("Switching\u2026");
  try {
    const r = await post("git/switch", { path: GIT.path, branch, create });
    if (!r.ok) { gsay(await errText(r), true); return; }
    const d = await r.json();
    if (create) $("gnew").value = "";
    GIT.cur = "";
    await loadGit(create ? `Made ${d.branch} and switched to it.` : `Now on ${d.branch}.`);
    refresh();
  } finally { btn.disabled = false; }
}
$("gnewform").addEventListener("submit", (e) => { e.preventDefault(); const v = $("gnew").value.trim(); if (v) switchTo(v, true, $("gnewgo")); });
$("gfetch").onclick = async () => {
  $("gfetch").disabled = true; gsay("Looking at the remote\u2026");
  try {
    const r = await post("git/fetch", { path: GIT.path });
    if (!r.ok) { gsay(await errText(r), true); return; }
    const d = await r.json();
    await loadGit(!d.upstream ? "Fetched." : d.behind ? `${plural(d.behind, "new commit")} to pull.` : "Nothing new on the remote.");
  } finally { $("gfetch").disabled = false; }
};
$("gpush").onclick = async () => {
  const g = GIT, t = g.d.push;
  if (!confirm(t.new ? `${g.d.branch} is not on the remote yet. Push it to ${t.remote} and follow it there?\n\n${t.address}`
    : `Push ${plural(g.d.ahead, "commit")} to ${t.to} on ${t.remote}?\n\n${t.address}`)) return;
  $("gpush").disabled = true; gsay("Pushing\u2026");
  try {
    const r = await post("git/push", { path: g.path });
    if (!r.ok) { gsay(await errText(r), true); return; }
    const d = await r.json();
    await loadGit(d.new ? `Pushed ${d.branch} to ${d.remote}.` : `Pushed ${plural(d.commits, "commit")} to ${d.remote}/${d.branch}.`);
  } finally { $("gpush").disabled = false; }
};
$("gpull").onclick = async () => {
  $("gpull").disabled = true; gsay("Pulling\u2026");
  try {
    const r = await post("git/pull", { path: GIT.path });
    if (!r.ok) { gsay(await errText(r), true); return; }
    const d = await r.json();
    await loadGit(d.changed ? `Pulled ${plural(d.commits, "new commit")}, now at ${d.id.slice(0, 7)}.` : "Already up to date.");
    refresh();
  } finally { $("gpull").disabled = false; }
};

function hideMenu() { $("ctx").hidden = true; }
function showMenu(x, y, items) {
  const m = $("ctx");
  m.replaceChildren();
  for (const it of items) {
    if (it === "-") { m.appendChild(document.createElement("hr")); continue; }
    const d = document.createElement("div");
    d.textContent = it[0];
    d.onclick = () => { hideMenu(); it[1](); };
    m.appendChild(d);
  }
  m.hidden = false;
  m.style.left = Math.min(x, innerWidth - 220) + "px";
  m.style.top = Math.max(4, Math.min(y, innerHeight - m.offsetHeight - 8)) + "px";
}
$("main").addEventListener("contextmenu", (e) => {
  e.preventDefault();
  const tr = e.target.closest("tr");
  if (tr) {
    const ent = S.view[+tr.dataset.i];
    if (!S.sel.has(ent.name)) { S.sel = new Set([ent.name]); S.anchor = +tr.dataset.i; paintSel(); }
    const sel = selected(), one = sel.length === 1;
    const items = [];
    if (one) items.push(["Open", () => openEntry(sel[0])]);
    if (one && sel[0].type === "file") items.push(["Edit", () => openEditor(sel[0].name)], ["Download", () => download(sel[0].name)], ["Copy download link", () => copyLink(sel[0].name)], ["Share by link\u2026", openShare]);
    if (one && sel[0].type === "file") items.push(["Versions\u2026", async () => { await openEditor(sel[0].name); if ($("editor").open && !$("ehistbtn").hidden) openHistory(); }]);
    if (sel.length === 2 && sel.every((e) => e.type === "file")) items.push(["Compare these two\u2026", compareSel]);
    if (one && sel[0].type === "file") items.push([cmpReady(sel[0].name) ? `Compare with ${CMPPICK.path.split("/").pop()}\u2026` : "Compare with another file", compareSel]);
    items.push("-", ["Cut", () => clipSet("cut")], ["Copy", () => clipSet("copy")]);
    if (S.clip && S.clip.user === S.user && one && isDirEntry(sel[0])) items.push(["Paste into folder", async () => { await go(join(S.path, sel[0].name)); paste(); }]);
    items.push("-");
    if (one) items.push(["Rename", renameSel]);
    items.push(["Compress\u2026", compressSel]);
    if (one && isArchive(sel[0])) items.push(["Extract\u2026", () => extractOne(sel[0])]);
    items.push(["Delete", deleteSel], "-");
    if (one) items.push(["Properties", () => props(sel[0].name)]);
    showMenu(e.clientX, e.clientY, items);
  } else {
    S.sel.clear(); paintSel();
    const items = [["New folder", () => newItem("folder")], ["New file", () => newItem("file")], ["Upload\u2026", () => $("picker").click()], "-"];
    if (S.clip && S.clip.user === S.user) items.push(["Paste", paste]);
    items.push(["Refresh", refresh], "-", ["Properties", () => props(null)]);
    showMenu(e.clientX, e.clientY, items);
  }
});
document.addEventListener("click", hideMenu);
window.addEventListener("blur", hideMenu);

/* keyboard */
document.addEventListener("keydown", (e) => {
  if ($("explorer").hidden || e.target.closest("input, textarea, select, dialog")) return;
  const mod = e.ctrlKey || e.metaKey, k = e.key.toLowerCase();
  if (e.key === "Delete") { e.preventDefault(); deleteSel(); }
  else if (e.key === "F2") { e.preventDefault(); renameSel(); }
  else if (e.key === "Enter" && S.sel.size === 1) { const [x] = selected(); if (x) openEntry(x); }
  else if (mod && k === "a") { e.preventDefault(); S.sel = new Set(S.view.map((x) => x.name)); paintSel(); }
  else if (mod && k === "c") { e.preventDefault(); clipSet("copy"); }
  else if (mod && k === "x") { e.preventDefault(); clipSet("cut"); }
  else if (mod && k === "v") { e.preventDefault(); paste(); }
  else if (e.key === "Backspace" || (e.altKey && e.key === "ArrowUp")) { e.preventDefault(); up(); }
  else if (e.altKey && e.key === "ArrowLeft") { e.preventDefault(); back(); }
  else if (e.altKey && e.key === "ArrowRight") { e.preventDefault(); fwd(); }
  else if (e.key === "Escape") { S.sel.clear(); paintSel(); hideMenu(); }
});

/* 7.9.129: the File manager on the phone, on or off */
async function loadPhoneSwitch() {
  const r = await A("/api/fs/phones");
  if (!r.ok) return;
  $("phonefiles").checked = !!(await r.json()).enabled; $("phonebox").hidden = false;
}
$("phonefiles").onchange = async () => {
  const box = $("phonefiles"), want = box.checked;
  if (want && !confirm("Let administrators' phones open and change files on this server?\n\nEach phone still needs the password of a Linux account, and that account's rights decide what it can reach.")) { box.checked = false; return; }
  box.disabled = true; $("phonemsg").textContent = "";
  try {
    const r = await A("/api/fs/phones", { method: "PUT", headers: JSON_H, body: JSON.stringify({ enabled: want }) });
    if (!r.ok) { box.checked = !want; $("phonemsg").textContent = await errText(r); }
  } catch (e) { box.checked = !want; $("phonemsg").textContent = "Could not reach the panel."; }
  box.disabled = false;
};
loadPhoneSwitch();

/* start */
(async () => {
  const r = await A("/api/fs/accounts");
  S.accounts = r.ok ? await r.json() : [];
  let first = S.accounts[0];
  try { const last = localStorage.getItem("fsUser"); const m = S.accounts.find((a) => a.user === last); if (m) first = m; } catch (e) {}
  // 7.9.130: from the Deploys page: #user=...&path=...&git=d opens that repository's Deploy tab
  const want = new URLSearchParams(location.hash.slice(1)), wu = want.get("user") || "", wp = want.get("path") || "";
  if (wu && wp.startsWith("/")) {
    history.replaceState(null, "", location.pathname);
    const a = S.accounts.find((x) => x.user === wu);
    if (a) { await enter(a.user, wp); await openGit(wp); if (GIT.d && GIT.d.repo) gitTab("d"); return; }
    if (!first) { showLogin(`Connect as ${wu} to open ${wp}.`); $("luser").value = wu; $("lpass").focus(); return; }
  }
  if (first) enter(first.user, first.home);
  else showLogin("");
})();
