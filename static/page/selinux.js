/* 7.9.20: the SELinux page (Fedora and the RHEL family) */
const $ = (id) => document.getElementById(id);
async function api(path, opts) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  return r;
}
async function errText(r) {
  try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {}
  if (r.status === 403) return "Only an administrator can change this.";
  return "Request failed (" + r.status + ")";
}
function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
function td(...kids) { const t = el("td"); t.append(...kids); return t; }
function when(t) {
  if (!t) return "";
  const s = Math.max(0, Date.now() / 1000 - t);
  return s < 90 ? "just now" : s < 5400 ? Math.round(s / 60) + " min ago" : s < 129600 ? Math.round(s / 3600) + " h ago" : new Date(t * 1000).toLocaleString();
}
function state(ok) { return ok === true ? el("span", "✓ OK", "ok") : ok === false ? el("span", "✗ Needs a fix", "crit") : el("span", "? Unknown", "muted"); }
function button(text, fn) {
  const b = el("button", text); b.type = "button";
  b.onclick = async () => { b.disabled = true; try { await fn(); } finally { b.disabled = false; } };
  return b;
}
async function post(path, body, done) {
  $("err").textContent = ""; $("msg").textContent = "Working…";
  const r = await api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) { $("msg").textContent = ""; $("err").textContent = await errText(r); return; }
  $("msg").textContent = done; await load(true);
}

function drawMode(d) {
  const m = d.mode;
  $("mode").replaceChildren(el("b", m === "enforcing" ? "Enforcing" : m === "permissive" ? "Permissive" : "Disabled",
                                m === "enforcing" ? "ok" : m === "permissive" ? "warn" : "crit"),
                            document.createTextNode(d.policy ? ` (policy ${d.policy})` : ""));
  const at = d.boot_mode && d.boot_mode !== m ? ` At boot it is ${d.boot_mode} (/etc/selinux/config).` : "";
  $("modehelp").textContent = (m === "enforcing" ? "SELinux refuses what its rules do not allow." :
    m === "permissive" ? "SELinux only reports what it would refuse; nothing is protected. Use it briefly to find what a program needs, then go back to Enforcing." :
    "SELinux is off. It can be turned on only in /etc/selinux/config, with a reboot and a full relabel.") + at;
  const box = $("modebtn"); box.replaceChildren();
  if (m === "enforcing") box.append(button("Permissive until reboot", () => {
    if (!confirm("Make SELinux permissive until the next reboot?\n\nIt then only reports what it would refuse, and protects nothing. Use it briefly, to see whether SELinux is what stops a program, then press Enforcing again.")) return;
    return post("/api/selinux/mode", { mode: "permissive" }, "SELinux is permissive until the next reboot. Go back to Enforcing when you are done.");
  }));
  if (m === "permissive") box.append(button("Enforcing", () => post("/api/selinux/mode", { mode: "enforcing" }, "SELinux is enforcing again.")));
}

function drawNeeds(d) {
  const tb = $("needs"); tb.replaceChildren();
  for (const n of d.needs) {
    const act = el("td");
    if (n.fix) act.append(button(n.fix, () => post("/api/selinux/fix", { item: n.id }, "Done: " + n.title.toLowerCase() + ".")));
    if (n.id === "proxyd" && !n.needed && n.ok === false) act.append(el("div", "Only needed for container ports on the Quick VPN; none yet.", "muted"));
    const r = el("tr");
    r.append(td(state(n.ok)), td(el("b", n.title)), td(el("span", n.about, "muted")), act);
    tb.append(r);
  }
}

function drawFolders(d) {
  const tb = $("folders"); tb.replaceChildren();
  if (!d.folders.length) { const r = el("tr"); const c = td(el("span", "No container uses a folder of this server.", "muted")); c.colSpan = 5; r.append(c); tb.append(r); return; }
  for (const f of d.folders) {
    const act = el("td");
    if (f.can_fix) act.append(button("Label for containers", () => {
      if (!confirm(`Label ${f.path} and everything in it for containers?\n\nContainers can then read and write it; other confined programs (such as the web server) no longer can. It is kept, also after a full relabel.`)) return;
      return post("/api/selinux/relabel", { path: f.path }, `${f.path} is labelled for containers. Restart the container to use it.`);
    }));
    else if (!f.ok && f.why_not) act.append(el("span", "Not changed by the panel: " + f.why_not + ".", "muted"));
    const r = el("tr");
    r.append(td(state(f.ok)), td(el("code", f.path)), td(el("code", f.type)), td(el("span", f.containers.join(", "))), act);
    tb.append(r);
  }
}

function drawDenials(d) {
  $("densrc").textContent = d.source ? `From ${d.source}, the last day or two; the same refusal is counted, not repeated.` :
    "No audit log or kernel log could be read (is auditd running?).";
  const tb = $("denials"); tb.replaceChildren();
  if (!d.denials.length) { const r = el("tr"); const c = td(el("span", "Nothing was refused lately.", "ok")); c.colSpan = 4; r.append(c); tb.append(r); return; }
  for (const x of d.denials) {
    const words = el("td"); words.className = "words";
    words.append(el("div", x.words));
    if (x.path) words.append(el("div", "Path: " + x.path, "muted"));
    if (x.permissive) words.append(el("div", "Only reported (permissive): it was not actually stopped.", "muted"));
    const raw = el("details"); raw.className = "raw"; raw.append(el("summary", "The log line"), el("pre", x.raw)); words.append(raw);
    const act = el("td");
    if (x.fix && x.fix.kind === "switch") for (const n of x.fix.names) act.append(button("Turn on " + n, () => {
      if (!confirm(`Turn on the SELinux switch ${n}?\n\nIt allows more than this one case: every program SELinux knows as ${x.domain} gets what the switch allows. It is kept after a reboot.`)) return;
      return post("/api/selinux/switch", { name: n, on: true }, `${n} is on.`);
    }), " ");
    if (x.fix && x.fix.kind === "need") act.append(el("span", "See What the panel needs.", "muted"));
    if (x.fix && x.fix.kind === "folders") act.append(el("span", "See Folders containers use.", "muted"));
    const r = el("tr");
    r.append(td(el("span", when(x.last))), td(el("span", String(x.count))), words, act);
    tb.append(r);
  }
}

async function load(quiet) {
  if (!quiet) $("msg").textContent = "Reading SELinux… (the logs take a moment)";
  const r = await api("/api/selinux");
  if (!r.ok) { $("msg").textContent = ""; $("err").textContent = await errText(r); return; }
  const d = await r.json();
  if (!quiet) $("msg").textContent = "";
  if (!d.present) { $("none").hidden = false; $("body").hidden = true; return; }
  $("body").hidden = false;
  drawMode(d);
  if (d.mode === "disabled") { $("needs").replaceChildren(); $("folders").replaceChildren(); $("denials").replaceChildren(); return; }
  drawNeeds(d); drawFolders(d); drawDenials(d);
}
load();
