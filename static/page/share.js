/* 7.9.132: the page of a shared link. The link's secret is after the #, so no server log or other site ever has it. */
const $ = (id) => document.getElementById(id);
const token = decodeURIComponent(location.hash.slice(1));
const size = (n) => { const u = ["bytes", "KB", "MB", "GB"]; let i = 0; while (n >= 1024 && i < 3) { n /= 1024; i++; } return `${i ? n.toFixed(1) : n} ${u[i]}`; };
const post = (what, body) => fetch("/api/share/" + what, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
async function why(r) { try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; } catch (e) {} return `It did not work (${r.status}).`; }
function said(t, bad) { $("said").textContent = t; $("said").className = bad ? "crit" : "muted"; }
async function look() {
  try {
    const r = await post("open", { token });
    if (!r.ok) { $("name").textContent = "Shared file"; $("about").textContent = await why(r); $("f").hidden = true; return; }
    const d = await r.json();
    document.title = $("name").textContent = d.name;
    $("about").textContent = `${size(d.size)}. The link works until ${new Date(d.expires * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}` + (d.left === null ? "." : `, for ${d.left} more download${d.left === 1 ? "" : "s"}.`);
    $("pwl").hidden = !d.password; $("pw").required = d.password; $("f").hidden = false;
    if (d.password) $("pw").focus();
  } catch (e) { $("about").textContent = "Could not reach the server."; }
}
$("f").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("go").disabled = true; said("Starting\u2026");
  try {
    const r = await post("start", { token, password: $("pw").value });
    if (!r.ok) { said(await why(r), true); if (r.status === 404) $("f").hidden = true; else $("pw").select(); return; }
    const a = document.createElement("a");
    a.href = (await r.json()).url; a.download = ""; document.body.append(a); a.click(); a.remove();
    said("The download has started. Look in your browser\u2019s downloads.");
    $("pw").value = "";
  } catch (e2) { said("Could not reach the server.", true); } finally { $("go").disabled = false; }
});
window.addEventListener("hashchange", () => location.reload());
look();
