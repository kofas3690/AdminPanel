const $ = (id) => document.getElementById(id);
let current = "";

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
async function post(path, body) {
  $("err").textContent = ""; $("msg").textContent = "";
  const r = await api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) { $("err").textContent = await errText(r); return null; }
  return r.json();
}

function draw(d) {
  const tb = $("rows"); tb.replaceChildren();
  $("other").textContent = d.other_lines ? d.other_lines + " other line(s) in the file are not keys this page understands and are left untouched. They are not shown here." : "";
  if (!d.keys.length) { const tr = el("tr"), td = el("td", "No keys. This account can only sign in with a password.", "muted"); td.colSpan = 5; tr.append(td); tb.append(tr); }
  for (const k of d.keys) {
    const tr = el("tr");
    const type = el("td", k.type + (k.bits ? " " + k.bits : ""));
    if (k.weak) { type.append(el("div", "Weak: " + k.weak, "crit")); }
    const from = (k.from || []).length ? (k.from.join(", ") === "127.0.0.1, ::1" ? "this server only (the panel)" : k.from.join(", ")) : "anywhere";
    const wtd = el("td", from, k.from && k.from.length ? "ok" : "");
    if (k.options) wtd.title = k.options;
    tr.append(type, el("td", k.fingerprint, "fp"), el("td", k.comment), wtd);
    const td = el("td");
    if (!(k.from || []).length) {                    // 6.91.0: a key that only the panel uses can be limited to this server itself
      const lim = el("button", "Only from this server");
      lim.title = "It then works only from 127.0.0.1 (the panel's Terminal and Files), not from other computers";
      lim.onclick = async () => {
        if (!confirm("Limit this key of " + current + " to this server itself? It then works only for the panel's Terminal and Files, " +
          "not from other computers (also not from your own PC). Undo by removing it and adding it again.")) return;
        lim.disabled = true;
        if (await post("/api/authkeys/restrict", { user: current, fingerprint: k.fingerprint })) $("msg").textContent = "The key now works only from this server.";
        load();
      };
      td.append(lim, " ");
    }
    const b = el("button", "Remove");
    b.onclick = async () => {
      if (!confirm("Remove this key from " + current + "? Whoever uses it can no longer sign in with it.")) return;
      b.disabled = true;
      if (await post("/api/authkeys/remove", { user: current, fingerprint: k.fingerprint })) $("msg").textContent = "Key removed.";
      load();
    };
    td.append(b); tr.append(td); tb.append(tr);
  }
}

// 6.91.0: what SSH relies on for this account, and what to fix
async function loadHealth() {
  const box = $("health");
  const r = await api("/api/authkeys/health?name=" + encodeURIComponent(current));
  if (!r.ok) { box.hidden = true; return; }
  const h = await r.json();
  box.replaceChildren(el("h3", "Checks for " + current));
  const perms = el("p", `Home folder ${h.home_mode}, .ssh ${h.ssh_mode || "–"}, authorized_keys ${h.authorized_keys_mode || "–"}.`, "muted");
  box.append(perms);
  if (!h.problems.length) { box.append(el("p", "Nothing to fix: the permissions are as SSH wants them, no key is weak, and no login key's private half is kept here without a passphrase.", "ok")); box.hidden = false; return; }
  const ul = el("ul");
  for (const p of h.problems) {
    const li = el("li", p.text, p.level === "fail" ? "crit" : "warn");
    if (p.what === "private" && p.file) {
      const del = el("button", "Delete it from this server");
      del.onclick = async () => {
        if (!confirm("Delete ~/.ssh/" + p.file + " (and " + p.file + ".pub) of " + current + "? Make sure you have a copy on your own computer first: " +
          "the key keeps signing in, but only from where its private half is.")) return;
        del.disabled = true;
        if (await post("/api/authkeys/delete-private", { user: current, file: p.file })) $("msg").textContent = "Deleted ~/.ssh/" + p.file + ".";
        load();
      };
      li.append(" ", del);
    }
    ul.append(li);
  }
  box.append(ul);
  if (h.problems.some((p) => ["home", "ssh", "authorized_keys"].includes(p.what))) {
    const fix = el("button", "Fix permissions");
    fix.title = "Home folder: no access for other accounts, not writable by its group (750). .ssh 700, authorized_keys 600.";
    fix.onclick = async () => {
      if (!confirm("Set the permissions of " + current + "'s home folder to 750 (other accounts cannot look inside), .ssh to 700 and authorized_keys to 600? " +
        "A web server that serves files from inside this home folder would no longer reach them.")) return;
      fix.disabled = true;
      if (await post("/api/authkeys/fixperms", { user: current })) $("msg").textContent = "Permissions fixed.";
      load();
    };
    box.append(fix);
  }
  box.hidden = false;
}

async function load() {
  if (!current) return;
  loadHealth();
  const r = await api("/api/authkeys?name=" + encodeURIComponent(current));
  if (!r.ok) { $("err").textContent = await errText(r); $("rows").replaceChildren(); return; }
  draw(await r.json());
}

async function init() {
  const r = await api("/api/authkeys/users");
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  const users = (await r.json()).users, sel = $("user");
  for (const u of users) { const o = el("option", u); o.value = u; sel.append(o); }
  if (!users.length) { $("msg").textContent = "No accounts that can sign in over SSH were found. Create one on the Users page."; $("addform").hidden = true; return; }
  const want = new URLSearchParams(location.search).get("user");
  if (want && users.includes(want)) sel.value = want;
  current = sel.value; load();
}
$("user").onchange = () => { current = $("user").value; $("msg").textContent = ""; load(); };
$("addform").onsubmit = async (e) => {
  e.preventDefault();
  const res = await post("/api/authkeys/add", { user: current, key: $("key").value });
  if (res) { $("key").value = ""; $("msg").textContent = "Key added (" + res.fingerprint + ")."; }
  load();
};
init();
