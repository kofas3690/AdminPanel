/* 7.9.22: the phone app's Approvals in the web panel (the same API, /api/mobile/v1/approvals) */
const $ = (id) => document.getElementById(id);
const API = "/api/mobile/v1/approvals";
async function api(path, opts) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  return r;
}
async function errText(r) {
  try { const j = await r.json(); const d = j.detail || (j.error && j.error.message); if (typeof d === "string") return d; } catch (e) {}
  if (r.status === 403) return "Only an administrator can do this.";
  return "Request failed (" + r.status + ")";
}
function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
function key() {                                        // one Idempotency-Key per action: a double click runs it once
  const a = new Uint8Array(16); crypto.getRandomValues(a);
  return "web-" + Array.from(a, (b) => b.toString(16).padStart(2, "0")).join("");
}
function when(t) { return t ? new Date(t * 1000).toLocaleString() : ""; }
function left(s) { return s >= 60 ? Math.floor(s / 60) + " min " + (s % 60) + " s" : s + " s"; }
const STATE = { done: ["Approved and done", "ok"], failed: ["Approved, but it failed", "crit"], rejected: ["Rejected", "warn"],
                cancelled: ["Cancelled", "muted"], expired: ["Expired", "muted"], approving: ["Running…", "warn"] };

async function act(path, method, body, done) {
  $("err").textContent = ""; $("msg").textContent = "Working…";
  const r = await api(path, { method, headers: { "Content-Type": "application/json", "Idempotency-Key": key() }, body: JSON.stringify(body || {}) });
  if (!r.ok) { $("msg").textContent = ""; $("err").textContent = await errText(r); }
  else $("msg").textContent = done;
  await load();
}
function button(text, fn, cls) {
  const b = el("button", text, cls); b.type = "button";
  b.onclick = async () => { b.disabled = true; try { await fn(); } finally { b.disabled = false; } };
  return b;
}

function drawPending(list) {
  const box = $("pending"); box.replaceChildren();
  if (!list.length) { box.append(el("p", "Nothing is waiting.", "muted")); return; }
  for (const a of list) {
    const d = el("div", undefined, "apreq");
    d.append(el("h3", a.label));
    d.append(el("div", `Asked by ${a.mine ? "you" : a.requester} at ${when(a.created)} · expires in ${left(a.seconds_left || 0)}`, "muted"));
    if (a.note) d.append(el("p", "“" + a.note + "”", "note"));
    const acts = el("div", undefined, "acts");
    if (a.can_approve) {
      acts.append(button("Approve", () => {
        if (!confirm(`Approve “${a.label}”, asked by ${a.requester}?\n\nIt runs at once, under your name.`)) return;
        return act(`${API}/${a.id}/approve`, "POST", {}, `Approved: ${a.label}.`);
      }, "primary"));
      acts.append(button("Reject", () => act(`${API}/${a.id}/reject`, "POST", {}, `Rejected: ${a.label}.`)));
    } else if (a.mine) {
      acts.append(el("span", "You can't approve your own request: a second administrator has to, from this page or their phone.", "muted"));
    } else {
      acts.append(el("span", "Only an administrator can approve or reject it.", "muted"));
    }
    if (a.can_cancel) acts.append(button("Cancel request", () => act(`${API}/${a.id}/cancel`, "POST", {}, "Request cancelled.")));
    d.append(acts);
    box.append(d);
  }
}

const POLICY = { updates_install: "Installing updates from a phone needs approval", backup_run: "Running a backup from a phone needs approval" };
function drawPolicy(p, admin) {
  const tb = $("policy"); tb.replaceChildren();
  for (const [k, label] of Object.entries(POLICY)) {
    const r = el("tr"), c = el("td"), box = el("input");
    box.type = "checkbox"; box.checked = !!p[k]; box.disabled = !admin; box.id = "pol-" + k;
    box.onchange = () => act(`${API}/policy`, "PUT", { [k]: box.checked }, (box.checked ? "On: " : "Off: ") + label.toLowerCase() + ".");
    const lab = el("label", " " + label); lab.htmlFor = box.id;
    c.append(box, lab); r.append(c); tb.append(r);
  }
  if (!admin) { const r = el("tr"), c = el("td", "Only an administrator can change this.", "muted"); r.append(c); tb.append(r); }
}

function drawRecent(list) {
  const tb = $("recent"); tb.replaceChildren();
  if (!list.length) { const r = el("tr"), c = el("td", "None yet.", "muted"); c.colSpan = 4; r.append(c); tb.append(r); return; }
  for (const a of list) {
    const [word, cls] = STATE[a.state] || [a.state, "muted"];
    const out = el("td"); out.append(el("span", word, cls));
    if (a.decider && a.state !== "cancelled" && a.state !== "expired") out.append(el("span", " by " + a.decider, "muted"));
    if (a.result) out.append(el("div", a.result, "muted"));
    const r = el("tr");
    r.append(el("td", when(a.created)), el("td", a.label), el("td", a.requester), out);
    tb.append(r);
  }
}

let timer;
async function load() {
  clearTimeout(timer);
  const [r, me] = await Promise.all([api(API), api("/api/me")]);
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  const d = (await r.json()).data;
  let admin = false;
  try { const m = await me.json(); admin = (m.role || "admin") === "admin"; } catch (e) {}
  drawPending(d.pending); drawPolicy(d.policy, admin); drawRecent(d.recent);
  timer = setTimeout(load, d.pending.length ? 5000 : 30000);    // the time left counts down; a phone may decide meanwhile
}
load();
