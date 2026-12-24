const $ = (id) => document.getElementById(id);
let CFG = null;

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  return r;
}
async function errText(r) {
  try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {}
  return "Request failed (" + r.status + ")";
}
const say = (t, bad) => { const m = $("amsg"); m.textContent = t; m.className = bad ? "crit" : "muted"; };

function drawMuted() {
  const box = $("muted");
  box.replaceChildren();
  if (!CFG.muted.length) { const n = document.createElement("span"); n.style.border = "0"; n.className = "muted"; n.textContent = "None."; box.appendChild(n); return; }
  for (const u of CFG.muted) {
    const s = document.createElement("span"); s.append(u + " ");
    const x = document.createElement("button"); x.textContent = "×"; x.title = "Unmute " + u;
    x.onclick = () => { CFG.muted = CFG.muted.filter((n) => n !== u); persist("Unmuted " + u + "."); };
    s.appendChild(x); box.appendChild(s);
  }
}

function card(a) {
  const d = document.createElement("div"); d.className = "al " + a.severity;
  const ic = document.createElement("span"); ic.className = "ic"; ic.textContent = a.severity === "critical" ? "⛔" : "⚠";
  const mid = document.createElement("div");
  const ti = document.createElement("div"); ti.className = "ti"; ti.textContent = a.title;
  const de = document.createElement("div"); de.className = "de"; de.textContent = a.detail;
  mid.append(ti, de);
  const ac = document.createElement("div"); ac.className = "ac";
  const go = document.createElement("a"); go.href = a.link; go.textContent = "Open"; ac.appendChild(go);
  if (a.kind === "unit" || a.kind === "service-memory") {     // 7.9.87: muting a service mutes its memory alerts too
    const mu = document.createElement("button"); mu.textContent = "Mute";
    mu.onclick = () => { if (!CFG.muted.includes(a.unit)) CFG.muted.push(a.unit); persist("Muted " + a.unit + "."); };
    ac.appendChild(mu);
  }
  d.append(ic, mid, ac);
  return d;
}

async function refresh() {
  let r;
  try { r = await api("/api/alerts"); } catch (e) { return; }
  if (!r.ok) { say(await errText(r), true); return; }
  const d = await r.json();
  CFG = d.settings;
  const list = $("list"); list.replaceChildren();
  if (!d.alerts.length) {
    const ok = document.createElement("div"); ok.className = "okbox"; ok.textContent = "✓ No problems found.";
    list.appendChild(ok);
  } else for (const a of d.alerts) list.appendChild(card(a));
  if (document.activeElement && ["dw", "dc", "mw"].includes(document.activeElement.id)) { drawMuted(); return; }
  $("dw").value = CFG.disk_warn; $("dc").value = CFG.disk_crit; $("mw").value = CFG.mem_warn;
  drawMuted();
}

async function persist(okText) {
  const body = { disk_warn: +$("dw").value, disk_crit: +$("dc").value, mem_warn: +$("mw").value, muted: CFG.muted };
  const r = await api("/api/alerts/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) { say(await errText(r), true); return; }
  say(okText || "Saved.");
  refresh();
}

$("save").onclick = () => persist("Settings saved.");
setInterval(() => { if (!document.hidden) refresh(); }, 30000);
refresh();

// ---- email ----
const msay = (t, bad) => { const m = $("mmsg"); m.textContent = t; m.className = bad ? "crit" : "muted"; };
function mailBody() {
  return { enabled: $("men").checked, host: $("mh").value, port: +$("mp").value || 0, security: $("ms").value,
           username: $("mu").value, sender: $("mf").value, password: $("mw2").value || null,
           to: $("mt").value.split(/[,;\s]+/).filter(Boolean) };
}
function fillMail(c) {
  $("men").checked = c.enabled; $("mh").value = c.host; $("mp").value = c.port; $("ms").value = c.security;
  $("mu").value = c.username; $("mf").value = c.sender; $("mt").value = c.to.join(", ");
  $("mw2").value = ""; $("mw2").placeholder = c.has_password ? "(saved; leave empty to keep it)" : "";
}
async function loadMail() {
  const r = await api("/api/alerts/email");
  if (r.ok) fillMail(await r.json());
}
$("ms").onchange = () => { const p = $("mp"); if (p.value === "587" && $("ms").value === "ssl") p.value = 465; else if (p.value === "465" && $("ms").value === "starttls") p.value = 587; };
$("msave").onclick = async () => {
  const r = await api("/api/alerts/email", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(mailBody()) });
  if (!r.ok) { msay(await errText(r), true); return; }
  fillMail(await r.json()); msay("Email settings saved.");
};
$("mtest").onclick = async () => {
  msay("Sending\u2026");
  const r = await api("/api/alerts/email/test", { method: "POST" });
  msay(r.ok ? "Test email sent. Check the inbox (and the spam folder)." : await errText(r), !r.ok);
};
loadMail();

// ---- Telegram and WhatsApp ----
const csay = (id, t, bad) => { const m = $(id); m.textContent = t; m.className = bad ? "crit" : "muted"; };
function chatBody() {
  return {
    telegram: { enabled: $("ten").checked, chat_id: $("tc").value, token: $("tt").value || null },
    ntfy: { enabled: $("nen").checked, server: $("ns").value, topic: $("nt").value, token: $("nk").value || null },
    whatsapp: { enabled: $("wen").checked, phone_number_id: $("wp").value, to: $("wto").value, template: $("wtp").value,
                language: $("wl").value || "en_US", token: $("wt").value || null },
  };
}
function fillChat(c) {
  $("ten").checked = c.telegram.enabled; $("tc").value = c.telegram.chat_id;
  $("tt").value = ""; $("tt").placeholder = c.telegram.has_token ? "(saved; leave empty to keep it)" : "123456789:ABC...";
  $("wen").checked = c.whatsapp.enabled; $("wp").value = c.whatsapp.phone_number_id; $("wto").value = c.whatsapp.to;
  $("wtp").value = c.whatsapp.template; $("wl").value = c.whatsapp.language;
  $("wt").value = ""; $("wt").placeholder = c.whatsapp.has_token ? "(saved; leave empty to keep it)" : "";
  $("nen").checked = c.ntfy.enabled; $("ns").value = c.ntfy.server; $("nt").value = c.ntfy.topic;
  $("nk").value = ""; $("nk").placeholder = c.ntfy.has_token ? "(saved; leave empty to keep it)" : "";
}
async function saveChat(msgId, okText) {
  const r = await api("/api/chatalerts", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(chatBody()) });
  if (!r.ok) { csay(msgId, await errText(r), true); return false; }
  fillChat(await r.json()); csay(msgId, okText);
  return true;
}
async function testChat(channel, msgId, okText) {
  csay(msgId, "Sending\u2026");
  const r = await api("/api/chatalerts/test", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ channel }) });
  csay(msgId, r.ok ? okText : await errText(r), !r.ok);
}
$("tsave").onclick = () => saveChat("tmsg", "Telegram settings saved.");
$("wsave").onclick = () => saveChat("wmsg", "WhatsApp settings saved.");
$("nsave").onclick = () => saveChat("nmsg", "Push settings saved. Subscribe to this topic in the ntfy app.");
$("ntest").onclick = () => testChat("ntfy", "nmsg", "Test message sent. It should appear in the ntfy app.");
$("ntopic").onclick = async () => {
  const r = await api("/api/chatalerts/ntfy/topic", { method: "POST" });
  if (!r.ok) { csay("nmsg", await errText(r), true); return; }
  $("nt").value = (await r.json()).topic; csay("nmsg", "New topic made. Press Save push settings, then subscribe to it in the ntfy app.");
};
$("ttest").onclick = () => testChat("telegram", "tmsg", "Test message sent. Check the Telegram chat.");
$("wtest").onclick = () => testChat("whatsapp", "wmsg", "Test message sent. Check WhatsApp.");
$("tfind").onclick = async () => {
  const box = $("tfound"); box.replaceChildren(); csay("tmsg", "Looking\u2026");
  const r = await api("/api/chatalerts/telegram/chats", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token: $("tt").value || null }) });
  if (!r.ok) { csay("tmsg", await errText(r), true); return; }
  const d = await r.json();
  if (!d.chats.length) { csay("tmsg", "No chats found yet. Send your bot a message in Telegram, then try again."); return; }
  csay("tmsg", "Pick the chat to send alerts to:");
  for (const c of d.chats) {
    const b = document.createElement("button");
    b.textContent = (c.name || "(no name)") + " \u00b7 " + c.kind + " \u00b7 " + c.id;
    b.onclick = () => { $("tc").value = c.id; box.replaceChildren(); csay("tmsg", "Chat chosen. Press Save Telegram settings."); };
    box.appendChild(b);
  }
};
(async () => { const r = await api("/api/chatalerts"); if (r.ok) fillChat(await r.json()); })();

// ---- maintenance (7.9.52): the whole-server windows, here and on the phone ----
let maintAdmin = false;
const maintWhen = (t) => new Date(t * 1000).toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const maintSay = (t, bad) => { const m = $("mmsg2"); m.textContent = t; m.className = bad ? "crit" : "muted"; };
function maintCard(w, planned) {
  const d = document.createElement("div"); d.className = "mwin" + (planned ? " planned" : "");
  const mid = document.createElement("div");
  const ti = document.createElement("div"); ti.className = "ti";
  ti.textContent = (planned ? "Planned: " : "Maintenance on now: ") + (w.reason || "no reason given");
  const de = document.createElement("div"); de.className = "de";
  de.textContent = (planned ? `${maintWhen(w.start)} to ${maintWhen(w.end)}` : `Until ${maintWhen(w.end)}`) + (w.mute ? " · alerts held" : " · alerts not held") +
    (!planned && w.held ? ` · ${w.held} held so far` : "") + " · by " + w.by;
  mid.append(ti, de); d.appendChild(mid);
  if (maintAdmin) {
    const b = document.createElement("button"); b.textContent = planned ? "Cancel" : "End now";
    b.onclick = async () => {
      if (!confirm(planned ? "Cancel this planned maintenance?" : "End the maintenance now? Anything still wrong is sent at once.")) return;
      const r = await api(`/api/maintenance/${w.id}/end`, { method: "POST" });
      if (!r.ok) { maintSay(await errText(r), true); return; }
      maintSay(planned ? "Cancelled." : "Ended. Alerts are sent again."); loadMaint(); refresh();
    };
    d.appendChild(b);
  }
  return d;
}
async function loadMaint() {
  let r;
  try { r = await api("/api/maintenance"); } catch (e) { return; }
  if (!r.ok) return;
  const m = await r.json();
  $("mnow").replaceChildren(...(m.active ? [maintCard(m.active, false)] : []));
  $("mup").replaceChildren(...m.upcoming.map((w) => maintCard(w, true)));
  $("mform").hidden = !maintAdmin || !!m.active;
  const past = $("mpast"); past.replaceChildren();
  for (const w of m.past) {
    const x = document.createElement("div");
    x.textContent = `${maintWhen(w.start)} to ${maintWhen(w.end)} · ${w.reason || "no reason given"} · ${w.state === "cancelled" ? "cancelled" : (w.held || 0) + " held"} · by ${w.by}`;
    past.appendChild(x);
  }
  $("mpastbox").hidden = !m.past.length;
}
// ---- 7.9.58: updates start a window by themselves ----
async function loadAuto() {
  let r;
  try { r = await api("/api/maintenance/auto"); } catch (e) { return; }
  if (!r.ok) return;
  const a = await r.json();
  const box = $("mautolist"); box.replaceChildren();
  for (const s of a.sources) {
    const l = document.createElement("label"); l.className = "chk";
    const c = document.createElement("input"); c.type = "checkbox"; c.id = "ma_" + s.id; c.checked = s.on; c.disabled = !maintAdmin;
    l.append(c, " " + s.title + (s.window ? ` (a window is on now, until ${maintWhen(s.window.end)})` : ""));
    box.appendChild(l);
  }
  $("mautosave").hidden = !maintAdmin;
  $("mauto").hidden = false;
}
$("mautosave").onclick = async () => {
  const body = {};
  for (const id of ["containers", "system", "manual"]) body[id] = !!($("ma_" + id) || {}).checked;
  const r = await api("/api/maintenance/auto", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  $("mautomsg").textContent = r.ok ? "Saved." : await errText(r);
  $("mautomsg").className = r.ok ? "muted" : "crit";
  if (r.ok) loadAuto();
};
$("mwhen").onchange = () => { const at = $("mwhen").value === "at"; $("mat2").hidden = !at; $("matl").hidden = !at; };
$("mstart").onclick = async () => {
  const body = { reason: $("mreason").value.trim(), minutes: +$("mmins2").value, mute: $("mhold").checked };
  if ($("mwhen").value === "at") {
    const t = Math.floor(new Date($("mat2").value).getTime() / 1000);
    if (!t) { maintSay("Choose when it starts.", true); return; }
    body.start = t;
  }
  $("mstart").disabled = true;
  try {
    const r = await api("/api/maintenance", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (!r.ok) { maintSay(await errText(r), true); return; }
    const w = await r.json();
    maintSay(w.state === "active" ? `Maintenance on until ${maintWhen(w.end)}.` + (w.mute ? " Alerts are held." : "") : `Planned for ${maintWhen(w.start)}.`);
    $("mreason").value = ""; loadMaint(); refresh();
  } finally { $("mstart").disabled = false; }
};
fetch("/api/system").then(async (r) => { if (r.ok) { const d = await r.json(); maintAdmin = !d.panel_role || d.panel_role === "admin"; } loadMaint(); loadAuto(); }).catch(() => { loadMaint(); loadAuto(); });
setInterval(loadMaint, 30000);

// ---- sign-in notices ----
function fillSignin(c) {
  $("sen").checked = c.enabled; $("smode").value = c.mode; $("slock").checked = c.lockout; $("sphone").checked = c.phone !== false; $("sguess").checked = c.password_known !== false;
  $("sinfo").textContent = (c.channels.length ? "Channels that will be used: " + c.channels.join(", ") + "." : "No channel is switched on yet, so no message can be sent.") +
    " This account has " + c.known_addresses + " known address" + (c.known_addresses === 1 ? "" : "es") +
    (c.known_browsers != null ? " and " + c.known_browsers + " known browser" + (c.known_browsers === 1 ? "" : "s") : "") + ".";
}
async function signinCall(path, method, body, okText) {
  csay("smsg", method === "POST" && path.endsWith("/test") ? "Sending\u2026" : "");
  const r = await api("/api/signinnotice" + path, { method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) { csay("smsg", await errText(r), true); return; }
  const d = await r.json();
  if (d.channels) fillSignin(d); else loadSignin();
  csay("smsg", okText(d));
}
async function loadSignin() { const r = await api("/api/signinnotice"); if (r.ok) fillSignin(await r.json()); }
$("ssave").onclick = () => signinCall("", "PUT", { enabled: $("sen").checked, mode: $("smode").value, lockout: $("slock").checked, phone: $("sphone").checked, password_known: $("sguess").checked }, () => "Saved.");
$("stest").onclick = () => signinCall("/test", "POST", null, (d) => "Test message sent to " + d.sent_to.join(", ") + ".");
$("sforget").onclick = () => { if (confirm("Forget the addresses and browsers this account has signed in from? The next sign-in is learned again without a message.")) signinCall("/forget", "POST", null, () => "Known addresses forgotten."); };
loadSignin();

// ---- 7.9.93: the weekly report ----
function fillWeekly(c) {
  const d = $("wrday"), h = $("wrhour");
  if (!d.options.length) {
    d.replaceChildren(...c.days.map((n, i) => { const o = document.createElement("option"); o.value = i; o.textContent = n; return o; }));
    h.replaceChildren(...Array.from({ length: 24 }, (_, i) => { const o = document.createElement("option"); o.value = i; o.textContent = String(i).padStart(2, "0") + ":00"; return o; }));
  }
  $("wren").checked = c.enabled; d.value = String(c.day); h.value = String(c.hour);
  // 7.9.96: which parts it has
  $("wrparts").replaceChildren(...Object.entries(c.part_names || {}).map(([k, n]) => {
    const l = document.createElement("label"); l.className = "chk"; l.style.display = "inline-flex"; l.style.marginRight = "14px";
    const b = document.createElement("input"); b.type = "checkbox"; b.value = k; b.checked = (c.parts || []).includes(k);
    l.append(b, " " + n); return l;
  }));
  $("wrinfo").textContent = (c.channels.length ? "Channels: " + c.channels.join(", ") + "." : "No channel is switched on yet, so nothing can be sent.") +
    (c.last ? " Last sent " + new Date(c.last * 1000).toLocaleString() + "." : " Not sent yet.");
}
async function weeklyCall(path, method, body, okText) {
  csay("wrmsg", method === "POST" ? "Sending\u2026" : "");
  const r = await api("/api/weeklyreport" + path, { method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) { csay("wrmsg", await errText(r), true); return; }
  const d = await r.json();
  if (d.channels) fillWeekly(d); else loadWeekly();
  csay("wrmsg", okText(d));
}
async function loadWeekly() { const r = await api("/api/weeklyreport"); if (r.ok) fillWeekly(await r.json()); }
const wrChosen = () => [...$("wrparts").querySelectorAll("input:checked")].map((b) => b.value);
$("wrsave").onclick = () => weeklyCall("", "PUT", { enabled: $("wren").checked, day: Number($("wrday").value), hour: Number($("wrhour").value), parts: wrChosen() }, () => "Saved.");
$("wrsend").onclick = () => weeklyCall("/send", "POST", null, (d) => "Sent to " + d.sent_to.join(", ") + ".");
$("wrprev").onclick = async () => {
  csay("wrmsg", "Putting it together\u2026");
  const r = await api("/api/weeklyreport/preview?parts=" + encodeURIComponent(wrChosen().join(",")));   // as ticked, saved or not
  if (!r.ok) { csay("wrmsg", await errText(r), true); return; }
  const d = await r.json();
  $("wrtext").textContent = d.subject + "\n\n" + d.text; $("wrtext").hidden = false; csay("wrmsg", "");
};
loadWeekly();
