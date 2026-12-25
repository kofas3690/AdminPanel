const $ = (id) => document.getElementById(id);
let S = null, skew = 0;

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
  if (!r.ok) {
    let m = "Request failed (" + r.status + ")";
    try { const j = await r.json(); if (typeof j.detail === "string") m = j.detail; } catch (e) {}
    throw new Error(m);
  }
  return r.json();
}
function post(path, body) {
  return api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}
function say(ok, text) { $("err").textContent = ok ? "" : text; $("msg").textContent = ok ? text : ""; }

function tick() {
  if (!S) return;
  const d = new Date(Date.now() + skew);
  try {
    $("clock").textContent = d.toLocaleString([], { timeZone: S.timezone || undefined, dateStyle: "full", timeStyle: "medium" });
  } catch (e) { $("clock").textContent = d.toLocaleString(); }
}
function fillZones() {
  const q = $("zfilter").value.trim().toLowerCase();
  const sel = $("zone"); sel.textContent = "";
  for (const z of S.zones) {
    if (q && !z.toLowerCase().includes(q) && z !== S.timezone) continue;
    const o = document.createElement("option"); o.value = z; o.textContent = z; o.selected = z === S.timezone; sel.appendChild(o);
  }
}
function show(d) {
  S = d; skew = d.now * 1000 - Date.now();
  if (!d.available) { $("err").textContent = "This machine does not report its clock settings (timedatectl is not available)."; }
  $("zonenow").textContent = d.timezone ? "Time zone: " + d.timezone : "";
  $("ntpstate").textContent = d.ntp ? (d.synced ? "On, and the clock is synchronised." : "On, but the clock is not synchronised yet.") : "Off. The clock is not being corrected automatically.";
  $("ntpstate").className = d.ntp && !d.synced ? "bad" : "";
  $("ntpbtn").textContent = d.ntp ? "Turn network time off" : "Turn network time on";
  $("ntpbtn").disabled = !d.can_ntp && !d.ntp;
  if (document.activeElement !== $("host")) $("host").value = d.hostname;
  $("hostdefault").hidden = !/^localhost(\.localdomain)?$/i.test(d.hostname || "");
  fillZones(); tick();
  health(d.health);
  servers(d);
}

/* 7.9.35: the time servers in use, and the panel's own beside the system's */
function servers(d) {
  const sv = d.servers;
  $("tsbox").hidden = !sv || !["chrony", "systemd-timesyncd"].includes(sv.service);
  if ($("tsbox").hidden) return;
  const list = $("tslist"); list.textContent = "";
  if (d.chrony && d.chrony.length) {
    const ul = document.createElement("ul");
    for (const s of d.chrony) {
      const li = document.createElement("li");
      li.textContent = `${s.name}: ${s.words || s.state}`;
      if (s.state === "?" || s.state === "x") li.className = "bad";
      ul.appendChild(li);
    }
    list.append(Object.assign(document.createElement("p"), { textContent: "chrony's time servers now:" }), ul);
  }
  const own = sv.servers || [];
  $("tsown").textContent = own.length ? `The panel's own, beside the system's: ${own.join(", ")} (${sv.where}).` : "Only this system's own time servers are used.";
  $("tsclear").hidden = !own.length;
  if (document.activeElement !== $("tsnames") && !$("tsnames").value) $("tsnames").value = own.join(" ");
}
async function setServers(names) {
  $("tsset").disabled = $("tsclear").disabled = $("cwplain").disabled = true;
  say(true, names.length ? "Adding the time servers and waiting for an answer…" : "Going back to the system's own time servers…");
  try {
    const d = await post("/api/clock/servers", { servers: names });
    show(d);
    say(true, names.length ? (d.synced ? "Added. The clock is synchronised." : "Added. If the clock is not synchronised in a minute, the network may block UDP port 123 too.")
                           : "Back to the system's own time servers.");
  } catch (e) { say(false, e.message); }
  $("tsset").disabled = $("tsclear").disabled = $("cwplain").disabled = false;
}

/* 6.65.0: a clock that is wrong breaks sign-in codes, certificates and update signatures; say so, with the fix */
function health(h) {
  const box = $("clockwarn");
  if (!h || !h.problem) { box.hidden = true; return; }
  box.hidden = false;
  $("cwtitle").textContent = h.title + ".";
  $("cwhint").textContent = h.hint + (h.sources ? ` (time servers usable: ${h.sources.usable} of ${h.sources.total})` : "");
  $("cwrtc").hidden = h.problem !== "far";
  $("cwresync").hidden = h.problem === "off";
  $("cwplain").hidden = !(h.problem === "unsynced" && h.sources && h.sources.total && !h.sources.usable);   // 7.9.35
}
async function load() { try { show(await api("/api/clock")); } catch (e) { say(false, e.message); } }

$("zfilter").oninput = fillZones;
$("zsave").onclick = async () => {
  const z = $("zone").value; if (!z || z === S.timezone) return;
  try { show(await post("/api/clock/timezone", { timezone: z })); say(true, "Time zone changed to " + z + "."); } catch (e) { say(false, e.message); }
};
$("ntpbtn").onclick = async () => {
  const want = S.ntp ? "off" : "on";
  try { show(await post("/api/clock/ntp", { ntp: want })); say(true, "Network time turned " + want + "."); } catch (e) { say(false, e.message); }
};
$("cwresync").onclick = async () => {
  $("cwresync").disabled = true;
  try { show(await post("/api/clock/resync", {})); say(true, "Network time restarted."); } catch (e) { say(false, e.message); }
  $("cwresync").disabled = false;
};
$("cwrtc").onclick = async () => {
  if (!confirm("Set this server's clock from its hardware clock? Do this when the hardware clock is right (usual after a virtual machine was paused).")) return;
  try { show(await post("/api/clock/from-rtc", {})); say(true, "The clock was set from the hardware clock. Now restart network time."); } catch (e) { say(false, e.message); }
};
$("tsset").onclick = () => {
  const names = $("tsnames").value.split(/[\s,]+/).filter(Boolean);
  if (!names.length) { say(false, "Type at least one time server, such as pool.ntp.org."); return; }
  if (names.length > 5) { say(false, "At most 5 time servers."); return; }
  if (!confirm("Use these time servers beside this system's own?\n\n" + names.join("\n"))) return;
  setServers(names);
};
$("tsclear").onclick = () => { if (confirm("Stop using the panel's time servers, and use only this system's own?")) setServers([]); };
$("cwplain").onclick = () => { if (confirm("Add pool.ntp.org (plain NTP, UDP port 123) beside this system's own time servers?")) setServers(["pool.ntp.org"]); };
$("hsave").onclick = async () => {
  const h = $("host").value.trim().toLowerCase(); if (!h || h === S.hostname) return;
  if (!confirm("Change the hostname from " + S.hostname + " to " + h + "?")) return;
  try {
    show(await post("/api/clock/hostname", { hostname: h })); say(true, "Hostname changed to " + h + ".");
    const bh = document.querySelector(".topbar .brand .h"); if (bh) bh.textContent = h;           // 7.9.104: the header too
    for (const c of document.querySelectorAll('.topbar a.chip[href="/clock.html#hostcard"]')) c.hidden = true;
  } catch (e) { say(false, e.message); }
};

/* 7.9.104: this system's logo, shown in the header. Without one, the package that has it (the Fedora and RHEL family) with
   an Install button for an administrator; the header shows the panel's own mark until then. */
async function logoRow() {
  const row = $("logorow");
  try {
    const [d, me] = await Promise.all([api("/api/distro"), api("/api/me")]);
    row.replaceChildren();
    if (d.logo) {
      const img = document.createElement("img"); img.src = "/api/distro-logo?" + Date.now(); img.alt = ""; img.width = img.height = 28;
      row.append(img, document.createTextNode(" Logo: " + d.name + "'s own, shown in the header."));
      return;
    }
    const t = document.createElement("span");
    t.textContent = "Logo: none found for " + d.name + ", so the header shows the panel's own mark." +
      (d.package ? " It is in the package " + d.package + "." : " Put an .svg or .png named after the system's ID in /etc/adminpanel/logos to use your own.");
    row.append(t);
    if (d.package && me.role === "admin" && window.apInstallBtn) {
      row.append(window.apInstallBtn(d.package, { label: "Install " + d.package, done: () => { api("/api/distro/forget", { method: "POST" }).catch(() => {}); setTimeout(() => location.reload(), 1500); } }));
    }
  } catch (e) { row.replaceChildren(); }
}
logoRow();
setInterval(tick, 1000);
setInterval(() => { if (document.visibilityState === "visible") load(); }, 30000);
load();
