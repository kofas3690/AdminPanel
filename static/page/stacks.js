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

  let data = null;
  function card(s) {
    const row = el("div", undefined, "crow");
    const ic = el("div", undefined, "cicon"); ic.append(icon("stack"));
    const mid = el("div"), nm = el("div", undefined, "cname");
    nm.append(el("b", s.name), state(s));
    const meta = el("div", undefined, "meta");
    for (const v of s.services || []) { const x = el("span"); x.append(el("b", v.service), document.createTextNode(" " + v.image + (v.ports.length ? "  " + v.ports.join(" ") : ""))); meta.append(x); }
    const who = el("div", [s.by ? "saved by " + s.by : "", when(s.saved)].filter(Boolean).join(", "), "meta");
    mid.append(nm, meta, who);
    const acts = el("div", undefined, "acts");
    acts.append(ib("edit", "Edit " + s.name, () => edit(s)), ib("play", "Deploy " + s.name, () => deploy(s.name)),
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
    if (isAdmin) load();
  })();
})();
