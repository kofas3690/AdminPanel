/* Quick VPN: turn WireGuard on with one button, add devices by scanning a code.
   Everything here goes through /api/network/vpn/easy/*; the advanced editor on the same page is separate. */
(() => {
  const $ = (id) => document.getElementById(id);
  const JSON_H = { "Content-Type": "application/json" };
  const PANEL_PORT = location.port ? Number(location.port) : (location.protocol === "https:" ? 443 : 80);
  const box = $("qv");
  let data = null, busy = false, conf = "", confName = "device";

  async function api(path, opts) {
    const r = await fetch(path, opts);
    // A 401 on a change is a wrong password or code (step-up), not a lost session: show it (as panel.js does)
    if (r.status === 401 && !(opts && opts.method && opts.method !== "GET")) { location.href = "/login.html"; throw new Error("not logged in"); }
    return r;
  }
  async function errText(r) {
    try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {}
    return "Request failed (" + r.status + ")";
  }
  function h(tag, props, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (k === "text") e.textContent = v;
      else if (k === "class") e.className = v;
      else if (k.startsWith("on")) e[k] = v;
      else e.setAttribute(k, v);
    }
    for (const c of kids) if (c != null) e.append(c);
    return e;
  }
  const btn = (text, fn, cls) => h("button", { type: "button", text, onclick: fn, class: cls || "" });
  const muted = (text) => h("p", { class: "muted", text });
  const warn = (text) => h("p", { class: "warn", text });
  async function copy(t) { try { await navigator.clipboard.writeText(t); } catch (e) { prompt("Copy this:", t); } }
  function ago(s) {
    if (s == null) return "never";
    if (s < 90) return s + " s ago";
    if (s < 5400) return Math.round(s / 60) + " min ago";
    if (s < 172800) return Math.round(s / 3600) + " h ago";
    return Math.round(s / 86400) + " days ago";
  }
  function fmtBytes(n) {
    const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0;
    while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
    return (i ? n.toFixed(1) : Math.round(n)) + " " + u[i];
  }
  const cloudNote = (port) => muted(
    "Cloud servers (AWS, Lightsail, Azure, DigitalOcean and so on) have a second firewall in the provider's own website. " +
    "Open UDP port " + port + " there too, or devices cannot connect.");

  async function keep() {
    for (let i = 0; i < 8; i++) {
      try {
        const r = await api("/api/network/confirm", { method: "POST" });
        if (r.ok) return "";
        if (r.status === 400) return await errText(r);          // nothing is waiting: it was already undone
      } catch (e) { /* the connection is coming back (adding or removing a device restarts the tunnel) */ }
      await new Promise((res) => setTimeout(res, 3000));
    }
    return "The panel could not be reached to keep the change, so it will undo itself.";
  }
  const refreshAdvanced = () => { try { if (typeof loadConfig === "function") loadConfig(false); } catch (e) {} };
  async function change(path, body) {
    /* POST a change, then keep it. Returns [response JSON or null, error text or ""]. */
    let r;
    try { r = await api(path, { method: "POST", headers: JSON_H, body: JSON.stringify(body || {}) }); }
    catch (e) { return [null, "The connection dropped. If the change went through, it undoes itself in two minutes unless you press Keep changes in the box above."]; }
    if (!r.ok) return [null, await errText(r)];
    const j = await r.json();
    const msg = j.pending ? await keep() : "";
    refreshAdvanced();
    return [j, msg];
  }
  const stepUp = (pw, code) => ({ password: pw.value, code: code.value.replace(/\s+/g, "") });
  function stepFields() {
    const pw = h("input", { type: "password", autocomplete: "current-password", placeholder: "Your panel password", "aria-label": "Your panel password" });
    const code = h("input", { type: "text", inputmode: "numeric", autocomplete: "one-time-code", maxlength: "8", placeholder: "2FA code",
      "aria-label": "Code from your authenticator app", style: "width:110px" });
    return [pw, code];
  }

  async function load() {
    try {
      const r = await api("/api/network/vpn/easy?panel_port=" + PANEL_PORT);
      if (!r.ok) { box.replaceChildren(h("p", { class: "crit", text: await errText(r) })); return; }
      data = await r.json();
      if (!busy) render();
    } catch (e) { /* a redirect to the sign-in page, or the network dropped; the next refresh tries again */ }
  }

  function render() {
    const d = data;
    if (!d) return;
    const kids = [];
    if (!d.available) {
      kids.push(h("p", { class: "big", text: "WireGuard isn't installed" }),
        h("p", {}, "Run ", h("code", { text: "sudo apt install -y wireguard-tools" }), " on the server, then reload this page."));
      box.replaceChildren(...kids);
      return;
    }
    if (d.pending) kids.push(warn("A network change is waiting for you to keep or revert it (see the box above). Quick VPN is paused until then."));
    kids.push(d.enabled ? renderOn(d) : renderOff(d));
    box.replaceChildren(...kids.flat());
  }

  function renderOff(d) {
    const port = h("input", { type: "number", min: "1024", max: "65535", value: "51820", style: "width:100px" });
    const [pw, code] = stepFields();
    const go = btn("Turn on the VPN", async () => {
      const p = Number(port.value);
      if (!Number.isInteger(p) || p < 1024 || p > 65535) { alert("The port must be a number from 1024 to 65535."); return; }
      if (!pw.value || code.value.trim().length < 6) { alert("Enter your panel password and the code from your authenticator app."); return; }
      busy = true; go.disabled = true; go.textContent = "Turning on…";
      const [j, msg] = await change("/api/network/vpn/easy/enable", { port: p, panel_port: PANEL_PORT, ...stepUp(pw, code) });
      pw.value = ""; code.value = "";
      busy = false;
      if (!j) { go.disabled = false; go.textContent = "Turn on the VPN"; alert(msg); return; }
      await load();
      if (msg) { alert("The VPN was not kept: " + msg); return; }
      const bad = Object.entries(j.firewall || {}).filter(([, v]) => v !== "ok");
      if (bad.length) alert("The VPN is on, but the firewall rule could not be added automatically (" + bad.map(([k, v]) => k + ": " + v).join("; ") + "). Add it on the Firewall page.");
    }, "primary");
    const out = [
      h("p", { class: "big", text: "The VPN is off" }),
      h("p", {}, "Turning it on creates a private network that only your own devices can join, opens its port in this server's firewall, and starts the tunnel. Devices on it can reach this server only. You can turn it off again at any time."),
      h("div", { class: "row" }, h("label", {}, "UDP port ", port)),
      h("div", { class: "row" }, pw, code, go),
      muted("Your password and 2FA code are asked again because this opens a new way into the server."),
      cloudNote("51820 (or the port you chose)"),
    ];
    if (d.kernel === false) out.push(warn("This server's kernel may not support WireGuard. If turning it on fails, that is why."));
    return out;
  }

  function renderOn(d) {
    const out = [];
    out.push(h("p", { class: "big" }, h("span", { class: "dot " + (d.up ? "on" : "") }), d.up ? "The VPN is on" : "The VPN is set up but the tunnel is not running"));
    out.push(h("p", { class: "muted", text: "Private network " + d.subnet + ". This server is " + d.address + " inside it, listening on UDP port " + d.port + "." }));
    const url = location.protocol + "//" + d.address + (location.port ? ":" + location.port : "") + "/";
    out.push(h("p", {}, "From a connected device, open this panel at ", h("code", { text: url }), " ", btn("Copy", () => copy(url))));

    const f = d.firewall;
    if (f && f.active && !f.udp_open) {
      out.push(h("p", { class: "warn" }, "The firewall is not allowing UDP port " + d.port + ", so devices cannot connect. ",
        btn("Open it", () => allow(d.port, "udp", null))));
    }
    if (f && f.active && !f.panel_open) {
      out.push(h("p", { class: "muted" }, "The firewall has no rule letting VPN devices reach this panel (port " + PANEL_PORT + "). Not needed while the panel is open to everyone, but needed once you close it to the public. ",
        btn("Add the rule", () => allow(PANEL_PORT, "tcp", d.subnet))));
    }
    if (d.signin && d.signin.enabled && !d.signin.covered) {
      out.push(warn("\"Where people may sign in from\" (Accounts, Panel access) is on and does not include " + d.subnet +
        ", so the panel will refuse devices that connect through the VPN. Add " + d.subnet + " to that list."));
    }
    if (!d.isolated) {
      out.push(h("p", { class: "warn" }, "This VPN was made before the rule that keeps its devices from reaching anything but this server. ",
        btn("Add the protection", protect)));
    }
    out.push(cloudNote(d.port));

    out.push(h("h3", { text: "Devices" }));
    if (!d.devices.length) {
      out.push(muted("No devices yet. Add your phone or laptop below."));
    } else {
      const head = h("tr", {}, ...["Device", "Status", ""].map((t) => h("th", { text: t })));
      const rows = d.devices.map((x) => {
        const status = h("td", {}, h("span", { class: "dot " + (x.online ? "on" : "") }),
          x.online ? "connected" : (x.handshake_ago == null ? "never connected" : "last seen " + ago(x.handshake_ago)),
          h("br"), h("span", { class: "muted", text: "\u2193 " + fmtBytes(x.tx) + "  \u2191 " + fmtBytes(x.rx) }));
        const rm = btn("Remove", () => removeDevice(x), "danger");
        if (x.you) { rm.disabled = true; rm.title = "This is the device you are using right now"; }
        return h("tr", {}, h("td", {}, h("strong", { text: x.label + (x.you ? " (this device)" : "") }), h("br"), h("span", { class: "muted", text: x.address })),
          status, h("td", {}, rm));
      });
      out.push(h("table", {}, h("thead", {}, head), h("tbody", {}, ...rows)));
    }
    const add = btn("Add a device", openDevice, "primary");
    if (d.devices.length >= d.max_devices || d.pending) add.disabled = true;
    const off = btn("Turn off the VPN", turnOff, "danger");
    if (d.via_vpn) { off.disabled = true; off.title = "You are connected through the VPN right now"; }
    out.push(h("div", { class: "row" }, add, off));
    return out;
  }

  async function allow(port, proto, source) {
    const body = { port, proto }; if (source) body.source = source;
    const r = await api("/api/firewall/allow", { method: "POST", headers: JSON_H, body: JSON.stringify(body) });
    if (!r.ok) alert(await errText(r));
    load();
  }

  async function removeDevice(x) {
    if (!confirm("Remove \"" + x.label + "\"?\n\nIt is disconnected at once and can't connect again unless you add it as a new device.")) return;
    busy = true;
    const [, msg] = await change("/api/network/vpn/easy/revoke", { public_key: x.public_key });
    busy = false;
    if (msg) alert(msg);
    load();
  }

  async function protect() {
    busy = true;
    const [, msg] = await change("/api/network/vpn/easy/protect", {});
    busy = false;
    if (msg) alert(msg);
    load();
  }

  async function turnOff() {
    if (!confirm("Turn the VPN off?\n\nEvery device is disconnected and the VPN's firewall rules are removed. Your device list is deleted; to use the VPN again you add each device again.")) return;
    busy = true;
    const [, msg] = await change("/api/network/vpn/easy/disable", { panel_port: PANEL_PORT });
    busy = false;
    if (msg) alert(msg);
    load();
  }

  /* ---- adding a device ---- */
  const dlg = $("devdlg");
  function openDevice() {
    $("devName").value = "";
    let host = ""; try { host = localStorage.getItem("vpnHost") || ""; } catch (e) {}
    $("devHost").value = host || (data && data.host) || "";
    $("devPw").value = ""; $("devCode").value = "";
    $("devErr").textContent = ""; $("dres").hidden = true; $("dform").hidden = false;
    dlg.showModal();
    $("devName").focus();
  }
  function drawQr(rows) {
    const cv = $("devqr");
    if (!rows) { cv.hidden = true; return; }
    cv.hidden = false;
    const scale = 5, border = 4, n = rows.length;
    cv.width = cv.height = (n + border * 2) * scale;
    const ctx = cv.getContext("2d");
    ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, cv.width, cv.height);
    ctx.fillStyle = "#000";
    rows.forEach((row, y) => { for (let x = 0; x < n; x++) if (row[x] === "1") ctx.fillRect((x + border) * scale, (y + border) * scale, scale, scale); });
  }
  function wipe() {
    conf = ""; $("devconf").textContent = ""; $("devPw").value = ""; $("devCode").value = "";
    const cv = $("devqr"); cv.getContext("2d").clearRect(0, 0, cv.width, cv.height); cv.width = cv.height = 1;
    $("dres").hidden = true; $("dform").hidden = false;
  }
  dlg.addEventListener("close", () => { wipe(); load(); });
  $("devCancel").onclick = () => dlg.close();
  $("devDone").onclick = () => dlg.close();
  $("devCopy").onclick = () => copy(conf);
  $("devDl").onclick = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([conf], { type: "text/plain" }));
    a.download = (confName.replace(/[^A-Za-z0-9._-]+/g, "-") || "device") + ".conf";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);           // the file holds the device's private key
  };
  $("devGo").onclick = async () => {
    const label = $("devName").value.trim(), endpoint = $("devHost").value.trim();
    $("devErr").textContent = "";
    if (!label) { $("devErr").textContent = "Give the device a name."; return; }
    if (!endpoint) { $("devErr").textContent = "Enter this server's address."; return; }
    if (!$("devPw").value || $("devCode").value.trim().length < 6) { $("devErr").textContent = "Enter your panel password and 2FA code."; return; }
    $("devGo").disabled = true; busy = true; $("devErr").textContent = "Adding…";
    let d, msg;
    try { [d, msg] = await change("/api/network/vpn/easy/device", { label, endpoint, ...stepUp($("devPw"), $("devCode")) }); }
    finally { $("devGo").disabled = false; busy = false; $("devPw").value = ""; $("devCode").value = ""; }
    if (!d) { $("devErr").textContent = msg; return; }
    if (msg) { $("devErr").textContent = "The device was not added: " + msg; return; }   // never show a config that was undone
    $("devErr").textContent = "";
    try { localStorage.setItem("vpnHost", endpoint.replace(/:\d+$/, "")); } catch (e) {}
    conf = d.conf; confName = d.label;
    $("devTitle").textContent = d.label;
    $("devconf").textContent = d.conf;
    drawQr(d.qr);
    $("dform").hidden = true; $("dres").hidden = false;
  };

  load();
  setInterval(() => { if (!document.hidden && !busy && !dlg.open) load(); }, 10000);
})();
