/* Docker networks (6.73.0: cards in the style of Portainer, and New network). */
const { el, icon, ib, tile, tag, api, errText } = DK;
const $ = (id) => document.getElementById(id);
let data = null, view = "all", sortBy = "name", desc = false;

function bucket(n) { return n.builtin ? "builtin" : n.container_count ? "used" : n.container_count === 0 ? "unused" : "unknown"; }
function matches(n) {
  const q = $("q").value.trim().toLowerCase();
  if (view === "used" && !n.container_count) return false;
  if (view === "unused" && bucket(n) !== "unused") return false;
  if (view === "builtin" && !n.builtin) return false;
  return !q || [n.name, n.driver, n.project, n.by, ...(n.subnets || []), ...(n.containers || [])].some((x) => (x || "").toLowerCase().includes(q));
}
function sorted(list) {
  const key = { name: (n) => n.name.toLowerCase(), containers: (n) => -(n.container_count || 0), created: (n) => n.created || "" }[sortBy];
  const out = [...list].sort((a, b) => { const x = key(a), y = key(b); return x < y ? -1 : x > y ? 1 : a.name.localeCompare(b.name); });
  return desc ? out.reverse() : out;
}
async function remove(n, btn) {
  if (!confirm("Remove the network \"" + n.name + "\"?\n\nNo container uses it. Compose recreates its own networks when you start the project again.")) return;
  $("err").textContent = ""; btn.disabled = true;
  const r = await api("/api/dnetworks/remove", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: n.name }) });
  if (!r.ok) $("err").textContent = n.name + ": " + await errText(r);
  load();
}
function card(n) {
  const row = el("div", undefined, "crow"), b = bucket(n);
  const ic = el("div", undefined, "cicon"); ic.append(icon("network"));
  const mid = el("div"), nm = el("div", undefined, "cname");
  nm.append(el("b", n.name), b === "builtin" ? tag("Built in", "grey") : b === "used" ? tag("In use", "up") : b === "unused" ? tag("Unused", "grey") : tag("Unknown", "grey"));
  if (n.builtin && n.container_count) nm.append(tag("In use", "up"));
  if (n.internal) nm.append(tag("Internal", "amber"));
  const m1 = el("div", undefined, "meta");
  m1.append(el("span", n.id + " · " + n.driver + " · " + n.scope));
  if (n.subnets && n.subnets.length) { const s = el("span"); s.append(document.createTextNode("Range: "), el("b", n.subnets.join(", "))); m1.append(s); }
  const m2 = el("div", undefined, "meta");
  if (n.project) { const p = el("span"); p.append(document.createTextNode("Compose: "), el("b", n.project)); m2.append(p); }
  if (n.by) m2.append(el("span", "Made in the panel by " + n.by));
  if (n.containers && n.containers.length) {
    const s = el("span"); s.append(icon("box", 13), document.createTextNode(" "), el("b", n.containers.join(", ") + (n.container_count > n.containers.length ? ` +${n.container_count - n.containers.length} more` : "")));
    m2.append(s);
  }
  mid.append(nm, m1); if (m2.childNodes.length) mid.append(m2);
  const tiles = el("div", undefined, "tiles");
  tiles.append(tile("Containers", n.container_count == null ? "?" : String(n.container_count)), tile("Driver", n.driver || "–"),
               tile("Ranges", String((n.subnets || []).length)), tile("Way out", n.internal ? "none" : n.driver === "null" ? "none" : "yes",
               n.internal ? "Internal: the containers reach only each other" : ""));
  const acts = el("div", undefined, "acts");
  if (b === "unused") acts.append(ib("trash", "Remove " + n.name, (e) => remove(n, e.currentTarget)));
  else { const lk = ib("lock", n.builtin ? "Built in: cannot be removed" : "In use: its containers must leave it first", () => {}); lk.disabled = true; acts.append(lk); }
  row.append(ic, mid, tiles, acts);
  return row;
}
function draw() {
  const d = data, box = $("rows"); box.replaceChildren();
  if (!d.installed) { $("banner").textContent = "Docker is not installed on this machine. Install the package " + apPkg("docker.io") + " on the Packages page."; return; }
  if (!d.running) { $("banner").textContent = "Docker is installed but its service is not running" + (d.error ? " (" + d.error + ")" : "") + ". Start the docker service on the Services page."; return; }
  $("summary").hidden = $("listbox").hidden = $("bar").hidden = false;
  const ns = d.networks;
  DK.summary($("summary"), [["all", "Total", "", ns.length], ["used", "In use", "g", ns.filter((n) => n.container_count).length],
    ["unused", "Unused", "m", ns.filter((n) => bucket(n) === "unused").length], ["builtin", "Built in", "m", ns.filter((n) => n.builtin).length]],
    view, (k) => { view = k; draw(); });
  DK.sorts($("sorts"), [["name", "Name", "A–Z", "Z–A"], ["containers", "Containers", "Most", "Fewest"], ["created", "Age", "Oldest", "Newest"]], sortBy, desc,
           (k, ds) => { sortBy = k; desc = ds; draw(); });
  $("qclear").hidden = !$("q").value;
  const list = sorted(ns.filter(matches));
  $("count").textContent = list.length !== ns.length ? `${list.length} of ${ns.length}` : "";
  if (!list.length) box.append(el("div", ns.length ? "No network matches." : "No networks.", "empty"));
  for (const n of list) box.append(card(n));
}
async function load() {
  const r = await api("/api/dnetworks");
  if (!r.ok) { $("err").textContent = await errText(r); return; }
  data = await r.json();
  draw();
}
$("newbtn").onclick = () => { $("newform").hidden = false; $("nerr").textContent = ""; $("nname").focus(); };
$("ncancel").onclick = () => { $("newform").hidden = true; };
$("ngo").onclick = async () => {
  const name = $("nname").value.trim(), subnet = $("nsub").value.trim(), internal = $("nint").checked;
  if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(name)) { $("nerr").textContent = "A name has letters, digits, _ . and -, starting with a letter or digit."; return; }
  if (subnet && !/^\d{1,3}(\.\d{1,3}){3}\/\d{1,2}$/.test(subnet)) { $("nerr").textContent = "An address range is like 172.30.0.0/24, or leave it empty."; return; }
  $("ngo").disabled = true;
  const r = await api("/api/dnetworks/create", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, subnet, internal }) });
  $("ngo").disabled = false;
  if (!r.ok) { $("nerr").textContent = await errText(r); return; }
  $("nname").value = $("nsub").value = ""; $("nint").checked = false; $("newform").hidden = true; $("q").value = name; view = "all";
  load();
};
$("q").addEventListener("input", () => data && draw());
$("qclear").onclick = () => { $("q").value = ""; draw(); $("q").focus(); };
load();
