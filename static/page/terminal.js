const TERM_THEMES = {
  dark: { background: "#000000" },
  light: { background: "#ffffff", foreground: "#1f2328", cursor: "#1f2328", cursorAccent: "#ffffff",
    selectionBackground: "#b6d4f5",
    black: "#24292f", red: "#cf222e", green: "#116329", yellow: "#4d2d00", blue: "#0969da",
    magenta: "#8250df", cyan: "#1b7c83", white: "#6e7781",
    brightBlack: "#57606a", brightRed: "#a40e26", brightGreen: "#1a7f37", brightYellow: "#633c01",
    brightBlue: "#218bff", brightMagenta: "#a475f9", brightCyan: "#3192aa", brightWhite: "#8c959f" },
};
/* Text size (6.52.1): A- and A+, or pinch with two fingers on the terminal. Remembered in this browser only
   (localStorage, if it can). A phone starts a little larger. */
const FS_MIN = 8, FS_MAX = 28;
const fsStart = (() => {
  try { const v = parseInt(localStorage.getItem("adminpanel.termFont"), 10); if (v >= FS_MIN && v <= FS_MAX) return v; } catch (e) {}
  return window.innerWidth < 600 ? 15 : 14;
})();
/* 7.9.15: a monospace font with every box-drawing glyph (Kali's prompt is drawn with them), so no character falls
   back to another font of another width; wide ones like the prompt's circled sign are scaled into their cell. */
const TERM_FONT = '"DejaVu Sans Mono", "Liberation Mono", "Noto Sans Mono", "Ubuntu Mono", "Cascadia Mono", Menlo, Consolas, "Courier New", monospace';
const term = new Terminal({ cursorBlink: true, fontSize: fsStart, scrollback: 5000, fontFamily: TERM_FONT,
                            rescaleOverlappingGlyphs: true, theme: TERM_THEMES[AdminTheme.get()] });
window.addEventListener("themechange", (e) => { term.options.theme = TERM_THEMES[e.detail]; });
const fit = new FitAddon.FitAddon();
term.loadAddon(fit);
term.open(document.getElementById("termin"));

/* 7.9.15: the box fills the window down to the command line and keys below it, and the terminal is fitted again
   whenever its box changes size: the window, the browser's zoom, the text size, or the fonts finishing loading.
   Before, only a window resize did, and with the box's padding counted the last row and columns were cut off. */
let fitQueued = false;
function refit() {
  if (fitQueued) return;
  fitQueued = true;
  requestAnimationFrame(() => { fitQueued = false; try { fit.fit(); } catch (e) {} });
}
function layout() {
  const box = document.getElementById("term");
  const below = document.querySelector("#tbar .termline").offsetHeight + document.querySelector("#tbar .termkeys").offsetHeight + 28;
  const h = Math.floor(window.innerHeight - box.getBoundingClientRect().top - below);
  box.style.height = Math.max(320, h) + "px";
  refit();
}
layout();
fit.fit();
if (window.ResizeObserver) new ResizeObserver(refit).observe(document.getElementById("termin"));
if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { term.clearTextureAtlas && term.clearTextureAtlas(); refit(); });

const enc = new TextEncoder();
let ws = null;

function setState(text, connected) {
  document.getElementById("state").textContent = text;
  document.getElementById("connect").disabled = connected;
  document.getElementById("disconnect").disabled = !connected;
  for (const b of document.querySelectorAll("#tbar button:not(.always)")) b.disabled = !connected;
}

/* 7.9.64: a session that survives. With "Keep it running" on, the login runs in tmux, under a name this browser keeps
   for each Linux account (adminpanel-...). Restarting the panel (an update) used to end the shell and whatever ran in
   it; now the shell runs on, and when the connection drops without Disconnect the page waits for the panel to answer
   again and joins the same session (with a password, SSH asks for it again; with a key, choose it again). Connect
   later, from this browser, joins it too. "exit" in it ends it. */
const KEEPS = "adminpanel.termKeeps";
const keepMem = {};                                    // when this browser keeps nothing (private mode)
function keepOn() { const k = document.getElementById("keep"); return !k || k.checked; }
function keepId(user) {
  const fresh = () => { const a = new Uint8Array(8); crypto.getRandomValues(a); return Array.from(a, (b) => (b % 36).toString(36)).join("") + Date.now().toString(36).slice(-4); };
  let all = keepMem;
  try { all = JSON.parse(localStorage.getItem(KEEPS) || "{}") || {}; } catch (e) {}
  if (!/^[a-z0-9]{8,16}$/.test(all[user] || "")) {
    all[user] = fresh().slice(0, 12);
    try { localStorage.setItem(KEEPS, JSON.stringify(all)); } catch (e) { keepMem[user] = all[user]; }
  }
  return all[user];
}
function termUrl(user, auth) {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${location.host}/api/terminal/ws?u=${encodeURIComponent(user)}&cols=${term.cols}&rows=${term.rows}` +
    (auth === "key" ? "&auth=key" : "") + (keepOn() ? "&keep=" + keepId(user) : "");
}
let userClosed = false, rejoinTimer = null;
function stopRejoin() { if (rejoinTimer) { clearTimeout(rejoinTimer); rejoinTimer = null; } }
function rejoin(auth) {                                 // wait for the panel, then join the same session again
  stopRejoin();
  const started = Date.now();
  let wasDown = false;
  const tick = async () => {
    rejoinTimer = null;
    if (ws) return;
    let up = false;
    try { const r = await fetch("/api/system", { cache: "no-store" }); up = r.ok; if (r.status === 401) { location.href = "/login.html"; return; } } catch (e) {}
    if (!up) {
      wasDown = true;
      setState("the panel is restarting… the session keeps running", false);
      if (Date.now() - started < 10 * 60 * 1000) rejoinTimer = setTimeout(tick, 3000);
      else term.write("\r\n[The panel did not come back within 10 minutes. The session still runs: Connect to join it.]\r\n");
      return;
    }
    if (auth === "key") { term.write("\r\n[The panel is back. Choose your key, then Connect, to join the session again.]\r\n"); setState("disconnected", false); return; }
    term.write(wasDown ? "\r\n[The panel is back. Joining the session again…]\r\n" : "\r\n[Joining the session again…]\r\n");
    connect(true);
  };
  rejoinTimer = setTimeout(tick, 1500);
}
/* The socket's events, for a password or a key sign-in (terminal-key.js uses this too). */
function termWire(sock, auth, onOpen) {
  sock.binaryType = "arraybuffer";
  let opened = false, kept = false, why = "";
  ws = sock;
  userClosed = false;
  stopRejoin();
  setState("connecting…", true);
  sock.onopen = () => { opened = true; onOpen && onOpen(); setState("connected", true); term.focus(); };
  sock.onmessage = (e) => {
    if (e.data instanceof ArrayBuffer) { term.write(new Uint8Array(e.data)); return; }
    let m = null;
    try { m = JSON.parse(e.data); } catch (x) { return; }
    if (m && m.type === "end") { why = String(m.why || ""); return; }   // the panel says why it closes (7.9.64)
    if (m && m.type === "session") {
      kept = !!m.kept;
      setState(kept ? "connected · kept running (tmux)" : "connected", true);
      if (keepOn() && !m.tmux) tmsg("tmux is not installed on this server, so this session ends with the connection. To keep sessions running: sudo apt install tmux (Fedora and RHEL: sudo dnf install tmux).");
    }
  };
  sock.onclose = (e) => {
    if (ws === sock) ws = null;
    setState("disconnected", false);
    if (!opened) { term.write("\r\n[could not connect: not logged in, too many terminals open, or the host key file is missing]\r\n"); return; }
    if (!kept) { term.write("\r\n[connection closed]\r\n"); return; }
    if (userClosed) { term.write("\r\n[Disconnected. The session keeps running on the server: Connect to join it again, or type exit in it to end it.]\r\n"); return; }
    if (why === "exit") { term.write("\r\n[connection closed. If you left tmux without exit, the session still runs: Connect to join it again.]\r\n"); return; }
    if (why === "idle") { term.write("\r\n[Closed after 15 minutes without typing. The session keeps running: Connect to join it again.]\r\n"); return; }
    if (why === "signedout") { term.write("\r\n[Signed out of the panel. The session keeps running: sign in, then Connect to join it again.]\r\n"); return; }
    if (why === "ended") { term.write("\r\n[connection closed]\r\n"); return; }
    term.write("\r\n[The connection to the panel was lost. The session keeps running on the server.]\r\n");
    rejoin(auth);
  };
}

function connect(again) {
  if (ws) return;
  const user = document.getElementById("luser").value.trim();
  if (!/^[A-Za-z_][A-Za-z0-9_.-]{0,31}$/.test(user)) { alert("Invalid user name"); return; }
  if (again !== true) term.reset();          // joining again keeps what was on the screen
  fit.fit();
  termWire(new WebSocket(termUrl(user, "password")), "password", () => {
    try { localStorage.setItem("termUser", user); } catch (e) {}
  });
}

/* Copy and paste with the mouse and keys, as in a desktop terminal (7.9.2). Before, a right-click opened the
   browser's own menu, which has no Paste for the terminal.
   - Right-click: with text selected, copies it; with nothing selected, pastes what you copied.
   - Shift+right-click: the browser's own menu, as before.
   - Ctrl+Shift+C copies the selection; Ctrl+Shift+V pastes (the browser's own paste, so it needs no permission).
   Ctrl+C and Ctrl+V still go to the program (Ctrl+C stops it; some programs use Ctrl+V themselves).
   Pasting goes through term.paste(), like the Paste button, so several lines arrive as one paste. */
async function copyText(t) {
  t = t.replace(/\s+$/, "");                               // a selection to the screen's end brings empty lines
  try { await navigator.clipboard.writeText(t); return true; } catch (e) {}
  const box = document.createElement("textarea");           // older browsers, or a refused clipboard
  box.value = t; box.setAttribute("readonly", ""); box.style.position = "fixed"; box.style.opacity = "0";
  document.body.append(box); box.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch (e) {}
  box.remove(); term.focus();
  return ok;
}
async function pasteFromClipboard() {
  if (!ws || ws.readyState !== WebSocket.OPEN) { tmsg("Connect first."); return; }
  let t = null;
  try { t = await navigator.clipboard.readText(); } catch (e) { t = null; }
  if (t === null) {
    tmsg("This browser did not allow reading what you copied. Press Ctrl+Shift+V in the terminal instead, or use the box below.");
    return;
  }
  if (t) { term.paste(t); tmsg(""); }
  term.focus();
}
document.getElementById("term").addEventListener("contextmenu", (e) => {
  if (e.shiftKey) return;                                     // Shift+right-click: the browser's menu
  e.preventDefault();
  const sel = term.getSelection();
  if (sel) {
    copyText(sel).then((ok) => tmsg(ok ? "Copied." : "This browser did not allow copying. Press Ctrl+Shift+C instead."));
    term.clearSelection();
  } else {
    pasteFromClipboard();
  }
});
term.attachCustomKeyEventHandler((e) => {
  if (e.type !== "keydown" || !e.ctrlKey || !e.shiftKey || e.altKey || e.metaKey) return true;
  const k = e.key.toLowerCase();
  if (k === "c") {                                            // copy; never sends Ctrl+C to the program
    e.preventDefault();
    const sel = term.getSelection();
    if (sel) copyText(sel).then((ok) => tmsg(ok ? "Copied." : "This browser did not allow copying."));
    return false;
  }
  if (k === "v") return false;                                // the browser pastes; the terminal takes its paste event
  return true;
});

term.onData((d) => {
  if (ws && ws.readyState === WebSocket.OPEN) ws.send(enc.encode(d));
});

term.onResize(({ cols, rows }) => {
  if (ws && ws.readyState === WebSocket.OPEN)
    ws.send(JSON.stringify({ type: "resize", cols, rows }));
});

window.addEventListener("resize", layout);
/* Start with the account used last time in this browser; empty on a first visit. */
(function () {
  const box = document.getElementById("luser");
  try { box.value = localStorage.getItem("termUser") || ""; } catch (e) {}
  if (!box.value) box.focus();
})();
document.getElementById("connect").onclick = () => connect();
{
  document.getElementById("luser").addEventListener("keydown", (e) => { if (e.key === "Enter") connect(); });
}
document.getElementById("disconnect").onclick = () => { stopRejoin(); if (ws) { userClosed = true; ws.close(); } else setState("disconnected", false); };
{
  const k = document.getElementById("keep");
  if (k) {
    try { const v = localStorage.getItem("adminpanel.termKeepOn"); if (v != null) k.checked = v === "1"; } catch (e) {}
    k.onchange = () => { try { localStorage.setItem("adminpanel.termKeepOn", k.checked ? "1" : "0"); } catch (e) {} };
  }
}

/* Pasting and the keys a phone keyboard lacks (6.48.1). A phone cannot paste into the terminal itself, so:
   - Send: the line typed or pasted in the box below the terminal goes in as if typed, then Enter.
   - Paste: what you copied goes in as if typed (no Enter, so a pasted command can be checked first). term.paste()
     handles several lines and "bracketed paste", so the shell does not run lines one by one while they arrive.
   Nothing is sent while the terminal is not connected. */
const sendRaw = (d) => { if (ws && ws.readyState === WebSocket.OPEN) ws.send(enc.encode(d)); };
const tmsg = (t) => { document.getElementById("tmsg").textContent = t; };
const tline = document.getElementById("tline");
function sendLine() {
  const t = tline.value;
  if (!ws || ws.readyState !== WebSocket.OPEN) { tmsg("Connect first."); return; }
  if (t) term.paste(t);
  sendRaw("\r");
  remember(t);
  tline.value = ""; tmsg("");
  tline.focus();
}
document.getElementById("tsend").onclick = sendLine;
tline.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); sendLine(); } });
document.getElementById("tpaste").onclick = async () => {
  let t = null;
  try { t = await navigator.clipboard.readText(); } catch (e) { t = null; }
  if (t === null) {
    tline.focus();
    tmsg("This browser did not allow reading what you copied. Long-press the box above, choose Paste, then Send.");
    return;
  }
  if (!t) { tmsg("Nothing has been copied."); return; }
  term.paste(t); tmsg(""); term.focus();
};
const KEYS = { tab: "\t", ctrlc: "\x03", esc: "\x1b", enter: "\r" };
const ARROWS = { up: "A", down: "B", right: "C", left: "D" };
for (const b of document.querySelectorAll("#tbar [data-k]")) {
  b.addEventListener("click", () => {
    const k = b.dataset.k;
    if (ARROWS[k]) sendRaw((term.modes && term.modes.applicationCursorKeysMode ? "\x1bO" : "\x1b[") + ARROWS[k]);
    else sendRaw(KEYS[k]);
  });
}

/* ---- text size and pinch (6.52.1) */
function setFont(n) {
  n = Math.max(FS_MIN, Math.min(FS_MAX, Math.round(n)));
  if (n === term.options.fontSize) return;
  term.options.fontSize = n;
  document.getElementById("fsval").textContent = n;
  try { localStorage.setItem("adminpanel.termFont", String(n)); } catch (e) {}
  fit.fit();                       // new columns and rows; the server is told through the usual resize message
}
document.getElementById("fsval").textContent = term.options.fontSize;
document.getElementById("fsdown").onclick = () => setFont(term.options.fontSize - 1);
document.getElementById("fsup").onclick = () => setFont(term.options.fontSize + 1);
(() => {
  const box = document.getElementById("term");
  let d0 = 0, f0 = 0;
  const dist = (t) => Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY);
  box.addEventListener("touchstart", (e) => { if (e.touches.length === 2) { d0 = dist(e.touches); f0 = term.options.fontSize; } }, { passive: true });
  box.addEventListener("touchmove", (e) => {
    if (e.touches.length !== 2 || !d0) return;
    e.preventDefault();             // zoom the terminal's text, not the whole page
    setFont(f0 * dist(e.touches) / d0);
  }, { passive: false });
  box.addEventListener("touchend", (e) => { if (e.touches.length < 2) d0 = 0; }, { passive: true });
})();

/* ---- recent commands (6.52.1): the lines sent with the box, newest first, at most 20. Kept in sessionStorage, so
   only in this tab and gone when it closes; a line that starts with a space is not kept (as in bash). Tapping one
   puts it back in the box; nothing runs until Send. */
const RECENT_KEY = "adminpanel.termRecent", RECENT_MAX = 20;
function recentGet() {
  try { const a = JSON.parse(sessionStorage.getItem(RECENT_KEY) || "[]"); return Array.isArray(a) ? a.filter((x) => typeof x === "string").slice(0, RECENT_MAX) : []; }
  catch (e) { return []; }
}
function recentSet(a) { try { sessionStorage.setItem(RECENT_KEY, JSON.stringify(a)); } catch (e) {} drawRecent(a); }
function remember(line) {
  if (!line || /^\s/.test(line) || line.length > 2000) return;
  recentSet([line, ...recentGet().filter((x) => x !== line)].slice(0, RECENT_MAX));
}
function drawRecent(a) {
  a = a || recentGet();
  document.getElementById("trcount").textContent = a.length;
  const list = document.getElementById("trlist");
  list.replaceChildren();
  for (const line of a) {
    const b = document.createElement("button");
    b.className = "always"; b.textContent = line; b.title = line;
    b.onclick = () => { tline.value = line; tline.focus(); tmsg("Check it, then Send."); };
    list.appendChild(b);
  }
}
document.getElementById("trclear").onclick = () => recentSet([]);
drawRecent();

/* ---- saved snippets (6.53.0): kept on the server for this panel user (GET/POST/DELETE /api/terminal/snippets).
   Tapping one only fills the box; nothing runs until Send. Deleting asks with a second tap, never a browser dialog. */
async function snipErr(r) {
  try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {}
  return "Request failed (" + r.status + ")";
}
function drawSnips(list) {
  document.getElementById("tscount").textContent = list.length;
  const box = document.getElementById("tslist");
  box.replaceChildren();
  for (const s of list) {
    const row = document.createElement("div"); row.className = "tsrow";
    const use = document.createElement("button"); use.className = "always tsuse"; use.title = s.cmd;
    const b = document.createElement("b"); b.textContent = s.name;
    const c = document.createElement("span"); c.textContent = s.cmd;
    use.append(b, c);
    use.onclick = () => { tline.value = s.cmd; tline.focus(); tmsg("Check it, then Send."); };
    const del = document.createElement("button"); del.className = "always"; del.textContent = "Delete"; del.setAttribute("aria-label", "Delete " + s.name);
    del.onclick = async () => {
      if (del.dataset.sure !== "1") { del.dataset.sure = "1"; del.textContent = "Sure?"; setTimeout(() => { del.dataset.sure = ""; del.textContent = "Delete"; }, 4000); return; }
      const r = await fetch("/api/terminal/snippets/" + encodeURIComponent(s.id), { method: "DELETE" });
      if (!r.ok) { tmsg(await snipErr(r)); return; }
      drawSnips((await r.json()).snippets); tmsg("Deleted " + s.name + ".");
    };
    row.append(use, del);
    box.appendChild(row);
  }
}
async function loadSnips() {
  try { const r = await fetch("/api/terminal/snippets"); if (r.ok) drawSnips((await r.json()).snippets); } catch (e) {}
}
document.getElementById("tssave").onclick = async () => {
  const name = document.getElementById("tsname").value.trim(), cmd = tline.value.trim();
  if (!cmd) { tmsg("Type the command in the box first, then give it a name."); tline.focus(); return; }
  if (!name) { tmsg("Give the snippet a name."); document.getElementById("tsname").focus(); return; }
  const r = await fetch("/api/terminal/snippets", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, cmd }) });
  if (!r.ok) { tmsg(await snipErr(r)); return; }
  drawSnips((await r.json()).snippets);
  document.getElementById("tsname").value = ""; tmsg("Saved " + name + ".");
};
loadSnips();
