/* Stacks (6.74.0): Compose files written in the panel, as Portainer's stacks. Administrators only; the server checks
   every file (and again before each deploy), so this page only helps you write one. Text only: every value is put on the page with textContent. */
(() => {
  const $ = (id) => document.getElementById(id);
  const { el, icon, ib, tag, api, errText } = DK;
  let editing = null, isAdmin = false, followJob = null;

  const TEMPLATES = {
    blank: "services:\n  app:\n    image: \n    restart: unless-stopped\n",
    nginx: "services:\n  web:\n    image: nginx:1.27\n    restart: unless-stopped\n    ports:\n      - \"8080:80\"\n    volumes:\n" +
           "      - ./html:/usr/share/nginx/html:ro\n",
    jellyfin: "services:\n  jellyfin:\n    image: jellyfin/jellyfin:latest\n    restart: unless-stopped\n    ports:\n      - \"8096:8096\"\n" +
              "    volumes:\n      - ./config:/config\n      - ./cache:/cache\n      # your films and music (read only); change /srv/media to their folder\n" +
              "      - /srv/media:/media:ro\n",
    postgres: "services:\n  db:\n    image: postgres:17\n    restart: unless-stopped\n    environment:\n      POSTGRES_USER: app\n" +
              "      POSTGRES_PASSWORD: change-this-password\n      POSTGRES_DB: app\n    volumes:\n      - db_data:/var/lib/postgresql/data\n" +
              "    networks: [back]\n  adminer:\n    image: adminer:latest\n    restart: unless-stopped\n    ports:\n      - \"127.0.0.1:8081:8080\"\n" +
              "    networks: [back]\n    depends_on: [db]\n\nvolumes:\n  db_data: {}\n\nnetworks:\n  back: {}\n",
  };

  function state(s) {
    const t = (s.status || "").toLowerCase();
    if (!t) return tag("not deployed", "grey");
    if (t.startsWith("running") && !t.includes("exited")) return tag(s.status, "up");
    if (t.includes("running")) return tag(s.status, "amber");
    return tag(s.status, "down");
  }
  function when(t) { return t ? new Date(t * 1000).toLocaleString() : ""; }

  function showProblems(problems, services) {
    const ul = $("sproblems"); ul.replaceChildren();
    for (const p of problems || []) ul.append(el("li", p));
    const sv = $("ssvcs"); sv.replaceChildren();
    if (services && services.length && !(problems || []).length) {
      sv.append(el("b", "The file is fine. "), document.createTextNode("Services: "));
      sv.append(document.createTextNode(services.map((s) => s.service + " (" + s.image + (s.ports.length ? ", " + s.ports.join(" ") : "") + ")").join("; ")));
    }
  }
  function body() { return JSON.stringify({ name: $("sname").value.trim(), yaml: $("syaml").value }); }
  function busy(on) { for (const id of ["scheck", "ssave", "sdeploy"]) $(id).disabled = on; }
  function nameOk() {
    if (/^[a-z0-9][a-z0-9_-]{0,63}$/.test($("sname").value.trim())) return true;
    $("serr").textContent = "Give the stack a name: small letters, digits, _ and -, starting with a letter or digit."; return false;
  }

  async function check() {
    $("serr").textContent = ""; if (!nameOk()) return;
    busy(true); showProblems([], []); $("ssvcs").textContent = "Checking…";
    const r = await api("/api/compose/stacks/check", { method: "POST", headers: { "Content-Type": "application/json" }, body: body() });
    busy(false); $("ssvcs").textContent = "";
    if (!r.ok) { $("serr").textContent = await errText(r); return; }
    const d = await r.json(); showProblems(d.problems, d.services);
    if (!d.problems.length && (d.vpn || []).length) $("ssvcs").append(el("div", "On the Quick VPN after deploying: port " + d.vpn.join(", ")));   // 6.87.0
  }
  async function save(thenDeploy) {
    $("serr").textContent = ""; if (!nameOk()) return;
    const name = $("sname").value.trim();
    if (!editing && data && data.stacks.some((s) => s.name === name) && !confirm("A stack called \"" + name + "\" exists. Replace its file?")) return;
    busy(true); showProblems([], []);
    const r = await api("/api/compose/stacks/save", { method: "POST", headers: { "Content-Type": "application/json" }, body: body() });
    busy(false);
    if (!r.ok) {
      const m = await errText(r), lines = m.split("\n");
      if (lines.length > 1) { $("serr").textContent = lines[0]; showProblems(lines.slice(1), []); } else $("serr").textContent = m;
      return;
    }
    const d = await r.json(); showProblems([], d.services);
    editing = name; $("sname").disabled = true; $("sftitle").textContent = "Edit stack " + name;
    await load();
    if (thenDeploy) deploy(name);
    else $("ssvcs").prepend(el("b", "Saved. "));
  }

  function progText(j) {
    const p = j.progress || {}, s = p.seconds || 0, t = s < 60 ? s + " s" : Math.floor(s / 60) + " min " + (s % 60) + " s";
    if (j.status !== "running") return (j.status === "done" ? "Done" : "Failed") + " after " + t + ".";
    if (p.parts && p.downloaded < p.parts) return `Downloading images: ${p.downloaded} of ${p.parts} parts done, ${t}.`;
    return "Working… " + t;
  }
  async function deploy(name) {
    $("err").textContent = "";
    const r = await api("/api/compose/stacks/deploy", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
    if (!r.ok) { $("err").textContent = name + ": " + await errText(r); return; }
    follow((await r.json()).job, "Deploy stack " + name);
  }
  async function update(name) {                  // 6.78.0
    if (!confirm("Update the stack \"" + name + "\"?\n\nThe newest version of each service's image is downloaded, then only the containers " +
                 "whose image changed are made again. Volumes and the stack's folders stay. A service may be down for a moment while it restarts.")) return;
    $("err").textContent = "";
    const r = await api("/api/compose/stacks/update", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
    if (!r.ok) { $("err").textContent = name + ": " + await errText(r); return; }
    follow((await r.json()).job, "Update stack " + name);
  }

  /* ---- 6.78.0: a stack's log, every service together; followed every 2 seconds while Follow is on */
  let logName = null, logLines = [], logSince = 0, logTimer = null, logGen = 0;
  const LINE = /^(\S+)\s+\|\s(?:(\d{4}-\d\d-\d\dT[\d:.]+Z) )?(.*)$/;
  function stamp(l) { const m = LINE.exec(l); return m && m[2] ? m[2] : null; }
  function drawLog(stick) {
    const box = $("slogbox"), q = $("slq").value.toLowerCase(), times = $("sltimes").checked;
    const atEnd = box.scrollTop + box.clientHeight >= box.scrollHeight - 30;
    const shown = q ? logLines.filter((l) => l.toLowerCase().includes(q)) : logLines;
    const frag = document.createDocumentFragment();
    for (const l of shown) {
      const m = LINE.exec(l), line = el("div");
      if (m) { line.append(el("span", m[1] + " ", "svc")); if (times && m[2]) line.append(el("span", new Date(m[2]).toLocaleString() + "  ", "t")); }
      const text = m ? m[3] : l;
      if (q) { let i = 0; const lo = text.toLowerCase(); for (let j = lo.indexOf(q); j >= 0; j = lo.indexOf(q, i)) { line.append(text.slice(i, j), el("mark", text.slice(j, j + q.length))); i = j + q.length; } line.append(text.slice(i)); }
      else line.append(text);
      frag.append(line);
    }
    box.replaceChildren(frag);
    $("slnote").textContent = (q ? `${shown.length} of ${logLines.length} lines` : `${logLines.length} lines`) + ($("slfollow").checked ? ", following (new lines every 2 seconds)" : "") + ".";
    if (stick || atEnd) box.scrollTop = box.scrollHeight;
  }
  async function fetchLog(first) {
    const gen = logGen, name = logName;
    if (!name) return;
    const x = await api(`/api/compose/stacks/logs?name=${encodeURIComponent(name)}&tail=${first ? $("sltail").value : "all"}` + (first ? "" : "&since=" + logSince));
    if (gen !== logGen) return;
    if (!x.ok) { $("slnote").textContent = await errText(x); return; }
    const d = await x.json();
    let lines = (d.log || "").split("\n").filter((l) => l !== "");
    if (first) lines.sort((a, b) => (stamp(a) || "").localeCompare(stamp(b) || ""));   // services' lines in time order
    else {
      const last = logLines.map(stamp).filter(Boolean).pop();
      if (last) lines = lines.filter((l) => { const t = stamp(l); return !t || t > last; });
      lines.sort((a, b) => (stamp(a) || "").localeCompare(stamp(b) || ""));
    }
    logLines = (first ? lines : logLines.concat(lines)).slice(-20000);
    logSince = Math.max(0, (d.now || 0) - 1);
    if (first || lines.length) drawLog(first);
  }
  function scheduleLog() {
    clearTimeout(logTimer); logTimer = null;
    if (logName && $("slfollow").checked && !document.hidden) logTimer = setTimeout(async () => { await fetchLog(false); scheduleLog(); }, 2000);
  }
  async function openLog(name) {
    logName = name; logGen++; logLines = [];
    $("slog").hidden = false; $("slogtitle").textContent = "Log of " + name; $("slogbox").textContent = "Loading…"; $("slnote").textContent = "";
    $("slog").scrollIntoView({ block: "nearest" });
    await fetchLog(true); scheduleLog();
  }
  $("sltail").onchange = () => logName && openLog(logName);
  $("slfollow").onchange = () => { drawLog(false); if ($("slfollow").checked) fetchLog(false).then(scheduleLog); else scheduleLog(); };
  $("sltimes").onchange = () => drawLog(false);
  $("slq").addEventListener("input", () => drawLog(false));
  $("slclose").onclick = () => { logName = null; logGen++; clearTimeout(logTimer); $("slog").hidden = true; };
  document.addEventListener("visibilitychange", () => { if (!document.hidden) scheduleLog(); });

  async function follow(jid, title) {
    followJob = jid;
    $("sjob").hidden = false; $("sjobtitle").textContent = title; $("sjobprog").textContent = ""; $("sjobbox").textContent = "Starting…";
    $("sjob").scrollIntoView({ block: "nearest" });
    for (;;) {
      const r = await api("/api/containers/jobs/" + jid);
      if (followJob !== jid) return;
      if (!r.ok) { $("sjobbox").textContent = await errText(r); return; }
      const j = await r.json();
      $("sjobprog").textContent = progText(j);
      $("sjobbox").textContent = j.lines.join("\n") || "Working…"; $("sjobbox").scrollTop = $("sjobbox").scrollHeight;
      if (j.status !== "running") {
        $("sjobtitle").textContent = title + (j.status === "done" ? ": done" : ": failed");
        if (j.status === "failed" && j.error && !j.lines.includes(j.error)) $("sjobbox").textContent += "\n\n" + j.error;
        load(); if (typeof window.load === "function") window.load();
        return;
      }
      await new Promise((res) => setTimeout(res, 1500));
    }
  }
  async function down(s, btn) {
    if (!confirm("Take the stack \"" + s.name + "\" down?\n\nIts containers and networks are removed. Its volumes and the folders of the stack stay, so deploying it again brings it back with its data.")) return;
    btn.disabled = true; $("err").textContent = "";
    const r = await api("/api/compose/stacks/down", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: s.name }) });
    btn.disabled = false;
    if (!r.ok) $("err").textContent = s.name + ": " + await errText(r);
    load(); if (typeof window.load === "function") window.load();
  }
  async function del(s) {
    const typed = prompt("Delete the stack \"" + s.name + "\"? Its compose file and folder (" + s.path.replace(/\/compose\.yaml$/, "") +
                         ", with ./ folders such as ./config) are deleted for good. Volumes stay.\n\nType the stack name to confirm:");
    if (typed === null) return;
    if (typed.trim() !== s.name) { $("err").textContent = "The name did not match; nothing was deleted."; return; }
    const r = await api("/api/compose/stacks/delete", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: s.name }) });
    if (!r.ok) $("err").textContent = s.name + ": " + await errText(r);
    if (editing === s.name) closeForm();
    load();
  }

  function openForm(name, text) {
    editing = name; $("stackform").hidden = false; $("serr").textContent = ""; showProblems([], []);
    $("sname").value = name || ""; $("sname").disabled = !!name; $("stpl").value = "";
    $("sftitle").textContent = name ? "Edit stack " + name : "New stack";
    $("syaml").value = text !== undefined ? text : TEMPLATES.blank;
    (name ? $("syaml") : $("sname")).focus();
  }
  function closeForm() { $("stackform").hidden = true; editing = null; }
  async function edit(s) {
    const r = await api("/api/compose/stacks/file?name=" + encodeURIComponent(s.name));
    if (!r.ok) { $("err").textContent = s.name + ": " + await errText(r); return; }
    openForm(s.name, (await r.json()).yaml);
    $("stackform").scrollIntoView({ block: "start" });
  }

  /* ---- 6.92.0: backups of a stack's folders and volumes */
  let bakName = null;
  function size(n) { return n >= 1073741824 ? (n / 1073741824).toFixed(1) + " GB" : n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB"; }
  function post(path, body) { return api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); }
  async function openBackups(name) {
    bakName = name;
    $("sbak").hidden = false; $("sbaktitle").textContent = "Backups of " + name;
    $("sbak").scrollIntoView({ block: "nearest" });
    const box = $("sbaklist"); box.replaceChildren(el("p", "Loading…", "muted"));
    const r = await api("/api/containers/backups?kind=stack&name=" + encodeURIComponent(name));
    if (bakName !== name) return;
    box.replaceChildren();
    if (!r.ok) { box.append(el("p", "Could not list the backups: " + await errText(r), "crit")); return; }
    const d = await r.json();
    if (!d.connected) { box.append(el("p", "The backup place is not connected (a share or a disk). Check it on the Backups page.", "warn")); return; }
    if (!d.backups.length) { box.append(el("p", "No backups of it yet.", "muted")); return; }
    const t = el("table"), head = el("tr"), tb = el("tbody");
    for (const h of ["Made", "Size", ""]) head.append(el("th", h));
    const th = el("thead"); th.append(head); t.append(th, tb);
    for (const b of d.backups) {
      const tr = el("tr"), td = el("td"), back = el("button", "Put back"), del = el("button", "Delete");
      back.type = del.type = "button";
      back.onclick = async () => {
        if (!confirm(`Put the data of ${new Date(b.when * 1000).toLocaleString()} back into the stack ${name}?\n\nIts containers are stopped meanwhile and started ` +
                     "again. What its folders and volumes hold now is moved aside (named ...before-restore-DATE), not deleted, so you can go back. " +
                     "If its file changed since, deploy it again afterwards.")) return;
        const x = await post("/api/containers/backups/restore", { file: b.file });
        if (!x.ok) { $("err").textContent = await errText(x); return; }
        follow((await x.json()).job, "Put back stack " + name);
      };
      del.onclick = async () => {
        if (!confirm("Delete the backup of " + new Date(b.when * 1000).toLocaleString() + "?")) return;
        const x = await post("/api/containers/backups/delete", { file: b.file });
        if (!x.ok) { $("err").textContent = await errText(x); return; }
        openBackups(name);
      };
      td.append(back, " ", del);
      tr.append(el("td", new Date(b.when * 1000).toLocaleString()), el("td", size(b.size)), td);
      tb.append(tr);
    }
    box.append(t);
  }
  $("sbakgo").onclick = async () => {
    if (!bakName) return;
    const name = bakName;
    $("err").textContent = "";
    const r = await post("/api/containers/backups/run", { kind: "stack", name, stop: $("sbakstop").checked });
    if (!r.ok) { $("err").textContent = await errText(r); return; }
    await follow((await r.json()).job, "Back up stack " + name);
    if (bakName === name) openBackups(name);
  };
  $("sbakclose").onclick = () => { $("sbak").hidden = true; bakName = null; };

  let data = null;
  function card(s) {
    const row = el("div", undefined, "crow");
    const ic = DK.logoBox(s.icon, "stack");
    const mid = el("div"), nm = el("div", undefined, "cname");
    nm.append(el("b", s.name), state(s));
    if (s.updates) { const t = tag(s.updates === 1 ? "1 update" : s.updates + " updates", "amber"); t.title = "Newer images are available: use Update (⬇)"; nm.append(t); }   // 6.80.0
    const meta = el("div", undefined, "meta");
    for (const v of s.services || []) { const x = el("span"); x.append(el("b", v.service), document.createTextNode(" " + v.image + (v.ports.length ? "  " + v.ports.join(" ") : ""))); meta.append(x); }
    const who = el("div", [s.by ? "saved by " + s.by : "", when(s.saved)].filter(Boolean).join(", "), "meta");
    if ((s.vpn || []).length) who.append(document.createTextNode(" · on the VPN: port " + s.vpn.join(", ")));   // 6.87.0
    mid.append(nm, meta, who);
    if ((s.containers || []).length) {             // 6.78.0: its containers, each opening its own page
      const ctrs = el("div", undefined, "ctrs");
      for (const x of s.containers) {
        const a = el("a"); a.href = "/container.html?id=" + encodeURIComponent(x.id); a.title = x.status + " · " + x.image;
        a.append(el("span", undefined, "dot " + (x.state === "running" ? "g" : x.state === "restarting" ? "a" : x.state === "exited" || x.state === "dead" ? "r" : "m")), document.createTextNode(x.name));
        if (x.update === "update" || x.update === "downloaded") { a.append(el("b", " ⬆")); a.title += " · a newer image is available: Update the stack"; }
        ctrs.append(a);
      }
      mid.append(ctrs);
    }
    const acts = el("div", undefined, "acts");
    acts.append(ib("edit", "Edit " + s.name, () => edit(s)), ib("play", "Deploy " + s.name, () => deploy(s.name)),
                ib("update", "Update " + s.name + ": download newer images and make again what changed", () => update(s.name)),
                ib("log", "Log of " + s.name, () => openLog(s.name)),
                ib("backup", "Backups of " + s.name + ": its folders and volumes", () => openBackups(s.name)),
                ib("stop", "Take " + s.name + " down", (e) => down(s, e.currentTarget)));
    const t = ib("trash", "Delete " + s.name, () => del(s));
    if (s.status) { t.disabled = true; t.title = "Take the stack down first"; }
    acts.append(t);
    row.append(ic, mid, acts);
    return row;
  }
  async function load() {
    if (!isAdmin) return;
    const r = await api("/api/compose/stacks");
    if (!r.ok) { $("err").textContent = await errText(r); return; }
    data = await r.json();
    $("stacksec").hidden = !data.installed;
    $("nocompose").hidden = data.compose !== false;            // 6.81.0
    if (data.base) $("sbase").textContent = data.base;
    const box = $("stacklist"); box.replaceChildren();
    if (!data.stacks.length) box.append(el("div", "No stacks yet. Make one with New stack.", "empty"));
    for (const s of data.stacks) box.append(card(s));
  }

  $("snew").onclick = () => openForm(null);
  $("sclose").onclick = closeForm;
  $("scheck").onclick = check;
  $("ssave").onclick = () => save(false);
  $("sdeploy").onclick = () => save(true);
  $("stpl").onchange = () => {
    const t = $("stpl").value; if (!t) return;
    if ($("syaml").value.trim() && $("syaml").value !== TEMPLATES.blank && !confirm("Replace what is in the editor with this example?")) { $("stpl").value = ""; return; }
    $("syaml").value = TEMPLATES[t]; showProblems([], []);
    if (!$("sname").value && !editing && t !== "blank") $("sname").value = t;
  };
  $("syaml").addEventListener("keydown", (e) => {
    if (e.key !== "Tab" || e.ctrlKey || e.altKey || e.metaKey) return;
    e.preventDefault();
    const a = e.target, i = a.selectionStart;
    if (e.shiftKey) {        // Shift+Tab takes up to two spaces off the start of the line
      const ls = a.value.lastIndexOf("\n", i - 1) + 1, n = a.value.slice(ls, ls + 2).match(/^ {0,2}/)[0].length;
      a.setRangeText("", ls, ls + n, "preserve"); return;
    }
    a.setRangeText("  ", i, a.selectionEnd, "end");
  });
  (async () => {
    try { const s = await api("/api/system"); if (s.ok) { const d = await s.json(); isAdmin = !d.panel_role || d.panel_role === "admin"; } } catch (e) {}
    if (isAdmin) { await load(); openDraft(); }
  })();
  /* 6.86.0: a stack made from a template on the Containers page arrives here once, through this tab's sessionStorage */
  function openDraft() {
    let d = null;
    try { d = JSON.parse(sessionStorage.getItem("ap-stack-draft") || "null"); sessionStorage.removeItem("ap-stack-draft"); } catch (e) { d = null; }
    if (!d || typeof d.yaml !== "string" || typeof d.name !== "string" || $("stacksec").hidden) return;
    openForm(null, d.yaml);
    $("sname").value = d.name;
    const note = ["Made from the template " + (d.title || d.name) + ". Read it, change what you like, then Check, and Save and deploy."];
    if (Array.isArray(d.vpn_ports) && d.vpn_ports.length) note.push("Port " + d.vpn_ports.join(" and ") + " goes on the Quick VPN when it is deployed (x-adminpanel: vpn).");
    $("ssvcs").replaceChildren(el("b", note.join(" ")));
    $("stackform").scrollIntoView({ block: "start" });
  }
})();
