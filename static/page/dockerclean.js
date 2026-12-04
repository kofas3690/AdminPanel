/* Docker disk (6.97.0): what Docker keeps that nothing uses, and removing what is ticked. Every value from Docker goes on the
   page with textContent. Stopped containers, unused images and the build cache are ticked for you; volumes never are. */
const { el, api, errText } = DK;
const $ = (id) => document.getElementById(id);
const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
let data = null;
const ticked = { containers: new Set(), images: new Set(), volumes: new Set(), cache: true };

function bytes(n) {
  if (n === null || n === undefined) return "?";
  const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0, v = n;
  while (v >= 1000 && i < u.length - 1) { v /= 1000; i++; }
  return (i ? v.toFixed(v < 10 ? 1 : 0) : String(v)) + " " + u[i];
}
function chosenSize() {
  if (!data) return 0;
  let s = 0;
  for (const c of data.containers) if (ticked.containers.has(c.id)) s += c.size;
  for (const i of data.images) if (ticked.images.has(i.id)) s += i.size;
  for (const v of data.volumes) if (ticked.volumes.has(v.name)) s += v.size;
  if (ticked.cache && data.build_cache.entries) s += data.build_cache.size;
  return s;
}
function drawGo() {
  const n = ticked.containers.size + ticked.images.size + ticked.volumes.size + (ticked.cache && data.build_cache.entries ? 1 : 0);
  $("gosum").textContent = n ? `${n} chosen, about ${bytes(chosenSize())} freed` : "Nothing chosen.";
  $("go").disabled = !n || data.running;
  $("volconfirm").hidden = !ticked.volumes.size;
}
function box(kind, key, on) {
  const b = el("input"); b.type = "checkbox"; b.checked = on;
  b.onchange = () => { if (kind === "cache") ticked.cache = b.checked; else if (b.checked) ticked[kind].add(key); else ticked[kind].delete(key); drawGo(); };
  return b;
}
function group(title, total, note, items) {
  const g = el("section", undefined, "grp"), h = el("h2", title);
  h.append(el("span", total, "muted"));
  g.append(h);
  if (note) g.append(el("p", note, "muted"));
  if (!items.length) g.append(el("p", "Nothing.", "muted"));
  for (const it of items) g.append(it);
  return g;
}
function item(check, name, size, sub) {
  const d = el("label", undefined, "item");
  d.append(check, el("span", name, "nm"), el("span", bytes(size), "sz"));
  if (sub) d.append(el("span", sub, "sub"));
  return d;
}
function draw() {
  const d = data, t = d.totals;
  const tiles = $("tiles"); tiles.replaceChildren();
  const tile = (k, v) => { const x = el("div", k, "muted"); x.append(el("b", v)); tiles.append(x); };
  tile("Free on Docker's disk", bytes(d.free));
  tile("Could be freed", bytes(t.containers + t.images + t.volumes + t.build_cache));
  tile("of it in volumes (data)", bytes(t.volumes));
  tiles.hidden = false;
  const gs = [];
  gs.push(group("Stopped containers", bytes(t.containers),
    "Removed without their volumes, which stay." + (d.kept.compose_containers ? ` ${d.kept.compose_containers} stopped or running container(s) of Compose projects are left: take down or delete their stack on the Compose page instead.` : ""),
    d.containers.map((c) => item(box("containers", c.id, ticked.containers.has(c.id)), c.name || c.id.slice(0, 12), c.size, `${c.image} · ${c.status}`))));
  gs.push(group("Images no container uses", bytes(t.images),
    "Downloaded again if a container needs one later. An image a stopped container uses shows up here once that container is removed: press Look again.",
    d.images.map((i) => item(box("images", i.id, ticked.images.has(i.id)), i.name || "(no name) " + i.id.replace("sha256:", "").slice(0, 12), i.size, i.created ? "made " + i.created.slice(0, 16) : ""))));
  gs.push(group("Volumes no container uses", bytes(t.volumes),
    "Their data is gone for good once removed, so none is ticked for you. A volume of a stack that was taken down keeps that stack's data until it is deployed again.",
    d.volumes.map((v) => item(box("volumes", v.name, ticked.volumes.has(v.name)), v.anonymous ? "(no name) " + v.name.slice(0, 12) : v.name, v.size,
      v.project ? `data of the stack ${v.project}, kept when it was taken down` : v.anonymous ? "made by a container for itself; that container is gone" : ""))));
  const c = d.build_cache;
  gs.push(group("Build cache", bytes(c.size), "Left over from building images. All that no build is using now goes; the next build of those images takes longer.",
    c.entries ? [item(box("cache", "", ticked.cache), `${c.entries} cache entries`, c.size, "")] : []));
  $("groups").replaceChildren(...gs);
  $("gobar").hidden = false;
  drawGo();
}
async function load(keepTicks) {
  $("err").textContent = ""; $("wait").hidden = false;
  const r = await api("/api/docker/cleanup");
  $("wait").hidden = true;
  if (!r.ok) { $("err").textContent = r.status === 403 ? "Only administrators can free Docker's space." : await errText(r); return; }
  data = await r.json();
  if (!keepTicks) {
    ticked.containers = new Set(data.containers.map((c) => c.id));
    ticked.images = new Set(data.images.map((i) => i.id));
    ticked.volumes = new Set(); ticked.cache = true;
  } else {
    for (const k of ["containers", "images"]) ticked[k] = new Set(data[k].map((x) => x.id).filter((id) => ticked[k].has(id)));
    ticked.volumes = new Set(data.volumes.map((v) => v.name).filter((n) => ticked.volumes.has(n)));
  }
  draw();
}
$("go").onclick = async () => {
  const body = { containers: [...ticked.containers], images: [...ticked.images], volumes: [...ticked.volumes],
                 build_cache: ticked.cache && data.build_cache.entries > 0, confirm: $("voltyped").value };
  const nv = body.volumes.length;
  if (!confirm(`Remove what is ticked, about ${bytes(chosenSize())}?` + (nv ? `\n\n${nv} volume(s) are among them: their data is gone for good.` : "") + "\n\nRemoved containers and images cannot be brought back here (images can be downloaded again).")) return;
  $("err").textContent = ""; $("go").disabled = true;
  const r = await post("/api/docker/cleanup/run", body);
  if (!r.ok) { $("err").textContent = await errText(r); drawGo(); return; }
  follow((await r.json()).job);
};
async function follow(jid) {
  $("jobsec").hidden = false; $("jobtitle").textContent = "Freeing space…"; $("jobres").textContent = "";
  for (;;) {
    const x = await api("/api/containers/jobs/" + jid);
    if (!x.ok) { $("jobbox").textContent = await errText(x); return; }
    const j = await x.json();
    $("jobbox").textContent = (j.lines || []).join("\n");
    if (j.status !== "running") {
      const res = j.result || {};
      $("jobtitle").textContent = j.status === "done" ? "Done" : "Done, with problems";
      $("jobres").textContent = `Freed about ${bytes(res.freed || 0)}.` + (res.free_after !== undefined && res.free_after !== null ? ` Free on Docker's disk now: ${bytes(res.free_after)}.` : "")
        + ((res.skipped || []).length ? ` ${res.skipped.length} skipped because they were in use by then.` : "") + (j.error ? " " + j.error : "");
      $("voltyped").value = "";
      load(false);
      return;
    }
    await new Promise((ok) => setTimeout(ok, 1500));
  }
}
$("again").onclick = () => { load(false); loadLogs(); };
load(false);

/* ---- 6.98.0: container logs */
let logData = null;
async function loadLogs() {
  const r = await api("/api/docker/cleanup/logs");
  if (!r.ok) return;                                   // the main section already says why
  logData = await r.json();
  const d = logData, def = d.default;
  $("logsec").hidden = false;
  $("logdef").textContent = d.daemon_error ? "Docker's settings file cannot be read: " + d.daemon_error
    : !["json-file", "local", ""].includes(def.driver) ? `Docker keeps logs with the ${def.driver} driver, not in files here, so these limits do not apply.`
    : def.max_size ? `New containers now keep at most ${def.max_size.replace(/m$/, " MB").replace(/g$/, " GB").replace(/k$/, " KB")} in ${def.max_file || 1} file(s) each. All container logs take ${bytes(d.total)} now.`
    : `New containers keep their whole log: there is no limit. All container logs take ${bytes(d.total)} now.`;
  $("lsize").value = def.max_size && [...$("lsize").options].some((o) => o.value === def.max_size) ? def.max_size : "10m";   // no limit yet: 10 MB suggested
  if (def.max_file) $("lfiles").value = [...$("lfiles").options].some((o) => o.value === def.max_file) ? def.max_file : "3";
  const tb = $("logrows"); tb.replaceChildren();
  for (const c of d.containers) {
    const tr = el("tr");
    const lim = c.driver !== "json-file" && c.driver !== "local" ? c.driver + " (not kept here)" : c.max_size ? `${c.max_size} × ${c.max_file || 1}` : "none: it grows forever";
    const td = el("td");
    if (c.driver === "json-file" && c.size > 0) {
      const b = el("button", "Empty"); b.type = "button";
      b.onclick = async () => {
        if (!confirm(`Empty the log of ${c.name} (${bytes(c.size)})? What it holds is gone.`)) return;
        b.disabled = true;
        const x = await post("/api/docker/cleanup/logs/empty", { id: c.id });
        if (!x.ok) { b.disabled = false; $("err").textContent = await errText(x); return; }
        loadLogs();
      };
      td.append(b);
    }
    tr.append(el("td", c.name + (c.project ? " (stack " + c.project + ")" : "")), el("td", bytes(c.size)), el("td", lim, c.max_size || c.driver !== "json-file" ? "" : "warn"), td);
    tb.append(tr);
  }
}
$("lsave").onclick = async () => {
  $("lmsg").textContent = "Saving…"; $("err").textContent = "";
  const r = await post("/api/docker/cleanup/logs/default", { max_size: $("lsize").value, max_file: Number($("lfiles").value) });
  if (!r.ok) { $("lmsg").textContent = ""; $("err").textContent = await errText(r); return; }
  $("lmsg").textContent = "Saved. Docker reads it when it restarts.";
  const keep = logData && logData.live_restore;
  const stays = (logData ? logData.containers : []).filter((c) => c.running && c.restart === "no").map((c) => c.name);
  $("restartnote").textContent = keep ? "Docker keeps containers running while it restarts here (live restore), so restarting it now is safe."
    : "Restarting Docker stops every container for a moment. Those with a restart policy start again by themselves" +
      (stays.length ? "; these have none and stay stopped until you start them: " + stays.join(", ") + "." : ". Every running one has one.") +
      " Or leave it: the new default is used from the next time Docker or the server restarts.";
  $("restartbox").hidden = false;
  loadLogs();
};
$("rgo").onclick = async () => {
  $("rmsg").textContent = "Restarting Docker…"; $("rgo").disabled = true;
  const r = await post("/api/docker/cleanup/logs/restart-docker", { confirm: $("rtyped").value });
  $("rgo").disabled = false;
  if (!r.ok) { $("rmsg").textContent = ""; $("err").textContent = await errText(r); return; }
  $("rmsg").textContent = "Docker restarted."; $("rtyped").value = "";
  load(false); loadLogs();
};
loadLogs();
