const $ = (id) => document.getElementById(id);
async function api(path, opts) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  return r;
}
async function errText(r) {
  try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {}
  return "Request failed (" + r.status + ")";
}
function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
const when = (s) => new Date(s * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
const KIND = { memory: "Out of memory", lockup: "Processor stuck", hung: "Task blocked", kernel: "Kernel error", disk: "Disk error" };
let S = null, busy = false;

async function load() {
  const r = await api("/api/hangguard");
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  S = await r.json();
  draw();
}

async function flip(item, on, done) {
  if (busy) return;
  busy = true; $("err").textContent = ""; $("msg").textContent = "Working…";
  try {
    const r = await api("/api/hangguard/" + item, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ on }) });
    if (!r.ok) { $("err").textContent = await errText(r); $("msg").textContent = ""; return false; }
    S = await r.json(); $("msg").textContent = done; draw();
    return true;
  } finally { busy = false; }
}

function card(title, state, text, extra, button) {
  const c = el("div", undefined, "hcard");
  const h = el("h2", title);
  const st = el("span", state[1], "state " + state[0]);
  h.append(st);
  c.append(h);
  for (const t of [].concat(text)) { const p = el("p", undefined, "muted"); p.textContent = t; c.append(p); }
  if (extra) c.append(extra);
  if (button) { const row = el("div", undefined, "row"); row.append(button); c.append(row); }
  return c;
}
function btn(label, fn, cls) { const b = el("button", label); if (cls) b.className = cls; b.onclick = fn; return b; }

function draw() {
  const s = S, cards = $("cards");
  cards.replaceChildren();
  // how the last boot ended
  const lb = s.last_boot || {}, v = s.verdict, lc = $("lastcard");
  lc.hidden = false;
  lc.classList.toggle("bad", !!v);
  $("signs").replaceChildren(); $("lastacts").replaceChildren();
  if (v) {
    $("lasttitle").textContent = v.title;
    $("lastdetail").textContent = `It stopped at about ${when(v.end)} and started again at ${when(v.start)}. ` + v.detail;
    for (const g of (lb.signs || []).slice(-8)) {
      const li = el("li"); li.append(el("b", KIND[g.kind] + " "), el("span", when(g.t) + ": ", "muted"), el("code", g.m)); $("signs").append(li);
    }
    const a = el("a", "Logs for the last minutes before it stopped"); a.className = "button";
    a.href = "/logs.html?" + new URLSearchParams({ start: v.end - 600, end: v.end + 60 });
    $("lastacts").append(a);
  } else if (lb.known) {
    $("lasttitle").textContent = "The last boot ended cleanly";
    $("lastdetail").textContent = `It was shut down or restarted properly, and this one started at ${when(s.boot)}. The journal holds ${lb.boots} boots.`;
  } else {
    $("lasttitle").textContent = "How the last boot ended is not known";
    $("lastdetail").textContent = s.journal.kept
      ? `The journal holds only this boot so far (started ${when(s.boot)}). After the next restart this will say how it ended.`
      : `This server keeps its log only until it restarts, so the log of the last boot is gone. Turn on "Keep the log across restarts" below.`;
  }

  const admin = true;   // the server refuses non-administrators; the buttons then say so
  // earlyoom
  const eo = s.earlyoom;
  const small = s.memory_mb && s.memory_mb < 4096;
  cards.append(card("Free memory before the server freezes (earlyoom)",
    !eo.installed ? ["na", "not installed"] : eo.active ? ["on", "on"] : ["off", "off"],
    ["When memory and swap are almost full, earlyoom ends the program using the most memory, instead of letting the whole server slow to a stop. " +
     "It never chooses SSH, systemd, nginx, the panel, the VPN or the container engines. What it ends is written to the journal.",
     `This server has ${s.memory_mb} MB of memory and ${s.swap_mb} MB of swap.` + (small ? " On a small server like this, it is the most useful protection here." : "")],
    null,
    !eo.installed ? null : admin && btn(eo.active ? "Turn off" : "Turn on", () => flip("earlyoom", !eo.active, eo.active ? "earlyoom is off." : "earlyoom is on."), eo.active ? "" : "primary")));
  if (!eo.installed) cards.lastChild.append(el("p", "Install it first: sudo apt install earlyoom (Fedora and the RHEL family: sudo dnf install earlyoom). New panel installs bring it along.", "muted"));

  // restart after a kernel crash
  const rs = s.restart, vals = rs.values;
  cards.append(card("Restart by itself after a kernel crash",
    rs.on ? ["on", "on"] : ["off", "off"],
    ["If the kernel crashes, or a processor gets stuck inside it, the server restarts after 10 seconds instead of staying frozen until someone restarts it.",
     `Now: kernel.panic = ${vals["kernel.panic"]}, kernel.panic_on_oops = ${vals["kernel.panic_on_oops"]}, kernel.softlockup_panic = ${vals["kernel.softlockup_panic"] ?? "not in this kernel"}. These are kept on the Kernel settings page.`],
    null,
    btn(rs.on ? "Turn off" : "Turn on", () => flip("restart", !rs.on, rs.on ? "The server no longer restarts by itself after a crash." : "The server now restarts by itself 10 seconds after a crash."), rs.on ? "" : "primary")));

  // the journal
  const j = s.journal;
  cards.append(card("Keep the log across restarts",
    j.kept ? ["on", "on"] : ["off", "off"],
    ["The journal is the server's log. Kept only in memory, it is lost when the server restarts, together with the reason it froze.",
     j.kept ? `It is kept on disk${j.size ? ", " + j.size + " now" : ""}${j.ours ? ", at most 300 MB" : ""}.` : "Kept on disk, it uses at most 300 MB."],
    null,
    j.kept && !j.ours && !s.made_dir ? null
      : btn(j.kept ? "Turn off" : "Turn on", () => {
          if (j.kept && s.made_dir && !confirm("Turn off, and delete the saved logs of earlier boots? This boot's log stays in memory.")) return;
          flip("journal", !j.kept, j.kept ? "The log is kept in memory only." : "The log is now kept across restarts.");
        }, j.kept ? "" : "primary")));
  if (j.kept && !j.ours && !s.made_dir) cards.lastChild.append(el("p", "This server keeps it by its own settings.", "muted"));

  // swap and the watchdog: shown, set elsewhere
  const sw = el("a", "Swap page"); sw.href = "/swap.html"; sw.className = "button";
  cards.append(card("Swap", s.swap_mb > 0 ? ["on", s.swap_mb + " MB"] : ["off", "none"],
    ["Swap is disk space used as extra memory. It is slow, but it gives earlyoom and you time before memory runs out."
     + (s.swap_mb > 0 ? "" : " This server has none: add some on the Swap page, or with: sudo adminpanel-setup swap")], null, sw));
  cards.append(card("Hardware watchdog", s.watchdog.device ? (s.watchdog.runtime ? ["on", "in use"] : ["off", "present"]) : ["na", "none"],
    [s.watchdog.device
      ? "This machine has a watchdog: a timer that restarts it if the system stops resetting it. systemd uses it when RuntimeWatchdogSec is set" + (s.watchdog.runtime ? ` (now ${s.watchdog.runtime}).` : ", which it is not.")
      : "This machine has no hardware watchdog (most cloud servers have none). Restarting after a kernel crash, above, covers much of the same."]));

  const todo = [eo.installed && !eo.active && "earlyoom", !rs.on && "restart", !j.kept && "journal"].filter(Boolean);
  $("all").hidden = todo.length === 0;
  $("all").onclick = async () => {
    for (const t of todo) if (!(await flip(t, true, ""))) return;
    $("msg").textContent = "Everything recommended is on.";
  };
}
load();
