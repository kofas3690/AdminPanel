const $ = (id) => document.getElementById(id);
const clone = (o) => JSON.parse(JSON.stringify(o));
const JSON_H = { "Content-Type": "application/json" };
const NAME_RE = /^[a-z][a-z0-9_.-]{0,14}$/;
const QUICK = "adminvpn";        // Quick VPN's interface: the server ignores what this editor's draft says about it
const split = (s) => String(s).split(/[\s,]+/).filter(Boolean);
const broad = (a) => { const m = String(a).match(/^(.*)\/(\d+)$/); return !!m && Number(m[2]) < (m[1].includes(":") ? 16 : 8); };

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  return r;
}
async function errText(r) {
  try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {}
  return "Request failed (" + r.status + ")";
}
function cell(tr, text, cls) { const td = document.createElement("td"); td.textContent = text; if (cls) td.className = cls; tr.appendChild(td); return td; }
function btn(text, fn, cls) { const b = document.createElement("button"); b.type = "button"; b.textContent = text; b.onclick = fn; if (cls) b.className = cls; return b; }
function fmtBytes(n) { const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0; while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; } return (i ? n.toFixed(1) : Math.round(n)) + " " + u[i]; }
async function copy(t) { try { await navigator.clipboard.writeText(t); } catch (e) { prompt("Copy this:", t); } }

let applied = {}, draft = {}, wginfo = { available: true, public: {} }, PUB = {}, F = null, pendLeft = null;
const isDirty = () => JSON.stringify(draft) !== JSON.stringify(applied);

/* ---------------- live status ---------------- */
function ago(s) {
  if (s < 90) return s + " s ago";
  if (s < 5400) return Math.round(s / 60) + " min ago";
  return Math.round(s / 3600) + " h ago";
}
async function loadStatus() {
  const r = await api("/api/network/wg/status");
  if (!r.ok) return;
  const d = await r.json();
  const box = $("live");
  box.replaceChildren();
  if (!d.interfaces.length) { const p = document.createElement("p"); p.className = "muted"; p.textContent = "No WireGuard interfaces are up."; box.appendChild(p); return; }
  for (const i of d.interfaces) {
    const card = document.createElement("div");
    card.className = "vcard";
    const h = document.createElement("div");
    const strong = document.createElement("strong"); strong.textContent = i.name;
    h.append(strong, "   listening on " + (i.listen_port || "no port") + "   public key ");
    const code = document.createElement("code"); code.textContent = i.public_key; h.appendChild(code);
    h.append(" ", btn("Copy", () => copy(i.public_key)));
    if (!(i.name in applied)) { const m = document.createElement("span"); m.className = "muted"; m.textContent = "   (not managed by the panel)"; h.appendChild(m); }
    card.appendChild(h);
    if (i.peers.length) {
      const t = document.createElement("table");
      const head = document.createElement("tr");
      for (const c of ["Peer", "Endpoint", "Allowed IPs", "Last handshake", "Traffic"]) { const th = document.createElement("th"); th.textContent = c; head.appendChild(th); }
      const thead = document.createElement("thead"); thead.appendChild(head); t.appendChild(thead);
      const tb = document.createElement("tbody");
      for (const p of i.peers) {
        const tr = document.createElement("tr");
        const key = cell(tr, p.public_key.slice(0, 10) + "\u2026"); key.title = p.public_key;
        cell(tr, p.endpoint || "\u2014");
        cell(tr, p.allowed_ips.join("\n"), "addr");
        const age = p.latest_handshake ? d.now - p.latest_handshake : null;
        cell(tr, age === null ? "never" : ago(age), age === null || age > 200 ? "warn" : "");
        cell(tr, "\u2193 " + fmtBytes(p.rx) + "   \u2191 " + fmtBytes(p.tx));
        tb.appendChild(tr);
      }
      t.appendChild(tb); card.appendChild(t);
    }
    box.appendChild(card);
  }
}

/* ---------------- configured interfaces ---------------- */
function renderItems() {
  const body = $("items");
  body.replaceChildren();
  const names = Object.keys(draft).sort();
  if (!names.length) { const tr = document.createElement("tr"); cell(tr, "No VPN interfaces are managed by the panel yet.", "muted"); body.appendChild(tr); }
  for (const n of names) {
    const it = draft[n], tr = document.createElement("tr");
    cell(tr, n); cell(tr, it.addresses.join("\n"), "addr"); cell(tr, it.listen_port || "automatic"); cell(tr, String(it.peers.length));
    const mode = cell(tr, "");
    const g = it.gateway || {};
    const tags = [];
    if (g.forward) tags.push(g.nat ? "gateway + NAT" : "gateway");
    if (it.peers.some((p) => p.full_tunnel)) tags.push("full tunnel");
    for (const t of tags) { const s = document.createElement("span"); s.className = "tag"; s.textContent = t; mode.appendChild(s); }
    const act = document.createElement("td");
    if (n === QUICK) {
      const s = document.createElement("span"); s.className = "muted"; s.textContent = "Managed by Quick VPN above"; act.appendChild(s);
    } else act.append(btn("Edit", () => openForm(n)),
      btn("Remove", () => {
        if (!confirm(`Remove ${n}? Its private key is deleted once you keep the change.`)) return;
        delete draft[n]; renderItems();
      }));
    tr.appendChild(act); body.appendChild(tr);
  }
  $("dirty").textContent = isDirty() ? "Unapplied changes" : "";
}

/* ---------------- the form ---------------- */
function mkInput(value, ph) { const e = document.createElement("input"); e.type = "text"; e.value = value ?? ""; if (ph) e.placeholder = ph; e.autocomplete = "off"; return e; }
function labelled(parent, text, el) { const l = document.createElement("label"); l.append(text, document.createElement("br"), el); parent.appendChild(l); return el; }

function openForm(name) {
  const editing = name !== null;
  F = { name: editing ? name : "", editing,
        item: editing ? clone(draft[name])
          : { key_id: "", listen_port: null, addresses: [], dns: [], mtu: null, peers: [],
              gateway: { forward: false, nat: false, forward_in: false }, bypass: [] } };
  renderForm();
}

function peerCard(p, i) {
  const card = document.createElement("div");
  card.className = "peer";
  const e = (F.els.peers[i] = {});
  const head = document.createElement("div"); head.className = "head";
  const t = document.createElement("strong"); t.textContent = "Peer " + (i + 1);
  head.append(t, btn("Remove peer", () => { syncForm(); F.item.peers.splice(i, 1); renderForm(); }));
  card.appendChild(head);
  e.label = labelled(card, "Label (optional)", mkInput(p.label, "laptop"));
  e.pub = labelled(card, "Public key", mkInput(p.public_key, "the other side's public key"));
  const pk = document.createElement("div"); pk.style.margin = "8px 0";
  pk.append("Preshared key: " + (p.psk_id ? "stored on the server   " : "none   "),
    btn(p.psk_id ? "Replace\u2026" : "Import\u2026", () => importPsk(i)));
  if (p.psk_id) pk.append(btn("Remove", () => { syncForm(); F.item.peers[i].psk_id = ""; renderForm(); }));
  card.appendChild(pk);
  e.endpoint = labelled(card, "Endpoint (host:port; leave empty if the peer connects to you)", mkInput(p.endpoint, "vpn.example.com:51820"));
  e.allowed = labelled(card, "Allowed IPs (networks reachable through this peer, comma-separated)", mkInput((p.allowed_ips || []).join(", "), "10.8.0.1/32"));
  e.keepalive = labelled(card, "Keepalive in seconds (25 is typical behind NAT; empty = off)", mkInput(p.keepalive, "25"));
  const sel = document.createElement("select");
  for (const [v, text] of [["", "No"], ["ipv4", "Yes, IPv4"], ["both", "Yes, IPv4 and IPv6"]]) {
    const o = document.createElement("option"); o.value = v; o.textContent = text; sel.appendChild(o);
  }
  sel.value = p.full_tunnel || "";
  e.ft = labelled(card, "Send all of this server's traffic through this peer (full tunnel). Not available yet: choosing Yes is refused", sel);
  return card;
}

function renderForm() {
  const box = $("form");
  box.replaceChildren(); box.hidden = false;
  const it = F.item;
  it.gateway = it.gateway || { forward: false, nat: false, forward_in: false };
  it.bypass = it.bypass || [];
  F.els = { peers: [] };
  const h = document.createElement("h3"); h.textContent = (F.editing ? "Edit " : "Add ") + "VPN interface"; box.appendChild(h);
  F.els.name = labelled(box, "Interface name", mkInput(F.name, "wg0"));
  F.els.name.readOnly = F.editing;

  const kb = document.createElement("div"); kb.style.margin = "10px 0";
  const kl = document.createElement("div");
  if (it.key_id) {
    kl.append("Private key: stored on the server, never shown.  Public key: ");
    const code = document.createElement("code"); code.textContent = PUB[it.key_id] || "(unknown)"; kl.appendChild(code);
    kl.append(" ", btn("Copy", () => copy(PUB[it.key_id] || "")));
  } else kl.textContent = "No private key yet.";
  kb.appendChild(kl);
  const kbt = document.createElement("div"); kbt.style.marginTop = "6px";
  kbt.append(btn(it.key_id ? "Generate a new key" : "Generate key", genKey), btn("Import a private key\u2026", importPriv));
  kb.appendChild(kbt); box.appendChild(kb);

  F.els.addresses = labelled(box, "Addresses (CIDR, comma-separated)", mkInput((it.addresses || []).join(", "), "10.8.0.2/24"));
  F.els.port = labelled(box, "Listen port (set one on a server; empty = automatic)", mkInput(it.listen_port, "51820"));
  F.els.dns = labelled(box, "DNS servers (optional)", mkInput((it.dns || []).join(", "), ""));
  F.els.mtu = labelled(box, "MTU (optional; 1420 is typical)", mkInput(it.mtu, "1420"));

  const gb = document.createElement("div"); gb.className = "vcard";
  const gh = document.createElement("strong"); gh.textContent = "Gateway (this server routes for its VPN peers). Not available yet: ticking these is refused"; gb.appendChild(gh);
  const mk = (key, text) => {
    const l = document.createElement("label"); const c = document.createElement("input"); c.type = "checkbox";
    c.checked = !!it.gateway[key]; l.append(c, " " + text); gb.appendChild(l); return c;
  };
  F.els.gw = {
    forward: mk("forward", "Let VPN peers reach other networks through this server (IPv4 forwarding)"),
    nat: mk("nat", "Hide VPN peers behind this server's address (NAT)"),
    forward_in: mk("forward_in", "Let other networks start connections to VPN peers"),
  };
  const gn = document.createElement("div"); gn.className = "muted";
  gn.textContent = "Forwarding and NAT between VPN peers and other networks arrive in a later version.";
  gb.appendChild(gn); box.appendChild(gb);
  F.els.bypass = labelled(box, "Networks to keep reachable directly when a peer carries all traffic (comma-separated; your own address is added automatically)",
    mkInput(it.bypass.join(", "), "203.0.113.0/24"));

  const ph = document.createElement("h3"); ph.textContent = "Peers"; box.appendChild(ph);
  it.peers.forEach((p, i) => box.appendChild(peerCard(p, i)));
  const bar = document.createElement("p");
  bar.append(
    btn("Add peer", () => { syncForm(); F.item.peers.push({ label: "", public_key: "", psk_id: "", endpoint: "", allowed_ips: [], keepalive: 25, full_tunnel: "" }); renderForm(); }),
    btn("Generate a peer config\u2026", openPeerDlg),
    btn("Save to draft", saveForm, "primary"),
    btn("Cancel", () => { $("form").hidden = true; F = null; }));
  box.appendChild(bar);
}

function syncForm() {
  if (!F || !F.els) return;
  const e = F.els, it = F.item, num = (s) => (s.trim() === "" ? null : Number(s));
  F.name = e.name.value.trim();
  it.addresses = split(e.addresses.value);
  it.listen_port = num(e.port.value);
  it.dns = split(e.dns.value);
  it.mtu = num(e.mtu.value);
  it.gateway = { forward: e.gw.forward.checked, nat: e.gw.nat.checked, forward_in: e.gw.forward_in.checked };
  it.bypass = split(e.bypass.value);
  it.peers.forEach((p, i) => {
    const x = e.peers[i];
    p.label = x.label.value.trim(); p.public_key = x.pub.value.trim(); p.endpoint = x.endpoint.value.trim();
    p.allowed_ips = split(x.allowed.value); p.keepalive = num(x.keepalive.value); p.full_tunnel = x.ft.value;
  });
}

function saveForm() {
  syncForm();
  const it = F.item;
  if (!NAME_RE.test(F.name)) { alert("Use a short lowercase name such as wg0"); return; }
  if (F.name === QUICK) { alert("The name " + QUICK + " is reserved for Quick VPN. Choose another, such as wg0."); return; }
  if (!F.editing && draft[F.name]) { alert("That name is already in the list"); return; }
  if (!it.key_id) { alert("Generate or import a private key first"); return; }
  if (!it.addresses.length) { alert("Enter at least one address, for example 10.8.0.2/24"); return; }
  for (const v of [it.listen_port, it.mtu, ...it.peers.map((p) => p.keepalive)]) {
    if (Number.isNaN(v)) { alert("A number field contains text"); return; }
  }
  const wide = it.peers.flatMap((p) => p.allowed_ips).filter(broad);
  if (wide.length) { alert("These allowed IPs are too broad to list here:\n\n" + wide.join(", ") + "\n\nTo send all traffic through a peer, use its full-tunnel option instead. Otherwise list specific networks."); return; }
  if (it.peers.some((p) => p.full_tunnel && !p.endpoint)) { alert("A full-tunnel peer needs an endpoint (host:port)."); return; }
  if (it.peers.some((p) => p.full_tunnel) &&
      !confirm("A full tunnel sends ALL of this server's traffic through the VPN.\n\nIf the VPN or the peer is unreachable, this server loses internet access. Your current address and the networks this server is directly connected to stay reachable, and the change reverts by itself unless you keep it.\n\nContinue?")) return;
  draft[F.name] = clone(it);
  $("form").hidden = true; F = null; renderItems();
}

/* ---------------- keys ---------------- */
async function keyOp(op, name, value) {
  const r = await api("/api/network/wg/key", { method: "POST", headers: JSON_H, body: JSON.stringify({ op, name, value: value || "" }) });
  if (!r.ok) { alert(await errText(r)); return null; }
  return r.json();
}
function askSecret(title) {
  return new Promise((resolve) => {
    const dlg = $("secdlg");
    $("sectitle").textContent = title;
    $("secval").value = "";
    const done = (v) => { $("secval").value = ""; if (dlg.open) dlg.close(); resolve(v); };
    $("secok").onclick = () => done($("secval").value.trim());
    $("seccancel").onclick = () => done(null);
    dlg.oncancel = () => { $("secval").value = ""; resolve(null); };
    dlg.showModal();
    $("secval").focus();
  });
}
async function genKey() {
  syncForm();
  if (!NAME_RE.test(F.name)) { alert("Enter the interface name first"); return; }
  if (F.item.key_id && !confirm("Replace the private key? Every peer will need the new public key.")) return;
  const d = await keyOp("generate", F.name);
  if (d) { F.item.key_id = d.id; PUB[d.id] = d.public; renderForm(); }
}
async function importPriv() {
  syncForm();
  if (!NAME_RE.test(F.name)) { alert("Enter the interface name first"); return; }
  const v = await askSecret("Import a private key");
  if (!v) return;
  const d = await keyOp("import-private", F.name, v);
  if (d) { F.item.key_id = d.id; PUB[d.id] = d.public; renderForm(); }
}
async function importPsk(i) {
  syncForm();
  if (!NAME_RE.test(F.name)) { alert("Enter the interface name first"); return; }
  const v = await askSecret("Import a preshared key");
  if (!v) return;
  const d = await keyOp("import-psk", F.name, v);
  if (d) { F.item.peers[i].psk_id = d.id; renderForm(); }
}

/* ---------------- peer config generator ---------------- */
function netOf(cidr) {
  const [ip, lenS] = cidr.split("/"), len = Number(lenS);
  const n = ip.split(".").reduce((a, b) => a * 256 + Number(b), 0);
  const mask = len === 0 ? 0 : (0xFFFFFFFF << (32 - len)) >>> 0;
  const net = (n & mask) >>> 0;
  return [net >>> 24, (net >>> 16) & 255, (net >>> 8) & 255, net & 255].join(".") + "/" + len;
}
const v4Base = () => (F.item.addresses || []).find((a) => /^\d+\.\d+\.\d+\.\d+\/\d+$/.test(a)) || "";
function nextAddress() {
  const base = v4Base();
  if (!base) return "";
  const ip = base.split("/")[0], o = ip.split(".");
  const taken = new Set([ip]);
  for (const p of F.item.peers) for (const a of p.allowed_ips || []) { const m = a.match(/^(\d+\.\d+\.\d+\.\d+)\/32$/); if (m) taken.add(m[1]); }
  for (let i = 2; i < 255; i++) { const c = o[0] + "." + o[1] + "." + o[2] + "." + i; if (!taken.has(c)) return c + "/32"; }
  return "";
}
function openPeerDlg() {
  syncForm();
  if (!NAME_RE.test(F.name)) { alert("Enter the interface name first"); return; }
  if (!F.item.key_id) { alert("Generate or import this interface's private key first"); return; }
  if (!F.item.addresses.length) { alert("Enter this interface's address first, for example 10.8.0.1/24"); return; }
  $("pAddress").value = nextAddress();
  $("pReach").value = "subnet"; $("pNetLabel").hidden = true; $("pNetworks").value = ""; $("pDns").value = "";
  let host = ""; try { host = localStorage.getItem("vpnHost") || ""; } catch (e) {}
  $("pEndpoint").value = host ? host + ":" + (F.item.listen_port || 51820) : "";
  $("pKeep").value = "25"; $("pPsk").checked = true;
  $("perr").textContent = ""; $("presult").hidden = true; $("pform").hidden = false;
  $("peerdlg").showModal();
}
$("pReach").onchange = () => { $("pNetLabel").hidden = $("pReach").value !== "custom"; };
function drawQr(rows) {
  const cv = $("pqr");
  if (!rows) { cv.hidden = true; return; }
  cv.hidden = false;
  const scale = 5, border = 4, n = rows.length;
  cv.width = cv.height = (n + border * 2) * scale;
  const ctx = cv.getContext("2d");
  ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, cv.width, cv.height);
  ctx.fillStyle = "#000";
  rows.forEach((row, y) => { for (let x = 0; x < n; x++) if (row[x] === "1") ctx.fillRect((x + border) * scale, (y + border) * scale, scale, scale); });
}
let peerConf = "";
function wipePeer() {
  peerConf = ""; $("pconf").textContent = "";
  const cv = $("pqr"); cv.getContext("2d").clearRect(0, 0, cv.width, cv.height); cv.width = cv.height = 1;
  $("presult").hidden = true; $("pform").hidden = false;
}
$("peerdlg").addEventListener("close", wipePeer);
$("pcancel").onclick = () => $("peerdlg").close();
$("pdone").onclick = () => $("peerdlg").close();
$("pcopy").onclick = () => copy(peerConf);
$("pdl").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([peerConf], { type: "text/plain" }));
  a.download = (F && F.name ? F.name : "wg") + "-client.conf";
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
$("pgen").onclick = async () => {
  syncForm();
  $("perr").textContent = "";
  const reach = $("pReach").value, base = v4Base();
  let allowed;
  if (reach === "subnet") allowed = base ? [netOf(base)] : [];
  else allowed = [...(base ? [netOf(base)] : []), ...split($("pNetworks").value)];
  const ka = $("pKeep").value.trim();
  const body = { name: F.name, key_id: F.item.key_id, address: $("pAddress").value.trim(), allowed,
    dns: split($("pDns").value), endpoint: $("pEndpoint").value.trim(),
    keepalive: ka === "" ? null : Number(ka), psk: $("pPsk").checked };
  $("pgen").disabled = true;
  const r = await api("/api/network/wg/peer", { method: "POST", headers: JSON_H, body: JSON.stringify(body) });
  $("pgen").disabled = false;
  if (!r.ok) { $("perr").textContent = await errText(r); return; }
  const d = await r.json();
  try { const host = body.endpoint.replace(/:\d+$/, ""); if (host) localStorage.setItem("vpnHost", host); } catch (e) {}
  F.item.peers.push({ label: "device-" + (F.item.peers.length + 1), public_key: d.public_key, psk_id: d.psk_id,
    endpoint: "", allowed_ips: [d.address], keepalive: null, full_tunnel: "" });
  renderForm();
  peerConf = d.conf;
  $("pconf").textContent = d.conf;
  drawQr(d.qr);
  $("pnote").textContent = "";
  $("pform").hidden = true; $("presult").hidden = false;
};

/* ---------------- importing a client config ---------------- */
const IGNORED = ["postup", "postdown", "preup", "predown", "table", "fwmark", "saveconfig"];
function parseConf(text) {
  const out = { iface: {}, peers: [], ignored: [] };
  let cur = null;
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.replace(/#.*$/, "").trim();
    if (!line) continue;
    const sec = line.match(/^\[(Interface|Peer)\]$/i);
    if (sec) { if (sec[1].toLowerCase() === "interface") cur = out.iface; else { cur = {}; out.peers.push(cur); } continue; }
    const kv = line.match(/^([A-Za-z]+)\s*=\s*(.*)$/);
    if (!kv || !cur) continue;
    const k = kv[1].toLowerCase();
    if (IGNORED.includes(k)) out.ignored.push(kv[1]); else cur[k] = kv[2].trim();
  }
  return out;
}
$("importvpn").onclick = () => { $("imperr").textContent = ""; $("impname").value = ""; $("imptext").value = ""; $("impdlg").showModal(); };
$("impcancel").onclick = () => { $("imptext").value = ""; $("impdlg").close(); };
$("impdlg").addEventListener("cancel", () => { $("imptext").value = ""; });
$("impbtn").onclick = async () => {
  const name = $("impname").value.trim(), c = parseConf($("imptext").value);
  $("imperr").textContent = "";
  if (!NAME_RE.test(name)) { $("imperr").textContent = "Enter a short lowercase interface name such as wg0"; return; }
  if (name === QUICK) { $("imperr").textContent = "The name " + QUICK + " is reserved for Quick VPN"; return; }
  if (draft[name]) { $("imperr").textContent = "That name is already in the list"; return; }
  if (!c.iface.privatekey) { $("imperr").textContent = "No PrivateKey was found in the [Interface] section"; return; }
  $("impbtn").disabled = true;
  const k = await keyOp("import-private", name, c.iface.privatekey);
  if (!k) { $("impbtn").disabled = false; return; }
  PUB[k.id] = k.public;
  const item = { key_id: k.id, listen_port: c.iface.listenport ? Number(c.iface.listenport) : null,
    addresses: split(c.iface.address || ""), dns: split(c.iface.dns || "").filter((x) => /^[0-9a-fA-F:.]+$/.test(x)),
    mtu: c.iface.mtu ? Number(c.iface.mtu) : null, peers: [],
    gateway: { forward: false, nat: false, forward_in: false }, bypass: [] };
  let n = 0;
  for (const p of c.peers) {
    n++;
    let psk = "";
    if (p.presharedkey) { const d = await keyOp("import-psk", name, p.presharedkey); if (d) psk = d.id; }
    const allowed = split(p.allowedips || "");
    const full = allowed.some((a) => a === "0.0.0.0/0") ? (allowed.some((a) => a === "::/0") ? "both" : "ipv4") : "";
    item.peers.push({ label: "peer-" + n, public_key: p.publickey || "", psk_id: psk, endpoint: p.endpoint || "",
      allowed_ips: allowed.filter((a) => a !== "0.0.0.0/0" && a !== "::/0"),
      keepalive: p.persistentkeepalive ? Number(p.persistentkeepalive) : null, full_tunnel: full });
  }
  $("imptext").value = "";
  $("impbtn").disabled = false;
  $("impdlg").close();
  F = { name, editing: false, item, els: null };
  renderForm();
  if (c.ignored.length) alert("These settings were ignored for safety: " + [...new Set(c.ignored)].join(", "));
  if (item.peers.some((p) => p.full_tunnel)) alert("This config sends all traffic through the tunnel, so it was imported as a full-tunnel peer. Check the direct networks list before you apply.");
};

/* ---------------- apply / keep / revert ---------------- */
function paintPending() {
  $("pendtext").textContent = pendLeft === null ? ""
    : ` Reverting automatically in ${pendLeft} s unless you keep it.`;
}
function showPending(p) { $("pending").hidden = !p; pendLeft = p ? p.seconds_left : null; paintPending(); }
setInterval(() => { if (pendLeft !== null && pendLeft > 0) { pendLeft--; paintPending(); } }, 1000);

async function loadConfig(forceDraft) {
  let r;
  try { r = await api("/api/network/config"); } catch (e) { return; }
  if (!r.ok) { $("cfgerr").textContent = "Configuration unavailable: " + await errText(r); return; }
  $("cfgerr").textContent = "";
  const d = await r.json();
  wginfo = d.wg || { available: false, public: {} };
  Object.assign(PUB, wginfo.public);
  $("nowg").hidden = wginfo.available;
  // 7.9.8: an Install button (it uses dnf on Fedora and the RHEL family) and a start button for systemd-networkd
  if (!wginfo.available && !$("wginst").firstChild) $("wginst").append(apInstallBtn("wireguard-tools"));
  $("nonetworkd").hidden = d.networkd !== false;
  if (d.networkd === false && !$("ndinst").firstChild)
    $("ndinst").append(apInstallBtn("systemd-networkd", { start: "systemd-networkd.service", label: "Install and start systemd-networkd" }));
  const wasDirty = isDirty();
  applied = (d.state && d.state.wireguard) || {};
  if (forceDraft || !wasDirty) draft = clone(applied);
  showPending(d.pending);
  renderItems();
}

$("apply").onclick = async () => {
  const timeout = Math.max(30, Math.min(600, Number($("timeout").value) || 90));
  if (!confirm(`Apply these VPN changes?\n\nIf you can't reach this page afterwards, or don't press "Keep changes" within ${timeout} seconds, the previous settings are restored automatically.`)) return;
  let r;
  try {
    r = await api("/api/network/apply", { method: "POST", headers: JSON_H,
      body: JSON.stringify({ scope: "vpn", timeout, state: { version: 1, items: {}, wireguard: draft } }) });
  } catch (e) {
    $("pending").hidden = false;
    $("pendtext").textContent = " The request was interrupted, so the network probably changed. If the panel comes back, press Keep within " + timeout + " seconds; otherwise the old settings return by themselves.";
    pendLeft = null; return;
  }
  if (!r.ok) { alert(await errText(r)); return; }
  $("form").hidden = true; F = null;
  await loadConfig(true);
};
$("keep").onclick = async () => {
  const r = await api("/api/network/confirm", { method: "POST" });
  if (!r.ok) alert(await errText(r));
  loadConfig(true);
};
$("revert").onclick = async () => {
  if (!confirm("Revert to the previous settings now?")) return;
  const r = await api("/api/network/revert", { method: "POST" });
  if (!r.ok) alert(await errText(r));
  loadConfig(true);
};
$("addvpn").onclick = () => openForm(null);
$("discard").onclick = () => { draft = clone(applied); $("form").hidden = true; F = null; renderItems(); };

loadConfig(true);
loadStatus();
setInterval(() => { if (!document.hidden) { loadStatus(); loadConfig(false); } }, 3000);
