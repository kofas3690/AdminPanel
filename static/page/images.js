/* Images (6.75.0: cards in the style of Portainer). Every value from Docker goes on the page with textContent. */
const { el, icon, ib, tile, tag, api, errText } = DK;
const $ = (id) => document.getElementById(id);
let data = null, view = "all", sortBy = "name", desc = false, isAdmin = false, openId = null;
const detailCache = {};

const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
function label(im) { return im.dangling ? "(no name) " + im.id.slice(0, 12) : im.repository + ":" + im.tag; }
function kind(im) { return im.used ? "used" : im.dangling ? "dangling" : "unused"; }
function matches(im) {
  if (view !== "all" && (view === "unused" ? kind(im) === "used" : kind(im) !== view)) return false;
  const q = $("q").value.trim().toLowerCase();
  return !q || [im.id, ...(im.tags || []), ...(im.used_by || [])].some((x) => (x || "").toLowerCase().includes(q));
}
function sorted(list) {
  const key = { name: (im) => (im.dangling ? "￿" : "") + label(im).toLowerCase(), size: (im) => -DK.sizeOf(im.size),
                created: (im) => im.created_at || 0 }[sortBy];
  const out = [...list].sort((a, b) => { const x = key(a), y = key(b); return x < y ? -1 : x > y ? 1 : a.id.localeCompare(b.id); });
  return desc ? out.reverse() : out;
}

async function remove(im, btn) {
  const n = (im.tags || []).length;
  const what = n > 1 ? "the image " + im.id.slice(0, 12) + " and its " + n + " names (" + im.tags.join(", ") + ")" : "the image " + label(im);
  if (!confirm("Remove " + what + "? It is downloaded again if a container needs it later.")) return;
  $("err").textContent = ""; btn.disabled = true;
  const r = await post("/api/images/remove", { id: im.id });
  if (!r.ok) $("err").textContent = label(im) + ": " + await errText(r);
  load();
}
async function prune(all) {
  const ask = all ? "Remove every image that no container uses (" + data.images.filter((i) => !i.used).length + " now)?\n\nStopped containers keep their images. The others are downloaded again when needed."
                  : "Remove all dangling images (nameless leftovers)?";
  if (!confirm(ask)) return;
  const b = $(all ? "pruneall" : "prune"), old = b.textContent;
  $("err").textContent = ""; b.disabled = true; b.textContent = "Removing…";
  const r = await post(all ? "/api/images/prune-unused" : "/api/images/prune");
  if (!r.ok) $("err").textContent = await errText(r);
  else { $("out").hidden = false; $("out").textContent = (await r.json()).output; }
  b.disabled = false; b.textContent = old;
  load();
}

function dl(rows) {
  const d = el("dl");
  for (const [k, v] of rows) {
    if (v === null || v === undefined || v === "" || (Array.isArray(v) && !v.length)) continue;
    const dd = el("dd");
    if (v instanceof Node) dd.append(v); else dd.textContent = Array.isArray(v) ? v.join("\n") : v;
    if (Array.isArray(v)) dd.style.whiteSpace = "pre-wrap";
    d.append(el("dt", k), dd);
  }
  return d;
}
function code(text) { return el("code", text); }
async function detail(im, box) {
  box.replaceChildren(el("div", "Loading…", "muted"));
  let d = detailCache[im.id];
  if (!d) {
    const r = await api("/api/images/inspect?id=" + encodeURIComponent(im.id));
    if (!r.ok) { box.replaceChildren(el("div", await errText(r), "crit")); return; }
    d = detailCache[im.id] = await r.json();
  }
  const env = el("div");
  for (const [k, v, hidden] of d.env || []) { const line = el("div"); line.append(code(k + "=" + v)); if (hidden) line.title = "A secret-looking value is hidden"; env.append(line); }
  const run = [...(d.entrypoint || []), ...(d.cmd || [])].join(" ");
  box.replaceChildren(dl([
    ["Id", code(d.id)], ["Names", d.tags], ["Made", d.created ? new Date(d.created).toLocaleString() : ""],
    ["System", [d.os, d.arch, d.variant].filter(Boolean).join(" / ")], ["Layers", d.layers ? String(d.layers) : ""],
    ["Runs", run ? code(run) : ""], ["Working folder", d.workdir], ["User", d.user],
    ["Ports it offers", d.ports], ["Data folders", d.volumes], ["Variables", (d.env || []).length ? env : ""],
    ["Labels", (d.labels || []).map(([k, v]) => k + " = " + v)], ["Digests", d.digests],
    ["Used by", (d.used_by || []).length ? d.used_by.join(", ") : "no container"],
  ]));
}

function card(im) {
  const row = el("div", undefined, "crow" + (openId === im.id ? " sel" : ""));
  const ic = DK.logoBox(im.icon, "box");
  const mid = el("div"), nm = el("div", undefined, "cname");
  nm.append(el("b", label(im)), im.used ? tag("In use", "up") : im.dangling ? tag("Dangling", "amber") : tag("Unused", "grey"));
  if (im.update) { const t = tag(im.update === "downloaded" ? "Newer one here" : "Newer version", "amber");   // 6.80.0
    t.title = im.update === "downloaded" ? "A newer version is downloaded: recreate its containers to use it" : "The registry has a newer version: recreate its containers (Recreate downloads it)"; nm.append(t); }
  mid.append(nm);
  if ((im.tags || []).length > 1) {
    const t = el("div", undefined, "tagline"); t.append(el("span", "Also:", "muted"));
    for (const x of im.tags.slice(1)) t.append(code(x));
    mid.append(t);
  }
  const m1 = el("div", undefined, "meta");
  m1.append(el("span", "Id " + im.id.slice(0, 12)));
  if (im.created) { const s = el("span"); s.append(icon("clock", 13), document.createTextNode(" Made " + im.created)); if (im.created_at) s.title = new Date(im.created_at * 1000).toLocaleString(); m1.append(s); }
  mid.append(m1);
  if ((im.used_by || []).length) { const m2 = el("div", undefined, "meta"), s = el("span"); s.append(icon("box", 13), document.createTextNode(" Used by "), el("b", im.used_by.join(", "))); m2.append(s); mid.append(m2); }
  const tiles = el("div", undefined, "tiles");
  tiles.append(tile("Size", im.size || "–"), tile("Containers", String((im.used_by || []).length)), tile("Names", String((im.tags || []).length)),
               tile("Made", (im.created || "–").replace(/ ago$/, ""), im.created));
  const acts = el("div", undefined, "acts");
  const box = el("div", undefined, "detail"); box.hidden = openId !== im.id;
  acts.append(ib("info", "Details of " + label(im), () => {
    openId = openId === im.id ? null : im.id; box.hidden = openId !== im.id; row.classList.toggle("sel", !box.hidden);
    if (!box.hidden) detail(im, box);
  }));
  if (isAdmin && !im.dangling) acts.append(ib("play", "Start a new container from " + label(im), () => { location.href = "/containers.html?image=" + encodeURIComponent(label(im)); }));
  if (!im.used) acts.append(ib("trash", "Remove " + label(im), (e) => remove(im, e.currentTarget)));
  else { const lk = ib("lock", "In use: remove its containers first", () => {}); lk.disabled = true; acts.append(lk); }
  row.append(ic, mid, tiles, acts, box);
  if (!box.hidden) detail(im, box);
  return row;
}

function draw() {
  const d = data, box = $("rows"); box.replaceChildren();
  if (!d.installed) { $("banner").textContent = "Docker is not installed on this machine. Install the package " + apPkg("docker.io") + " on the Packages page."; return; }
  if (!d.running) { $("banner").textContent = "Docker is installed but its service is not running" + (d.error ? " (" + d.error + ")" : "") + ". Start the docker service on the Services page."; return; }
  $("summary").hidden = $("listbox").hidden = $("bar").hidden = false;
  $("banner").textContent = d.disk ? "Images use " + d.disk.size + " of disk; " + d.disk.reclaimable + " could be freed by removing the unused ones." : "";
  const n = { all: d.images.length, used: 0, unused: 0, dangling: 0 };
  for (const im of d.images) { n[kind(im)]++; if (kind(im) === "dangling") n.unused++; }
  DK.summary($("summary"), [["all", "Total", "", n.all], ["used", "In use", "g", n.used], ["unused", "Unused", "m", n.unused], ["dangling", "Dangling", "a", n.dangling]],
             view, (k) => { view = k; draw(); });
  DK.sorts($("sorts"), [["name", "Name", "A–Z", "Z–A"], ["size", "Size", "Largest", "Smallest"], ["created", "Age", "Oldest", "Newest"]], sortBy, desc,
           (k, ds) => { sortBy = k; desc = ds; draw(); });
  $("prune").hidden = !n.dangling;
  $("pruneall").hidden = !isAdmin || !n.unused;
  $("pullbtn").hidden = !isAdmin;
  $("qclear").hidden = !$("q").value;
  const list = sorted(d.images.filter(matches));
  $("count").textContent = list.length !== d.images.length ? `${list.length} of ${d.images.length}` : "";
  if (!list.length) box.append(el("div", d.images.length ? "No image matches." : "No images yet." + (isAdmin ? " Download one with Download an image." : ""), "empty"));
  for (const im of list) box.append(card(im));
}
async function load() {
  const r = await api("/api/images");
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  data = await r.json();
  for (const k of Object.keys(detailCache)) delete detailCache[k];
  draw();
}

/* downloads run as a job on the server (the Containers page's), followed here until they end */
function dur(s) { return s < 60 ? s + " s" : Math.floor(s / 60) + " min " + (s % 60) + " s"; }
function progText(j) {
  const p = j.progress || {}, t = dur(p.seconds || 0);
  if (j.status !== "running") return (j.status === "done" ? "Done" : "Failed") + " after " + t + ".";
  if (!p.parts) return "Working… " + t;
  if (p.downloaded < p.parts) return `Downloading: ${p.downloaded} of ${p.parts} parts done, ${t}. Large parts take a while and show no amount until they are done.`;
  if (p.unpacked < p.parts) return `Unpacking: ${p.unpacked} of ${p.parts} parts, ${t}.`;
  return "Finishing… " + t;
}
let following = null;
async function follow(jid, title) {
  following = jid;
  $("jobsec").hidden = false; $("jobtitle").textContent = title; $("jobprog").textContent = ""; $("jobbox").textContent = "Starting…";
  for (;;) {
    const r = await api("/api/containers/jobs/" + jid);
    if (following !== jid) return;
    if (!r.ok) { $("jobbox").textContent = await errText(r); return; }
    const j = await r.json();
    $("jobprog").textContent = progText(j);
    $("jobbox").textContent = j.lines.join("\n") || "Working…"; $("jobbox").scrollTop = $("jobbox").scrollHeight;
    if (j.status !== "running") {
      $("jobtitle").textContent = title + (j.status === "done" ? ": done" : ": failed");
      if (j.status === "failed" && j.error && !j.lines.includes(j.error)) $("jobbox").textContent += "\n\n" + j.error;
      $("pullgo").disabled = false;
      load();
      return;
    }
    await new Promise((res) => setTimeout(res, 1500));
  }
}
async function startPull() {
  const image = $("pimage").value.trim();
  $("perr").textContent = "";
  if (!/^[a-zA-Z0-9][a-zA-Z0-9._/:@+-]{0,254}$/.test(image)) { $("perr").textContent = "Type an image name such as nginx:1.27."; return; }
  $("pullgo").disabled = true;
  const r = await post("/api/containers/pull", { image });
  if (!r.ok) { $("pullgo").disabled = false; $("perr").textContent = await errText(r); return; }
  follow((await r.json()).job, "Download " + image);
}
async function resumeJobs() {
  const r = await api("/api/containers/jobs");
  if (!r.ok) return;
  const j = ((await r.json()).jobs || []).find((x) => x.status === "running" && x.kind === "pull");
  if (j) follow(j.id, j.title);
}

$("pullbtn").onclick = () => { $("pullbox").hidden = false; $("perr").textContent = ""; $("pimage").focus(); };
$("pullcancel").onclick = () => { $("pullbox").hidden = true; };
$("pullgo").onclick = startPull;
$("pimage").addEventListener("keydown", (e) => { if (e.key === "Enter") startPull(); });
$("prune").onclick = () => prune(false);
$("pruneall").onclick = () => prune(true);
$("q").addEventListener("input", () => data && draw());
$("qclear").onclick = () => { $("q").value = ""; draw(); $("q").focus(); };
(async () => {
  try { const s = await api("/api/system"); if (s.ok) { const d = await s.json(); isAdmin = !d.panel_role || d.panel_role === "admin"; } } catch (e) {}
  await load();
  if (isAdmin) resumeJobs();
})();
