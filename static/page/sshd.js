const $ = (id) => document.getElementById(id);

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  return r;
}
async function errText(r) {
  try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {}
  if (r.status === 422) return "That value is not valid.";
  return "Request failed (" + r.status + ")";
}
function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }

async function post(path, body, done) {
  $("err").textContent = ""; $("msg").textContent = "";
  const r = await api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  $("msg").textContent = done; load();
}

function control(s) {
  const td = el("td");
  if (s.readonly) { td.append(el("span", "read only", "muted")); return td; }
  if (s.current === null) { td.append(el("span", "not reported", "muted")); return td; }
  let inp;
  if (s.choices) {
    inp = el("select");
    for (const c of s.choices) { const o = el("option", c); o.value = c; inp.append(o); }
    if (s.choices.includes(s.current)) inp.value = s.current;
  } else {
    inp = el("input"); inp.type = "number"; inp.min = s.min; inp.max = s.max; inp.value = s.current;
  }
  const set = el("button", "Set");
  set.onclick = () => {
    const v = String(inp.value).trim();
    if (v === "") { $("err").textContent = "Enter a value."; return; }
    set.disabled = true;
    post("/api/sshd/set", { key: s.key, value: v }, "Set " + s.key + " to " + v + ". The SSH service was reloaded.").finally(() => { set.disabled = false; });
  };
  td.append(inp, " ", set);
  if (s.saved !== null) {
    const f = el("button", "Forget");
    f.onclick = () => post("/api/sshd/forget", { key: s.key }, "Removed the saved value of " + s.key + ". The SSH service was reloaded.");
    td.append(" ", f);
  }
  return td;
}

// 6.91.0: old SHA-1 RSA signatures ("ssh-rsa"), which some guides turn back on for web terminals that do not need it
function drawSha1(x) {
  const box = $("sha1"); box.replaceChildren();
  if (!x) { box.hidden = true; return; }
  box.hidden = false;
  box.append(el("h2", "Old SHA-1 RSA signatures"));
  if (x.accepted) {
    box.append(el("p", "The SSH server accepts old SHA-1 RSA signatures (ssh-rsa)" + (x.files.length ? ", turned on in " + x.files.join(", ") : "") +
      ". SHA-1 is weak, and OpenSSH turned it off by default in version 8.8. Your RSA keys keep working when it is off: every current SSH program, " +
      "and the panel's own Terminal, signs with SHA-2 (rsa-sha2-256 or rsa-sha2-512). Only a very old client or library that knows nothing newer is refused.", "warn"));
    const b = el("button", "Turn SHA-1 off");
    b.onclick = () => { b.disabled = true; post("/api/sshd/sha1", { action: "off" }, "SHA-1 RSA signatures are refused now. The SSH service was reloaded.").finally(() => { b.disabled = false; }); };
    box.append(b);
  } else {
    box.append(el("p", "The SSH server refuses old SHA-1 RSA signatures. RSA keys work with SHA-2." +
      (x.managed && x.files.length ? " (" + x.files.join(", ") + " would turn them on; this page's own file overrides it.)" : ""), "ok"));
    if (x.managed) {
      const f = el("button", "Forget");
      f.title = "Stop overriding: the other files decide again";
      f.onclick = () => post("/api/sshd/sha1", { action: "forget" }, "This page no longer refuses SHA-1 RSA. The SSH service was reloaded.");
      box.append(f);
    }
  }
}

function draw(d) {
  $("file").textContent = d.file;
  drawSha1(d.rsa_sha1);
  $("keys").textContent = d.key_users.length
    ? "Accounts with an SSH key: " + d.key_users.join(", ") + "."
    : "No account has an SSH key yet, so passwords cannot be turned off. Add one on the SSH keys page.";
  const tb = $("rows"); tb.replaceChildren();
  for (const s of d.settings) {
    const tr = el("tr"), k = el("td"); k.append(el("code", s.key));
    const cur = el("td", s.current === null ? "–" : s.current);
    if (s.recommended !== null && s.current !== null) cur.className = s.recommended === s.current ? "ok" : "warn";
    tr.append(k, el("td", s.description, "desc"), cur, el("td", s.saved === null ? "–" : s.saved),
              el("td", s.recommended === null ? "–" : s.recommended), control(s));
    tb.append(tr);
  }
}

async function load() {
  const r = await api("/api/sshd");
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  draw(await r.json());
}
load();
