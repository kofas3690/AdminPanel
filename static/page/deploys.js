/* 7.9.130: every deploy on push of this server. What an account's deploys do is read from the journal for everyone listed; the
   rest, and every button, needs this browser session to be connected as that account (the File manager's connection). */
const $ = (id) => document.getElementById(id);
const JSON_H = { "Content-Type": "application/json" };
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
function btn(label, fn, cls) { const b = el("button", label, cls); b.type = "button"; b.onclick = () => fn(b); return b; }
const when = (s) => new Date(s * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
const nameOf = (p) => p.replace(/\/+$/, "").split("/").pop() || "/";
const short = (c) => (c || "").slice(0, 7);
const say = (t, bad) => { $("err").textContent = bad ? t : ""; $("msg").textContent = bad ? "" : t || ""; };
const U = (what, x, more = {}) => "/api/fs/git/deploy" + what + "?" + new URLSearchParams({ user: x.account, ...more });
const post = (what, x, body) => api(U(what, x), { method: "POST", headers: JSON_H, body: JSON.stringify({ path: x.root, ...body }) });

let D = null, SEQ = 0, timer = null, busy = false;
const opened = new Map();            // id -> the time of the run whose output is open, or 0 for just the list of runs
const logs = new Map();            // "id/t" -> its output (a finished run's never changes)

async function load() {
  const n = ++SEQ;
  clearTimeout(timer);
  let r;
  try { r = await api("/api/fs/git/deploy/all"); } catch (e) { if (n === SEQ) { say("Could not reach the panel.", true); plan(); } return; }
  if (n !== SEQ) return;
  if (!r.ok) { say(r.status === 403 ? "Only an administrator can see the deploys." : await errText(r), true); return; }
  D = await r.json();
  if (n !== SEQ) return;
  draw(); plan();
}
function plan() {
  clearTimeout(timer);
  timer = setTimeout(() => { if (document.hidden || busy) plan(); else load(); }, D && D.deploys.some((x) => x.live && x.live.busy) ? 2500 : 20000);
}

/* one word and one sentence for how a deploy is */
function state(x) {
  const v = x.live, r = v ? v.runs[0] : null, k = x.run;
  if (v && !v.there) return ["bad", "Folder gone", "Its folder is not there any more. Remove it if the folder is not coming back."];
  if (v && v.busy) return ["run", "Running", v.now ? `${short(v.now.to)} ${v.now.subject || ""}` : "Looking for new commits."];
  if (!x.on) return ["", "Off", ""];
  if (x.away || (v && v.fetch)) return ["bad", "Can\u2019t reach the remote", x.away || v.fetch];
  if (!k) return ["", "Nothing deployed yet", ""];
  const what = r && r.subject ? `${short(r.to)} ${r.subject}` : x.subject ? `${short(k.to)} ${x.subject}` : short(k.to);
  if (k.ok) return ["ok", "Working", `${what}${what ? ", " : ""}${when(k.t)}`];
  return ["bad", k.step === "undone" ? "Failed, undone" : k.step === "pull" ? "Can\u2019t pull" : "Failed", `${k.why.replace(" -- ", ". It ")}. ${what ? what + ", " : ""}${when(k.t)}`];
}
function next(x) {
  const v = x.live;
  if (!v || !x.on || v.busy || !v.there) return "";
  if (!v.cron) return v.daemon ? "The line in this account\u2019s crontab is gone, so it does not start by itself. Turn it off and on to put it back." : "cron is not running, so it does not start by itself.";
  if (!v.checked) return "";
  const at = v.checked + x.every * 60, left = Math.ceil((at - Date.now() / 1000) / 60);
  return `Looked ${when(v.checked)}. ` + (left > 0 ? `Looks again in about ${plural(left, "minute")}.` : "Looks again within a minute.");
}

function draw() {
  const users = D.accounts.map((a) => a.user), missing = [...new Set(D.deploys.map((x) => x.account))].filter((u) => !users.includes(u));
  const a = $("accs");
  a.replaceChildren();
  if (users.length) a.append(`Connected as ${users.join(", ")}. `);
  for (const u of missing) a.append(btn(`Connect as ${u}\u2026`, () => ask(u)), " ");
  if (missing.length) a.append(el("span", " to use its buttons and read the output."));
  else if (!D.deploys.length) a.append(btn("Connect to an account\u2026", () => ask("")), " ", el("span", "Deploys set up before this version show after you connect once."));
  for (const x of D.accounts) if (x.error) say(`${x.user}: ${x.error}`, true);
  const keep = [...document.querySelectorAll(".dep pre")].map((p) => [p.dataset.k, p.scrollTop]);
  $("list").replaceChildren(...D.deploys.map(card));
  for (const [k, t] of keep) { const p = document.querySelector(`.dep pre[data-k="${k}"]`); if (p) p.scrollTop = t; }
  if (!D.deploys.length) $("list").append(el("p", "No deploys are set up.", "muted"));
}

function card(x) {
  const [cls, word, text] = state(x), v = x.live, c = el("section", undefined, "dep " + cls), h = el("h2", nameOf(x.root));
  h.append(el("span", word, "state " + cls)); c.append(h);
  c.append(el("p", `${x.root} \u00b7 ${x.branch} \u00b7 as ${x.account}${x.service ? " \u00b7 restarts " + x.service : ""}`, "where"));
  if (text) c.append(el("p", text));
  const nx = next(x);
  if (nx) c.append(el("p", nx, "muted"));
  if (v && v.held) c.append(el("p", `It went back, so ${short(v.held)} is held until there is another commit.`, "muted"));
  if (!v) return c;
  const row = el("div", undefined, "row"), off = v.busy || busy;
  if (v.there) {
    row.append(btn("Look now", (b) => run(x, {}, b)), btn("Run again\u2026", (b) => run(x, { again: true }, b)));
    if (v.held) row.append(btn("Deploy it anyway", (b) => run(x, { release: true }, b)));
    row.append(btn(x.on ? "Turn off" : "Turn on", (b) => flip(x, b)));
    if (v.runs.length) row.append(btn(opened.has(x.id) ? "Hide runs" : `Runs (${v.runs.length})`, () => { if (opened.has(x.id)) opened.delete(x.id); else opened.set(x.id, 0); draw(); }));
    const s = el("a", "Settings"); s.href = "/files.html#" + new URLSearchParams({ user: x.account, path: x.root, git: "d" }); row.append(s);
  } else row.append(btn("Remove\u2026", (b) => remove(x, b), "danger"));
  for (const b of row.querySelectorAll("button")) if (!/^(Hide runs|Runs )/.test(b.textContent)) b.disabled = off;
  c.append(row);
  if (opened.has(x.id) && v.there) c.append(...runs(x));
  return c;
}

function runs(x) {
  const v = x.live, ul = el("ul", undefined, "runs"), t = opened.get(x.id), all = v.busy && v.now ? [{ ...v.now, live: true }, ...v.runs] : v.runs, out = [ul];
  for (const r of all) {
    const li = el("li"), word = r.live ? "Running now" : r.ok ? "Worked" : r.back && r.back.ok ? "Failed, undone" : r.cleared ? "Was in the way" : "Failed";
    const s = el("span", `${r.to ? short(r.to) + " " : ""}${r.subject || (r.step === "pull" ? r.why : "")}`);
    li.append(s, el("span", word, r.live ? "muted" : r.ok ? "ok" : "crit"), el("span", when(r.t), "muted"));
    if (r.live || r.log) li.append(btn(t === r.t ? "Hide output" : "Output", () => { opened.set(x.id, t === r.t ? 0 : r.t); draw(); }));
    if (r.ok && r.to && r.to !== v.head && !v.busy) li.append(btn("Go back to it\u2026", (b) => run(x, { back: r.to }, b)));
    ul.append(li);
    if (t === r.t && (r.live || r.log)) {
      const k = `${x.id}/${r.t}`, p = el("pre", logs.get(k) || "Loading\u2026"); p.dataset.k = k;
      ul.append(p);
      if (r.live || !logs.has(k)) output(x, r, k, p);
    }
  }
  return out;
}
async function output(x, r, k, p) {
  const q = await api(U("/log", x, { path: x.root, t: r.t })), text = q.ok ? (await q.json()).log : await errText(q);
  if (q.ok) { if (r.live) logs.delete(k); else logs.set(k, text); }
  const now = p.isConnected ? p : document.querySelector(`.dep pre[data-k="${k}"]`);
  if (now) { now.textContent = text; if (r.live) now.scrollTop = now.scrollHeight; }
}

/* a button: one at a time; a lost connection offers to connect again */
async function act(x, b, doing, fn, done) {
  if (busy) return;
  busy = true; b.disabled = true; say(doing);
  try {
    const r = await fn();
    if (!r.ok) {
      const t = await errText(r);
      say(t, true);
      if (r.status === 409 && t.endsWith("Connect again.")) ask(x.account);
      return;
    }
    say(done);
  } catch (e) { say("Could not reach the panel.", true); } finally { busy = false; load(); }
}
function run(x, how, b) {
  if (how.again && !confirm(`Run the command${x.service ? " and restart " + x.service : ""} for the commit that is here now, even if there is nothing new?`)) return;
  if (how.back && !confirm(`Go back to ${short(how.back)}? The branch here moves back to it, then the command and the restart run again. Newer commits stay on the remote and are held: they are not pulled until someone pushes another one. What the command changed elsewhere, such as a database, is not undone.`)) return;
  act(x, b, how.again || how.back ? "Starting\u2026" : "Looking for new commits\u2026", async () => {
    const r = await post("/run", x, how);
    if (r.ok) { if (how.again || how.back) opened.set(x.id, 0); await new Promise((ok) => setTimeout(ok, 1200)); }
    return r;
  }, how.again || how.back ? `Started: ${nameOf(x.root)}.` : `Looked for new commits of ${nameOf(x.root)}.`);
}
const flip = (x, b) => act(x, b, x.on ? "Turning it off\u2026" : "Turning it on\u2026", () => post("/switch", x, { on: !x.on }), `${nameOf(x.root)} is ${x.on ? "off" : "on"}.`);
function remove(x, b) {
  if (!confirm(`Remove the deploy of ${x.root}? Its settings, its history and its sudo rule go.`)) return;
  act(x, b, "Removing\u2026", () => post("/remove", x, {}), "Removed.");
}

function ask(user) {
  $("conn").hidden = false; $("cuser").value = user; $("cpass").value = "";
  $(user ? "cpass" : "cuser").focus();
}
$("ccancel").onclick = () => { $("conn").hidden = true; $("cpass").value = ""; };
$("conn").addEventListener("submit", async (e) => {
  e.preventDefault();
  const user = $("cuser").value.trim(), password = $("cpass").value;
  $("cpass").value = ""; $("cgo").disabled = true; say("Connecting\u2026");
  try {
    const r = await api("/api/fs/connect", { method: "POST", headers: JSON_H, body: JSON.stringify({ user, password }) });
    if (!r.ok) { say(await errText(r), true); $("cpass").focus(); return; }
    $("conn").hidden = true; say("");
    await load();
  } catch (e2) { say("Could not reach the panel.", true); } finally { $("cgo").disabled = false; }
});
document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
load();
