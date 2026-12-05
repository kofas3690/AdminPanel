/* Volumes (6.73.0: cards in the style of Portainer, and New volume). */
const { el, icon, ib, tile, tag, api, errText } = DK;
const $ = (id) => document.getElementById(id);
let data = null, view = "all", sortBy = "name", desc = false;

function used(v) { return v.used_by && v.used_by.length ? true : v.links == null ? null : v.links > 0; }
function matches(v) {
  const q = $("q").value.trim().toLowerCase(), u = used(v);
  if (view === "used" && u !== true) return false;
  if (view === "unused" && u !== false) return false;
  return !q || [v.name, v.project, v.by, ...(v.used_by || [])].some((x) => (x || "").toLowerCase().includes(q));
}
function sorted(list) {
  const key = { name: (v) => v.name.toLowerCase(), size: (v) => -DK.sizeOf(v.size), created: (v) => v.created || "" }[sortBy];
  const out = [...list].sort((a, b) => { const x = key(a), y = key(b); return x < y ? -1 : x > y ? 1 : a.name.localeCompare(b.name); });
  return desc ? out.reverse() : out;
}
async function remove(v, btn) {
  const typed = prompt("Removing the volume deletes its data for good.\n\nType the volume name to confirm:\n" + v.name);
  if (typed === null) return;
  $("err").textContent = ""; btn.disabled = true;
  const r = await api("/api/volumes/remove", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: v.name, confirm: typed.trim() }) });
  if (!r.ok) $("err").textContent = v.name + ": " + await errText(r);
  load();
}
function card(v) {
  const row = el("div", undefined, "crow"), u = used(v);
  const ic = el("div", undefined, "cicon"); ic.append(icon("volume"));
  const mid = el("div"), nm = el("div", undefined, "cname");
  nm.append(el("b", v.name), u === true ? tag("In use", "up") : u === false ? tag("Unused", "grey") : tag("Unknown", "grey"));
  if (v.anonymous) nm.append(tag("Anonymous", "grey"));
  const m1 = el("div", undefined, "meta");
  if (v.created) { const t = el("span"); t.append(icon("clock", 13), document.createTextNode(" Made " + new Date(v.created).toLocaleString())); m1.append(t); }
  if (v.project) { const p = el("span"); p.append(document.createTextNode("Compose: "), el("b", v.project)); m1.append(p); }
  if (v.by) m1.append(el("span", "Made in the panel by " + v.by));
  mid.append(nm, m1);
  if (v.used_by && v.used_by.length) { const m2 = el("div", undefined, "meta"); const s = el("span"); s.append(icon("box", 13), document.createTextNode(" Used by "), el("b", v.used_by.join(", "))); m2.append(s); mid.append(m2); }
  const tiles = el("div", undefined, "tiles");
  tiles.append(tile("Size", v.size || "–"), tile("Containers", u === null ? "?" : String(v.used_by ? v.used_by.length : v.links)), tile("Driver", v.driver || "–"),
               tile("Compose", v.project ? "yes" : "no", v.project));
  const acts = el("div", undefined, "acts");
  if (u === false) acts.append(ib("trash", "Remove " + v.name, (e) => remove(v, e.currentTarget)));
  else { const lk = ib("lock", u ? "In use: stop and remove its containers first" : "Unknown use", () => {}); lk.disabled = true; acts.append(lk); }
  row.append(ic, mid, tiles, acts);
  return row;
}
function draw() {
  const d = data, box = $("rows"); box.replaceChildren();
  if (!d.installed) { $("banner").textContent = "Docker is not installed on this machine. Install the package " + apPkg("docker.io") + " on the Packages page."; return; }
  if (!d.running) { $("banner").textContent = "Docker is installed but its service is not running" + (d.error ? " (" + d.error + ")" : "") + ". Start the docker service on the Services page."; return; }
  $("summary").hidden = $("listbox").hidden = $("bar").hidden = false;
  const n = { all: d.volumes.length, used: d.volumes.filter((v) => used(v) === true).length, unused: d.volumes.filter((v) => used(v) === false).length };
  DK.summary($("summary"), [["all", "Total", "", n.all], ["used", "In use", "g", n.used], ["unused", "Unused", "m", n.unused]], view, (k) => { view = k; draw(); });
  DK.sorts($("sorts"), [["name", "Name", "A–Z", "Z–A"], ["size", "Size", "Largest", "Smallest"], ["created", "Age", "Oldest", "Newest"]], sortBy, desc,
           (k, ds) => { sortBy = k; desc = ds; draw(); });
  $("qclear").hidden = !$("q").value;
  const list = sorted(d.volumes.filter(matches));
  $("count").textContent = list.length !== d.volumes.length ? `${list.length} of ${d.volumes.length}` : "";
  if (!list.length) box.append(el("div", d.volumes.length ? "No volume matches." : "No volumes yet.", "empty"));
  for (const v of list) box.append(card(v));
}
async function load() {
  const r = await api("/api/volumes");
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  data = await r.json();
  draw();
}
$("newbtn").onclick = () => { $("newform").hidden = false; $("verr").textContent = ""; $("vname").focus(); };
$("vcancel").onclick = () => { $("newform").hidden = true; };
$("vgo").onclick = async () => {
  const name = $("vname").value.trim();
  if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(name)) { $("verr").textContent = "A name has letters, digits, _ . and -, starting with a letter or digit."; return; }
  $("vgo").disabled = true;
  const r = await api("/api/volumes/create", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
  $("vgo").disabled = false;
  if (!r.ok) { $("verr").textContent = await errText(r); return; }
  $("vname").value = ""; $("newform").hidden = true; $("q").value = name; view = "all";
  load();
};
$("q").addEventListener("input", () => data && draw());
$("qclear").onclick = () => { $("q").value = ""; draw(); $("q").focus(); };
load();
