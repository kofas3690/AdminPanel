/* One container (6.77.0), in the style of Portainer's container page: a header with its logo, state and actions, and
   tabs for the overview, the log (followed live), live use with graphs, a console (administrators) and its settings.
   Every value from Docker is put on the page with textContent, never as HTML. */
const { el, api, errText } = DK;
const $ = (id) => document.getElementById(id);
const ID = new URLSearchParams(location.search).get("id") || "";
let c = null, isAdmin = false, tab = "overview";
const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });

function bytes(n) {
  if (typeof n !== "number" || !n) return "";
  const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return (n >= 10 || i === 0 ? n.toFixed(0) : n.toFixed(1)) + " " + u[i];
}
function when(iso) {
  if (!iso || iso.startsWith("0001-")) return "";
  const t = Date.parse(iso); if (isNaN(t)) return iso;
  const s = Math.max(0, Math.round((Date.now() - t) / 1000));
  const ago = s < 120 ? s + " s" : s < 7200 ? Math.round(s / 60) + " min" : s < 172800 ? Math.round(s / 3600) + " h" : Math.round(s / 86400) + " days";
  return new Date(t).toLocaleString() + " (" + ago + " ago)";
}
function kv(rows) {
  const dl = el("dl", undefined, "kv");
  for (const [k, v] of rows) { if (v === "" || v === null || v === undefined) continue; dl.append(el("dt", k)); const dd = el("dd"); if (v instanceof Node) dd.append(v); else dd.textContent = v; dl.append(dd); }
  return dl;
}
function table(head, rows) {
  const w = el("div", undefined, "tbl-wrap"), t = el("table"), th = el("tr"), tb = el("tbody");
  for (const h of head) th.append(el("th", h));
  const thead = el("thead"); thead.append(th); t.append(thead, tb);
  for (const r of rows) { const tr = el("tr"); for (const v of r) { const td = el("td"); if (v instanceof Node) td.append(v); else td.textContent = v; tr.append(td); } tb.append(tr); }
  w.append(t); return w;
}
const code = (t) => el("code", t, "c");

/* ---- the header */
function stateTag(s) {
  if (s.status === "running") return s.health === "unhealthy" ? DK.tag("Unhealthy", "amber") : DK.tag(s.health === "healthy" ? "Healthy" : "Running", "up");
  if (s.status === "paused") return DK.tag("Paused", "grey");
  if (s.status === "restarting") return DK.tag("Restarting", "amber");
  return DK.tag(s.status === "created" ? "Created" : "Stopped", "down");
}
function button(text, fn, title) { const b = el("button", text); b.type = "button"; b.onclick = () => fn(b); if (title) b.title = title; return b; }
function drawHead() {
  const s = c.state || {}, run = s.status === "running";
  $("head").hidden = false;
  $("hicon").replaceChildren(DK.logoBox(c.icon, "box"));
  $("hname").replaceChildren(el("span", c.name), stateTag(s));
  document.title = c.name + " – Container";
  $("hsub").textContent = [c.image, c.compose_project ? "Compose: " + c.compose_project : "", run ? "up since " + when(s.started) : s.finished && !s.finished.startsWith("0001-") ? "stopped " + when(s.finished) : ""].filter(Boolean).join(" · ");
  const a = $("hacts"); a.replaceChildren();
  a.append(run ? button("Stop", (b) => act("stop", b)) : button("Start", (b) => act("start", b)), button("Restart", (b) => act("restart", b)));
  const blocked = (c.recreate_blocked || []).join("; ");   // 7.9.38: what Recreate would refuse, said before it is pressed
  if (isAdmin) {
    const rb = button("Recreate", recreate, blocked ? `It cannot be recreated from the panel, because it has ${blocked}` : "Download the newest version of its image and make the container again with the same settings");
    rb.disabled = !!blocked;
    a.append(rb);
  }
  if (isAdmin && c.schedule) a.append(button("Change schedule", changeSchedule, "Change when it runs, or end the schedule"));   // 7.9.24
  if (isAdmin && c.schedule) a.append(button("Time limit and retries", changeLimits, "Stop a run that takes too long; try a failed run again"));   // 7.9.34
  if (isAdmin && c.can_service) a.append(button("Make it a service", makeService, "Let systemd run it: started at boot and restarted, with the same settings (Podman's Quadlet)"));   // 7.9.19
  if (isAdmin && !run) a.append(button("Remove", remove));
  const u = c.update || {};                         // 6.80.0: a newer version of its image
  const newer = u.status === "update" || u.status === "downloaded";
  $("updnote").hidden = !(newer || (blocked && isAdmin));
  if (!$("updnote").hidden) {
    const cannot = `It cannot be recreated from the panel, because it has ${blocked}. Recreate it on the command line (or with Compose) instead.`;
    $("updnote").replaceChildren(...(newer ? [el("b", u.status === "downloaded" ? "A newer version of its image is downloaded already. " : "A newer version of its image is available. ")] : []),
      document.createTextNode(c.compose_project ? `It belongs to the Compose project ${c.compose_project}: update it there (Update on its stack, or Pull images then Apply).`
        : blocked ? cannot : isAdmin ? "Recreate makes the container again from it, with the same settings." : "An administrator can Recreate it to use it."));
  }
}
async function act(action, b) {
  if (action !== "start" && !confirm((action === "stop" ? "Stop" : "Restart") + " the container \"" + c.name + "\"?")) return;
  b.disabled = true; $("err").textContent = "";
  const r = await post("/api/containers/action", { id: c.id, action });
  if (!r.ok) $("err").textContent = await errText(r);
  await load();
}
async function remove(b) {
  const typed = prompt(`Remove the container "${c.name}"? Its own files are lost; its named volumes are kept.\n\nType its name to confirm:`);
  if (typed === null) return;
  b.disabled = true;
  const r = await post("/api/containers/remove", { id: c.id, name: typed.trim() });
  if (!r.ok) { b.disabled = false; $("err").textContent = await errText(r); return; }
  location.href = "/containers.html";
}

/* ---- recreate: a job, like a download */
function dur(s) { return s < 60 ? s + " s" : Math.floor(s / 60) + " min " + (s % 60) + " s"; }
async function recreate(b) {
  if (c.schedule) {                                  // 7.9.26: a container on a schedule
    if (c.schedule.running) { alert(`"${c.name}" is doing its scheduled run now. Recreate it once the run has ended.`); return; }
    if (!confirm(`Recreate "${c.name}"?\n\nThe newest version of ${c.image} is downloaded. If there is one, the container is made again ` +
                 "from it with the same settings, without starting it: its schedule stays, and its next run uses the new image. " +
                 "If anything goes wrong, the old container is put back.")) return;
    return job(b, "/api/containers/recreate", "Recreate " + c.name);
  }
  if (!confirm(`Recreate "${c.name}"?\n\nThe newest version of ${c.image} is downloaded. If there is one, the container is stopped and made again ` +
               "from it with the same name, ports, folders, volumes, variables and limits, then the old one is removed (its volumes stay). " +
               "If anything goes wrong, the old container is put back.\n\nIts own files outside volumes and folders are lost, as with any new container.")) return;
  return job(b, "/api/containers/recreate", "Recreate " + c.name);
}
async function makeService(b) {                     // 7.9.19
  if (!confirm(`Make "${c.name}" a system service?\n\nsystemd then runs it as ap-${c.name}.service: it starts it at boot and restarts it. ` +
               "The container is stopped and made again with the same name, ports, folders, volumes, variables, limits and health check; " +
               "if the service does not start, the container is put back as it was.\n\nIts own files outside volumes and folders are lost, as with Recreate.")) return;
  return job(b, "/api/containers/make-service", "Make " + c.name + " a service");
}
async function job(b, url, title) {
  b.disabled = true; $("err").textContent = "";
  const r = await post(url, { id: c.id });
  if (!r.ok) { b.disabled = false; $("err").textContent = await errText(r); return; }
  const jid = (await r.json()).job;
  $("jobsec").hidden = false; $("jobtitle").textContent = title; $("jobbox").textContent = "Starting…";
  for (;;) {
    const x = await api("/api/containers/jobs/" + jid);
    if (!x.ok) { $("jobbox").textContent = await errText(x); return; }
    const j = await x.json(), p = j.progress || {};
    $("jobprog").textContent = j.status === "running" ? (p.parts && p.downloaded < p.parts ? `Downloading: ${p.downloaded} of ${p.parts} parts, ${dur(p.seconds || 0)}.` : "Working… " + dur(p.seconds || 0))
                                                      : (j.status === "done" ? "Done" : "Failed") + " after " + dur(p.seconds || 0) + ".";
    $("jobbox").textContent = j.lines.join("\n") || "Working…"; $("jobbox").scrollTop = $("jobbox").scrollHeight;
    if (j.status !== "running") {
      b.disabled = false;
      if (j.status === "failed" && j.error && !j.lines.includes(j.error)) $("jobbox").textContent += "\n\n" + j.error;
      $("jobtitle").textContent = title + (j.status === "done" ? ": done" : ": failed");
      if (j.status === "done" && j.result && j.result.id && j.result.id !== c.id) { history.replaceState(null, "", "?id=" + j.result.id + location.hash); location.reload(); }
      return;
    }
    await new Promise((res) => setTimeout(res, 1500));
  }
}

/* ---- tabs */
const TABS = [["overview", "Overview"], ["runs", "Runs"], ["log", "Log"], ["stats", "Live use"], ["history", "History"], ["console", "Console"], ["settings", "Settings"], ["backups", "Backups"]];
const ADMIN_TABS = ["console", "backups"];
const JOB_TABS = ["runs"];                           // 7.9.29: only for a container on a schedule
function drawTabs() {
  const nav = $("tabs"); nav.hidden = false; nav.replaceChildren();
  for (const [k, label] of TABS) {
    if (ADMIN_TABS.includes(k) && !isAdmin) continue;
    if (JOB_TABS.includes(k) && !(c && c.schedule)) continue;
    const b = el("button", label); b.type = "button"; b.setAttribute("role", "tab"); b.setAttribute("aria-selected", String(tab === k));
    if (tab === k) b.classList.add("on");
    b.onclick = () => { show(k); history.replaceState(null, "", "#" + k); };
    nav.append(b);
  }
}
function show(k) {
  if (ADMIN_TABS.includes(k) && !isAdmin) k = "overview";
  if (JOB_TABS.includes(k) && !(c && c.schedule)) k = "overview";
  if (!TABS.some(([x]) => x === k)) k = "overview";
  tab = k; drawTabs();
  for (const [x] of TABS) $("tab-" + x).hidden = x !== k;
  if (k !== "console") closeConsole();
  if (k === "overview") drawOverview();
  if (k === "log") startLog();
  if (k === "stats") startStats();
  if (k === "history") startHistory();
  if (k === "console") drawConsole();
  if (k === "settings") drawSettings();
  if (k === "backups") drawBackups();
  if (k === "runs") drawRuns();
}

/* ---- 7.9.29: the runs of a container on a schedule, from its service's journal: one row a run, and what each run wrote */
const RUN_WORD = { running: "Running now", ok: "Ended well", failed: "Failed", unknown: "Not known" };
function runResult(r) {
  if (r.status === "failed" && r.reason === "timeout") return "Timed out (stopped: it took too long)";    // 7.9.34
  if (r.status === "failed") return "Failed" + (r.exit_code ? ` (code ${r.exit_code})` : r.signal ? ` (stopped by ${r.signal})` : r.reason ? ` (${r.reason})` : "");
  return RUN_WORD[r.status] || r.status;
}
async function drawRuns() {
  const box = $("tab-runs"); box.replaceChildren();
  const s = c.schedule || {};
  box.append(el("p", `It runs ${s.calendar || "on a schedule"}` + (s.next ? `; next ${s.next}` : "") + ". Each run below is one start by its timer " +
    "(or by Start), as systemd recorded it: when it began, how long it took and how it ended. View shows what that run wrote. " +
    "The journal keeps the last 31 days here, as far back as this server's journal goes.", "muted"));
  const bar = el("p"), again = button("Refresh", () => drawRuns());
  bar.append(again); box.append(bar);
  const r = await api("/api/containers/runs?id=" + encodeURIComponent(c.id));
  if (tab !== "runs") return;
  if (!r.ok) { box.append(el("p", "Could not read its runs: " + (await errText(r)), "crit")); return; }
  const d = await r.json();
  if (!d.runs.length) { box.append(el("p", "No runs yet in the journal. Its first run is " + (s.next || "at its next time") + "; Start runs it once now.", "muted")); return; }
  const fails = d.runs.filter((x) => x.status === "failed").length;
  box.append(el("p", `${d.runs.length} run${d.runs.length === 1 ? "" : "s"}` + (fails ? `, ${fails} failed` : ", none failed") + ` (${d.unit}).`));
  const t = el("table"), tb = el("tbody"), out = el("div");
  t.append(el("thead")); t.tHead.append(el("tr")); for (const h of ["Started", "Took", "Result", "Lines", ""]) t.tHead.rows[0].append(el("th", h));
  for (const x of d.runs) {
    const tr = el("tr"), td = el("td");
    const res = el("td", runResult(x), x.status === "failed" ? "crit" : x.status === "running" ? "warn" : x.status === "ok" ? "" : "muted");
    td.append(button("View", () => viewRun(x, out)));
    tr.append(el("td", new Date(x.start * 1000).toLocaleString()), el("td", x.status === "running" ? "so far " + dur(x.seconds) : dur(x.seconds)), res,
              el("td", String(x.lines)), td);
    tb.append(tr);
  }
  t.append(tb); box.append(t, out);
}
async function viewRun(x, out) {
  out.replaceChildren(el("p", "Reading the run of " + new Date(x.start * 1000).toLocaleString() + "…", "muted"));
  const r = await api("/api/containers/runlog?id=" + encodeURIComponent(c.id) + "&run=" + encodeURIComponent(x.run));
  if (!r.ok) { out.replaceChildren(el("p", "Could not read that run: " + (await errText(r)), "crit")); return; }
  const d = await r.json();
  const text = d.lines.map((l) => new Date(l.t * 1000).toLocaleTimeString() + "  " + (l.systemd ? "[systemd] " : "") + l.text).join("\n");
  const h = el("h3", "The run of " + new Date(x.start * 1000).toLocaleString() + ": " + runResult(d.run || x));
  const dl = button("Download", () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text + "\n"], { type: "text/plain" }));
    a.download = `${c.name}-run-${new Date(x.start * 1000).toISOString().slice(0, 19).replace(/[:T]/g, "-")}.txt`;
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  const pre = el("pre", text || "(it wrote nothing)"); pre.className = "runlog"; pre.tabIndex = 0;
  out.replaceChildren(h, el("p", (d.cut ? `The first ${d.cut} lines are left out; ` : "") + "lines marked [systemd] are systemd's own, about starting and ending it.", "muted"), dl, pre);
  pre.scrollTop = pre.scrollHeight;
}

/* ---- 6.92.0: backups of this container's folders and volumes, in the server's backup place */
async function followJob(jid, title, onDone) {
  $("jobsec").hidden = false; $("jobtitle").textContent = title; $("jobbox").textContent = "Starting…";
  for (;;) {
    const x = await api("/api/containers/jobs/" + jid);
    if (!x.ok) { $("jobbox").textContent = await errText(x); return; }
    const j = await x.json(), p = j.progress || {};
    $("jobprog").textContent = j.status === "running" ? "Working… " + dur(p.seconds || 0) : (j.status === "done" ? "Done" : "Failed") + " after " + dur(p.seconds || 0) + ".";
    $("jobbox").textContent = j.lines.join("\n") || "Working…"; $("jobbox").scrollTop = $("jobbox").scrollHeight;
    if (j.status !== "running") {
      if (j.status === "failed" && j.error && !j.lines.includes(j.error)) $("jobbox").textContent += "\n\n" + j.error;
      $("jobtitle").textContent = title + (j.status === "done" ? ": done" : ": failed");
      if (onDone) onDone(j);
      return;
    }
    await new Promise((res) => setTimeout(res, 1500));
  }
}
function size(n) { return n >= 1073741824 ? (n / 1073741824).toFixed(1) + " GB" : n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB"; }
async function drawBackups() {
  const box = $("tab-backups"); box.replaceChildren();
  box.append(el("p", "A backup saves this container's folders and volumes (its data, not the image) into the server's backup place, set on the Backups page: " +
    "on this server, a backup share or a disk. Put back returns that data to where it was: what is there then is moved aside, not deleted. " +
    "The newest ones are kept (10 unless changed on the Backups page, where they can also be made by themselves on a schedule).", "muted"));
  if (c.compose_project) box.append(el("p", `It belongs to the stack "${c.compose_project}". Back up the whole stack on the Compose page to keep its containers together.`, "warn"));
  const row = el("p"), stopLab = el("label"), stop = el("input"); stop.type = "checkbox"; stop.checked = true;
  stopLab.append(stop, document.createTextNode(" Stop it while it is copied (a database is then copied in one piece; it starts again right after)"));
  const go = button("Back up now", async () => {
    $("err").textContent = ""; go.disabled = true;
    const r = await post("/api/containers/backups/run", { kind: "container", name: c.name, stop: stop.checked });
    if (!r.ok) { go.disabled = false; $("err").textContent = await errText(r); return; }
    followJob((await r.json()).job, "Back up " + c.name, () => { go.disabled = false; drawBackups(); });
  });
  row.append(go, " ", stopLab);
  box.append(row);
  const r = await api("/api/containers/backups?kind=container&name=" + encodeURIComponent(c.name));
  if (!r.ok) { box.append(el("p", "Could not list the backups: " + (await errText(r)), "crit")); return; }
  const d = await r.json();
  if (!d.connected) { box.append(el("p", "The backup place is not connected (a share or a disk). Check it on the Backups page.", "warn")); return; }
  if (!d.backups.length) { box.append(el("p", "No backups of it yet.", "muted")); return; }
  const t = el("table"), tb = el("tbody");
  t.append(el("thead")); t.tHead.append(el("tr")); for (const h of ["Made", "Size", ""]) t.tHead.rows[0].append(el("th", h));
  for (const b of d.backups) {
    const tr = el("tr"), td = el("td");
    const back = button("Put back", async () => {
      if (!confirm(`Put the data of ${new Date(b.when * 1000).toLocaleString()} back into ${c.name}?\n\nIt is stopped meanwhile and started again. ` +
                   "What its folders and volumes hold now is moved aside (named ...before-restore-DATE), not deleted, so you can go back.")) return;
      back.disabled = true;
      const x = await post("/api/containers/backups/restore", { file: b.file });
      if (!x.ok) { back.disabled = false; $("err").textContent = await errText(x); return; }
      followJob((await x.json()).job, "Put back " + c.name, () => { back.disabled = false; });
    });
    const del = button("Delete", async () => {
      if (!confirm("Delete the backup of " + new Date(b.when * 1000).toLocaleString() + "?")) return;
      const x = await post("/api/containers/backups/delete", { file: b.file });
      if (!x.ok) { $("err").textContent = await errText(x); return; }
      drawBackups();
    });
    td.append(back, " ", del);
    tr.append(el("td", new Date(b.when * 1000).toLocaleString()), el("td", size(b.size)), td);
    tb.append(tr);
  }
  t.append(tb); box.append(t);
}

/* ---- overview */
function drawOverview() {
  const s = c.state || {}, box = $("tab-overview");
  const exit = s.status !== "running" && s.exit_code !== null ? String(s.exit_code) + (s.exit_code === 0 ? " (ended normally)" : s.oom_killed ? " (killed: out of memory)" : s.exit_code === 137 ? " (killed)" : s.exit_code === 143 ? " (stopped)" : " (an error)") : "";
  const parts = [kv([
    ["Image", c.image], ["Started", s.status === "running" ? when(s.started) : ""], ["Ended", s.status !== "running" ? when(s.finished) : ""],
    ["Exit code", exit], ["Error", s.error], ["Restarts", c.restarts ? String(c.restarts) : ""],
    ["Restart policy", c.restart_policy && c.restart_policy !== "no" ? c.restart_policy + (c.restart_max ? ` (at most ${c.restart_max})` : "") : (c.service ? "never restarted" : "never restarted by Docker")],
    ["Health check", c.healthcheck ? code(c.healthcheck.test) : ""],
    ["Checked", c.healthcheck ? `every ${c.healthcheck.interval} s; unhealthy after ${c.healthcheck.retries} failures in a row` : ""],
    ["Health", s.health ? s.health + (s.failing_streak ? `, ${s.failing_streak} checks failed in a row` : "") : ""],
    ["Schedule", c.schedule ? "runs " + c.schedule.calendar + (c.schedule.next && c.schedule.next !== "n/a" ? "; next " + c.schedule.next : "") +
      (c.schedule.last && c.schedule.last !== "n/a" ? "; last " + c.schedule.last + (c.schedule.last_ok === false ? (c.schedule.timed_out ? " (stopped: too long)" : " (failed)") : c.schedule.last_ok ? " (ok)" : "") : "") +
      (c.schedule.retry_at ? "; trying again " + c.schedule.retry_at : "") : ""],
    ["Time limit", c.schedule && c.schedule.timeout ? `${c.schedule.timeout} minutes a run` : ""],                                   // 7.9.34
    ["Retries", c.schedule && c.schedule.retries ? `a failed run is tried again up to ${c.schedule.retries} times, ${c.schedule.retry_wait} minutes apart` : ""],
    ["Service", c.service && !c.schedule ? c.service + " (systemd starts it at boot and restarts it; Podman removes the container when it stops)" : ""],
    ["Compose project", c.compose_project], ["Command", c.command && c.command.length ? code(c.command.join(" ")) : ""],
    ["Runs as", c.user || "root (the image's default)"], ["Folder", c.workdir], ["Host name", c.hostname], ["Network mode", c.network_mode],
    ["Ports", c.ports.filter((p) => p.host_port).map((p) => (p.host_ip && p.host_ip !== "0.0.0.0" && p.host_ip !== "::" ? p.host_ip + ":" : "") + p.host_port + " → " + p.container).filter((v, i, a) => a.indexOf(v) === i).join(", ") || "none published"],
    ["Limits", [c.cpus ? c.cpus + " CPUs" : "", c.memory_limit ? bytes(c.memory_limit) + " memory" : ""].filter(Boolean).join(", ") || "none"],
    ["Disk", c.size_rw !== null ? bytes(c.size_rw || 0) + " written by the container" + (c.size_root ? ", " + bytes(c.size_root) + " with its image" : "") : ""],
    ["Log driver", c.log_driver], ["Created", when(c.created)], ["Id", code(c.id)],
  ])];
  if (c.privileged) parts.push(el("p", "This container runs privileged: it has almost the same power over this machine as root.", "warn"));
  else if (c.cap_add && c.cap_add.length) parts.push(el("p", "Extra powers (capabilities): " + c.cap_add.join(", "), "muted"));
  if (s.health_log && s.health_log.length && s.health !== "healthy") parts.push(el("p", "Last health check: " + s.health_log[s.health_log.length - 1], "muted"));
  box.replaceChildren(...parts);
}

/* ---- log: the last lines, then what comes after, every 2 seconds while Follow is on */
let logLines = [], logSince = 0, logTimer = null, logGen = 0;
const MAX_LINES = 20000;
const TS = /^(\d{4}-\d\d-\d\dT[\d:.]+Z) ?/;
function drawLog(stick) {
  const box = $("logbox"), q = $("lq").value.toLowerCase(), times = $("ltimes").checked;
  const atEnd = box.scrollTop + box.clientHeight >= box.scrollHeight - 30;
  const shown = q ? logLines.filter((l) => l.toLowerCase().includes(q)) : logLines;
  const frag = document.createDocumentFragment();
  for (const l of shown.slice(-MAX_LINES)) {
    const m = TS.exec(l), line = el("div");
    if (m && times) line.append(el("span", new Date(m[1]).toLocaleString() + "  ", "t"));
    const text = m ? l.slice(m[0].length) : l;
    if (q) {                                       // mark the search text (as text, never HTML)
      let i = 0, lo = text.toLowerCase();
      for (let j = lo.indexOf(q); j >= 0; j = lo.indexOf(q, i)) { line.append(text.slice(i, j), el("mark", text.slice(j, j + q.length))); i = j + q.length; }
      line.append(text.slice(i));
    } else line.append(text);
    frag.append(line);
  }
  box.replaceChildren(frag);
  box.style.whiteSpace = $("lwrap").checked ? "pre-wrap" : "pre";
  $("lnote").textContent = (q ? `${shown.length} of ${logLines.length} lines` : `${logLines.length} lines`) + ($("lfollow").checked ? ", following (new lines every 2 seconds)" : "") + ".";
  if (stick || atEnd) box.scrollTop = box.scrollHeight;
}
async function fetchLog(first) {
  const gen = logGen;
  const tail = first ? $("ltail").value : "all";
  const x = await api(`/api/containers/logs?id=${encodeURIComponent(ID)}&tail=${tail}` + (first ? "" : "&since=" + logSince));
  if (gen !== logGen) return;
  if (!x.ok) { $("lnote").textContent = await errText(x); return; }
  const d = await x.json();
  let lines = (d.log || "").split("\n"); if (lines.length && lines[lines.length - 1] === "") lines.pop();
  if (!first) {                                   // --since is whole seconds: drop what we already have
    const last = logLines.length ? (TS.exec(logLines[logLines.length - 1]) || [])[1] : null;
    if (last) lines = lines.filter((l) => { const m = TS.exec(l); return !m || m[1] > last; });
  }
  logLines = first ? lines : logLines.concat(lines);
  if (logLines.length > MAX_LINES) logLines = logLines.slice(-MAX_LINES);
  logSince = Math.max(0, (d.now || 0) - 1);
  if (first || lines.length) drawLog(first);
}
function scheduleLog() {
  clearTimeout(logTimer); logTimer = null;
  if (tab === "log" && $("lfollow").checked && !document.hidden) logTimer = setTimeout(async () => { await fetchLog(false); scheduleLog(); }, 2000);
}
async function startLog() {
  logGen++; logLines = []; $("logbox").textContent = "Loading…";
  await fetchLog(true); scheduleLog();
}
$("ltail").onchange = startLog;
$("lfollow").onchange = () => { drawLog(false); if ($("lfollow").checked) fetchLog(false).then(scheduleLog); else scheduleLog(); };
$("ltimes").onchange = $("lwrap").onchange = () => drawLog(false);
$("lq").addEventListener("input", () => drawLog(false));
$("ldown").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([logLines.join("\n") + "\n"], { type: "text/plain" }));
  a.download = (c ? c.name : "container") + "-" + new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-") + ".log";
  document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
};

/* ---- live use: a sample every 5 seconds, the last 120 kept, drawn as two small graphs */
let samples = [], statsTimer = null;
function chart(svg, values, max, color) {
  const NS = "http://www.w3.org/2000/svg", W = 600, H = 160, n = 120;
  svg.replaceChildren();
  for (const f of [0.25, 0.5, 0.75]) {
    const g = document.createElementNS(NS, "line");
    g.setAttribute("x1", 0); g.setAttribute("x2", W); g.setAttribute("y1", H * f); g.setAttribute("y2", H * f);
    g.setAttribute("stroke", "currentColor"); g.setAttribute("stroke-opacity", ".12"); g.setAttribute("vector-effect", "non-scaling-stroke");
    svg.append(g);
  }
  const pts = values.map((v, i) => [(W * (n - values.length + i)) / (n - 1), v === null ? null : H - (Math.min(v, max) / max) * (H - 4) - 2]);
  const d = pts.filter((p) => p[1] !== null).map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join(" ");
  if (d) {
    const area = document.createElementNS(NS, "path"), line = document.createElementNS(NS, "path");
    const first = pts.find((p) => p[1] !== null), last = [...pts].reverse().find((p) => p[1] !== null);
    area.setAttribute("d", d + ` L${last[0].toFixed(1)} ${H} L${first[0].toFixed(1)} ${H} Z`); area.setAttribute("fill", color); area.setAttribute("fill-opacity", ".12");
    line.setAttribute("d", d); line.setAttribute("fill", "none"); line.setAttribute("stroke", color); line.setAttribute("stroke-width", "2");
    line.setAttribute("vector-effect", "non-scaling-stroke"); line.setAttribute("stroke-linejoin", "round");
    svg.append(area, line);
  }
  const scale = svg.parentElement.querySelector(".scale");          // the scale is text beside the graph, which is stretched to fit
  if (scale) scale.textContent = "top of the graph: " + max + "%";
}
function drawStats() {
  const s = samples.length ? samples[samples.length - 1] : null, run = (c.state || {}).status === "running";
  $("stiles").replaceChildren(
    DK.tile("CPU", run && s && s.cpu !== null ? s.cpu.toFixed(1) + "%" : "–"),
    DK.tile("Memory", run && s ? (s.mem || "").split(" / ")[0] || "–" : "–", s ? s.mem : ""),
    DK.tile("Memory %", run && s && s.mem_pct !== null ? s.mem_pct.toFixed(1) + "%" : "–"),
    DK.tile("Network in / out", run && s ? s.net || "–" : "–", "since the container started"),
    DK.tile("Disk read / write", run && s ? s.block || "–" : "–", "since the container started"),
    DK.tile("Processes", run && s && s.pids !== null ? String(s.pids) : "–"));
  const cpu = samples.map((x) => x.cpu), mem = samples.map((x) => x.mem_pct);
  const cmax = Math.max(100, ...cpu.filter((v) => v !== null).map((v) => Math.ceil(v / 100) * 100));
  const cs = getComputedStyle(document.documentElement);
  chart($("cpuchart"), cpu, cmax, cs.getPropertyValue("--accent").trim() || "#4c9aff");
  chart($("memchart"), mem, 100, cs.getPropertyValue("--ok").trim() || "#3fb950");
  $("snote").textContent = run ? "A sample every 5 seconds while this tab is open; the last 10 minutes are kept on this page." : "The container is not running.";
}
async function statsTick() {
  statsTimer = null;
  if (tab !== "stats" || document.hidden) return;
  if ((c.state || {}).status === "running") {
    const x = await api("/api/containers/stats");
    if (x.ok) {
      const s = ((await x.json()).stats || {})[ID];
      samples.push(s || { cpu: null, mem_pct: null });
      if (samples.length > 120) samples.shift();
    }
  }
  if (tab === "stats") { drawStats(); statsTimer = setTimeout(statsTick, 5000); }
}
function startStats() { drawStats(); if (!statsTimer) statsTick(); }
document.addEventListener("visibilitychange", () => {
  if (document.hidden) return;
  if (tab === "stats" && !statsTimer) statsTick();
  if (tab === "log") scheduleLog();
});

/* ---- console (administrators): a shell inside the container, as docker exec -it */
let con = null;
function closeConsole() {
  if (!con) return;
  try { if (con.ws) con.ws.close(); } catch (e) {}
  try { con.term.dispose(); } catch (e) {}
  con = null;
}
function drawConsole() {
  const box = $("tab-console");
  if (con) return;
  if ((c.state || {}).status !== "running") { box.replaceChildren(el("p", "The container is not running. Start it to open a console.", "muted")); return; }
  const bar = el("div", undefined, "consolebar"), sel = el("select"), go = el("button", "Open a console"), stop = el("button", "Close the console");
  for (const [v, t] of [["auto", "bash, or sh if it has no bash"], ["sh", "sh"], ["bash", "bash"], ["ash", "ash (Alpine)"]]) sel.append(new Option(t, v));
  stop.disabled = true;
  const tbox = el("div"); tbox.id = "consolebox"; tbox.hidden = true;
  const note = el("p", "A shell inside the container, as docker exec -it would open. It closes after 15 minutes without typing. " +
    "Containers that run privileged or have system folders of this machine mounted have no console here: use the Terminal.", "muted");
  go.onclick = () => {
    closeConsole();
    tbox.hidden = false; tbox.replaceChildren();
    const term = new Terminal({ cursorBlink: true, fontSize: 13, scrollback: 3000, theme: { background: "#000000" } });
    const fit = new FitAddon.FitAddon(); term.loadAddon(fit); term.open(tbox); fit.fit();
    const enc = new TextEncoder();
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${location.host}/api/containers/console?id=${encodeURIComponent(c.id)}&shell=${sel.value}&cols=${term.cols}&rows=${term.rows}`);
    ws.binaryType = "arraybuffer";
    let opened = false;
    con = { ws, term, fit };
    ws.onopen = () => { opened = true; go.disabled = true; stop.disabled = false; term.focus(); };
    ws.onmessage = (e) => { if (e.data instanceof ArrayBuffer) term.write(new Uint8Array(e.data)); };
    ws.onclose = () => {
      go.disabled = false; stop.disabled = true;
      term.write(opened ? "\r\n[console closed]\r\n" : "\r\n[could not open: not signed in as an administrator, or too many consoles open]\r\n");
    };
    term.onData((d) => { if (ws.readyState === WebSocket.OPEN) ws.send(enc.encode(d)); });
    term.onResize(({ cols, rows }) => { if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "resize", cols, rows })); });
  };
  stop.onclick = () => { if (con && con.ws) con.ws.close(); };
  bar.append(el("span", "Shell:", "muted"), sel, go, stop);
  box.replaceChildren(note, bar, tbox);
}
window.addEventListener("resize", () => { if (con) try { con.fit.fit(); } catch (e) {} });

/* ---- settings */
/* ---- 6.96.0: limits and restart policy, changed in place (administrators) */
let limitsNote = "";
function limitsBox() {
  const box = el("div", undefined, "schedbox");
  box.append(el("h3", "Limits and restart"));
  const now = [c.memory_limit ? bytes(c.memory_limit) + " of memory" : "no memory limit", c.cpus ? c.cpus + " CPUs" : "no CPU limit",
    c.restart_policy && c.restart_policy !== "no" ? "restarts: " + c.restart_policy + (c.restart_max ? ` (at most ${c.restart_max} tries)` : "") : "not restarted by Docker"];
  box.append(el("p", "Now: " + now.join(", ") + ".", "muted"));
  if (!isAdmin) { box.append(el("p", "Administrators can change these.", "muted")); return box; }
  if (c.compose_project) {
    box.append(el("p", `It belongs to the Compose project "${c.compose_project}", whose file would put the old values back at the next deploy. Set them in its file (mem_limit, cpus, restart), then deploy it.`, "muted"));
    return box;
  }
  const row = el("div", undefined, "row");
  const mk = (label, input) => { const l = el("label", label + " "); l.append(input); row.append(l); return input; };
  const mem = mk("Memory (MB)", el("input")); mem.type = "number"; mem.min = 6; mem.step = 1; mem.style.width = "110px";
  mem.placeholder = c.memory_limit ? String(Math.round(c.memory_limit / 1048576)) : "no limit";
  const cpu = mk("CPUs", el("input")); cpu.type = "number"; cpu.min = 0.01; cpu.step = 0.25; cpu.style.width = "90px";
  cpu.placeholder = c.cpus ? String(c.cpus) : "no limit";
  const rs = mk("Restart", el("select"));
  for (const [v, t] of [["", "keep as it is"], ["no", "never"], ["on-failure", "after an error"], ["unless-stopped", "always, unless stopped by hand"], ["always", "always"]]) {
    const o = el("option", t); o.value = v; rs.append(o);
  }
  const max = mk("at most", el("input")); max.type = "number"; max.min = 0; max.max = 999; max.style.width = "70px"; max.placeholder = "any";
  const tries = max.parentElement; tries.append(" tries"); tries.hidden = true;
  rs.onchange = () => { tries.hidden = rs.value !== "on-failure"; };
  const save = button("Save", async () => {
    const body = { id: c.id };
    if (mem.value !== "") body.memory_mb = Number(mem.value);
    if (cpu.value !== "") body.cpus = Number(cpu.value);
    if (rs.value) { body.restart = rs.value; if (rs.value === "on-failure" && max.value) body.restart_max = Number(max.value); }
    if (Object.keys(body).length === 1) { msg.textContent = "Change something first."; return; }
    save.disabled = true; msg.textContent = "Saving…"; $("err").textContent = "";
    const r = await post("/api/containers/limits", body);
    save.disabled = false;
    if (!r.ok) { msg.textContent = ""; $("err").textContent = await errText(r); return; }
    let res = {}; try { res = await r.json(); } catch (e) { /* an older panel answers without a body */ }
    limitsNote = res.note || (c.service ? "Saved in its service too, so it stays after a restart or reboot." : "Saved. It applies at once, without a restart.");
    await load();
    limitsNote = "";
  });
  save.classList.add("primary");
  const msg = el("span", limitsNote, "muted");
  box.append(row, el("p", "", ""), save, " ", msg);
  box.append(el("p", "Leave a box empty to keep it as it is. Docker cannot take a limit away from a container, so a limit can be raised or lowered here, not removed. "
    + "A memory limit below what it uses now is refused, as the kernel would stop it. Recreate and automatic updates keep these values.", "muted"));
  return box;
}

function drawSettings() {
  const parts = [limitsBox()];
  parts.push(el("h3", "Ports"));
  parts.push(c.ports.length ? table(["In the container", "On this machine"], c.ports.map((p) => [p.container, p.host_port ? (p.host_ip && p.host_ip !== "0.0.0.0" && p.host_ip !== "::" ? p.host_ip + ":" : "all addresses, port ") + p.host_port : "not published"])) : el("p", "None.", "muted"));
  parts.push(el("h3", "Storage"));
  parts.push(c.mounts.length ? table(["In the container", "From", "Kind", "Access"], c.mounts.map((m) => [m.destination, m.type === "volume" ? "volume " + m.name : m.source, m.type, m.rw ? "read and write" : "read only"])) : el("p", "Nothing mounted: its files are lost when it is removed.", "muted"));
  parts.push(el("h3", "Networks"));
  parts.push(c.networks.length ? table(["Network", "Address", "Gateway", "MAC", "Names"], c.networks.map((n) => [n.name, [n.ip, n.ipv6].filter(Boolean).join(", "), n.gateway, n.mac, n.aliases.join(", ")])) : el("p", "None.", "muted"));
  parts.push(el("h3", "Environment"));
  if (!c.env.length) parts.push(el("p", "None.", "muted"));
  else {
    parts.push(table(["Name", "Value"], c.env.map(([k, v, hid]) => [k, c.env_values ? (hid ? (v === "(hidden)" ? "hidden: the name looks like a secret" : v) : v) : ""])));
    parts.push(el("p", c.env_values ? "Values whose name looks like a secret (password, token, key...) and passwords inside addresses are never sent to this page." : "Only administrators see the values.", "muted"));
  }
  parts.push(el("h3", "Labels"));
  parts.push(c.labels.length ? table(["Label", "Value"], c.labels) : el("p", "None.", "muted"));
  $("tab-settings").replaceChildren(...parts);
}

/* ---- loading */
async function load() {
  const r = await api("/api/containers/inspect?id=" + encodeURIComponent(ID));
  if (!r.ok) { $("err").textContent = r.status === 400 || r.status === 404 ? "No such container (it may have been removed or recreated). Go back to all containers." : await errText(r); return false; }
  c = await r.json();
  drawHead();
  if (tab === "overview") drawOverview();
  if (tab === "settings") drawSettings();
  if (tab === "console" && !con) drawConsole();
  return true;
}
(async () => {
  if (!/^[0-9a-f]{64}$/.test(ID)) { $("err").textContent = "No container chosen. Go back to all containers."; return; }
  try { const s = await api("/api/system"); if (s.ok) { const d = await s.json(); isAdmin = !d.panel_role || d.panel_role === "admin"; } } catch (e) {}
  if (await load()) show((location.hash || "#overview").slice(1));   // #runs (7.9.29) is where a failed run's alert leads
})();

/* ---- 7.9.23: History: CPU, memory and network of this container, a sample a minute, kept seven days (containerhistory.py) */
let histView = null;
function mb(n) { return n >= 1e9 ? (n / 1e9).toFixed(2) + " GB" : Math.round(n / 1e6) + " MB"; }
function startHistory() {
  if (histView) return histView.load();
  histView = apHistory({
    box: $("chist"), sel: $("chrange"), note: $("chnote"),
    url: (rng) => "/api/containers/history?name=" + encodeURIComponent(c.name) + "&rng=" + rng,
    charts: [
      { key: "cpu", title: "CPU (% of this machine)", unit: "%", max: 0, series: [["cpu", "--d1", "CPU"]] },
      { key: "mem", title: "Memory", unit: "B", max: 0, maxKey: "mem_limit", series: [["mem", "--d2", "Used"]] },
      { key: "net", title: "Network", unit: "B/s", max: 0, smooth: true, fill: true, series: [["rx", "--d1", "In"], ["tx", "--d2", "Out"]] },
    ],
    noteText: (d) => {
      const pk = d.peak || {};
      $("chpeak").textContent = pk.mem ? `Highest in this time: memory ${mb(pk.mem)}` + (pk.cpu != null ? `, CPU ${pk.cpu.toFixed(1)} %` : "") +
        (d.mem_limit ? ` (limit ${mb(d.mem_limit)})` : ". A memory limit of about " + mb(pk.mem * 1.5) + " would leave it room.") : "";
      return d.points.length < 2
        ? "Collecting data: a sample is taken once a minute while the container runs, and kept seven days. The first points appear after a couple of minutes."
        : "One point per " + (d.step >= 3600 ? d.step / 3600 + " h" : d.step / 60 + " min") + " (averages). Gaps mean the container or the panel was not running. " +
          "The history follows the name, so it goes on after Recreate.";
    },
  });
}

/* ---- 7.9.24: a scheduled container's times */
async function changeLimits(b) {                     // 7.9.34
  const s = c.schedule;
  const t = prompt(`Stop a run of "${c.name}" after how many minutes? 0 for no limit (a run then stops after 12 hours at the latest).`, String(s.timeout || 0));
  if (t === null) return;
  const r = prompt("If a run fails (or is stopped), try it again how many times? 0 to 3.", String(s.retries || 0));
  if (r === null) return;
  let w = s.retry_wait || 5;
  if (+r > 0) {
    const v = prompt("How many minutes between tries? 1 to 120.", String(w));
    if (v === null) return;
    w = v;
  }
  const body = { id: c.id, timeout: Math.round(+t), retries: Math.round(+r), retry_wait: Math.round(+w) };
  if (![body.timeout, body.retries, body.retry_wait].every(Number.isFinite)) { $("err").textContent = "Type whole numbers."; return; }
  b.disabled = true; $("err").textContent = "";
  const res = await post("/api/containers/joblimits", body);
  b.disabled = false;
  if (!res.ok) { $("err").textContent = await errText(res); return; }
  load();
}

async function changeSchedule(b) {
  const v = prompt(`When should "${c.name}" run? A systemd calendar time, such as:\n  daily\n  hourly\n  *-*-* 03:30:00   (every day at 03:30)\n  Mon..Fri *-*-* 18:00:00\n  Sun *-*-* 04:00:00\n\nType off to end the schedule (the container stays, and Start still runs it).`, c.schedule.calendar);
  if (v === null || !v.trim() || v.trim() === c.schedule.calendar) return;
  b.disabled = true; $("err").textContent = "";
  const r = await post("/api/containers/schedule", { id: c.id, schedule: v.trim() });
  b.disabled = false;
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  load();
}
