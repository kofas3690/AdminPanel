/* 7.9.68: the Overview page's meters, in the style of the new look: a segmented bar for each filesystem's capacity, an
   upright segmented health meter, a temperature ruler, and two needle dials for how fast the disks read and write.
   They sit under the CPU, memory, disk and network cards; the graphs stay as they were. Everything is drawn with DOM
   and SVG nodes and textContent (no HTML from the server). Reads /api/meters every 5 seconds while the page is shown. */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const box = $("meters");
  if (!box) return;
  const NS = "http://www.w3.org/2000/svg";
  const SEGS = 24, HSEGS = 20;
  let prev = null, peak = 0, timer = null;

  function svg(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function el(tag, cls, text, parent) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }
  function bytes(n) {
    if (n == null) return "–";
    const u = ["B", "KB", "MB", "GB", "TB", "PB"];
    let i = 0;
    while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
    return (n >= 100 || i === 0 ? n.toFixed(0) : n.toFixed(1)) + " " + u[i];
  }
  const level = (p) => (p >= 95 ? "crit" : p >= 85 ? "warn" : "");

  /* ---------- capacity: one segmented bar per filesystem ---------- */
  function bar(percent, parent) {
    const b = el("div", "segbar " + level(percent), null, parent);
    b.setAttribute("role", "img");
    b.setAttribute("aria-label", Math.round(percent) + "% used");
    const lit = Math.round((percent / 100) * SEGS);
    for (let i = 0; i < SEGS; i++) el("i", i < lit ? "on" : "", null, b);
    return b;
  }
  function capacity(disks, more) {
    const grid = $("capgrid");
    grid.replaceChildren();
    let used = 0, total = 0;
    for (const d of disks) {
      used += d.used; total += d.total;
      const col = el("div", "capcol", null, grid);
      const name = el("div", "capname", d.mount, col);
      name.title = d.device;
      el("div", "capnum", bytes(d.used) + " / " + bytes(d.total), col);
      bar(d.percent, col);
    }
    if (!disks.length) el("p", "muted", "No filesystems could be read.", grid);
    $("capsum").textContent = total ? bytes(used) + " / " + bytes(total) : "";
    const pct = total ? (used / total) * 100 : 0;
    $("cappct").textContent = total ? Math.round(pct) + "%" : "";
    $("capmini").style.setProperty("--p", pct.toFixed(1) + "%");
    $("capmore").hidden = !more;
    $("capmore").textContent = more ? "and " + more + " more on the Storage page" : "";
  }

  /* ---------- health: an upright meter of 20 segments, ember at the bottom to teal at the top ---------- */
  function health(h) {
    const m = $("hmeter");
    // clear bands, as on a drive's health meter: ember at the bottom, amber, then teal for the healthy half
    if (!m.children.length) for (let i = 0; i < HSEGS; i++) el("i", i < HSEGS / 4 ? "b-crit" : i < HSEGS / 2 ? "b-warn" : "b-ok", null, m);
    const lit = Math.round((h.score / 100) * HSEGS);
    Array.prototype.forEach.call(m.children, (s, i) => s.classList.toggle("on", i < lit));
    m.style.setProperty("--at", h.score + "%");
    m.setAttribute("aria-label", "Health " + h.score + " of 100");
    $("hscore").textContent = String(h.score);
    $("hword").textContent = h.word;
    $("hword").className = "hword " + (h.score >= 85 ? "ok" : h.score >= 60 ? "warn" : "crit");
    $("hwhy").textContent = h.reasons.length
      ? "Lowered by: " + h.reasons.map((r) => r.why + " (-" + r.points + ")").join(", ")
      : "Nothing is lowering the score. The server is working steadily.";
  }

  /* ---------- temperature: a ruler that slides under a fixed pointer ---------- */
  function tempWord(c, high) {
    const hi = high || 85;
    return c >= hi ? ["Hot", "crit"] : c >= hi - 10 ? ["Warm", "warn"] : c >= hi - 35 ? ["Normal", "ok"] : ["Cool", "ok"];
  }
  function tempColor(c, high) {
    const hi = high || 85;
    return c >= hi ? "var(--crit)" : c >= hi - 10 ? "var(--warn)" : c >= hi - 35 ? "var(--d2)" : "var(--d1)";
  }
  function temperature(t) {
    const tb = $("tempbox");
    tb.replaceChildren();
    if (!t) {
      // an empty ruler, so the card keeps its shape, and why there is no reading
      const s0 = svg("svg", { viewBox: "0 0 280 70", class: "ruler none", "aria-hidden": "true" }, tb);
      for (let d = 20; d <= 60; d++) {
        const x = 140 + (d - 40) * 7, major = d % 5 === 0;
        svg("line", { x1: x, x2: x, y1: major ? 22 : 28, y2: 40, class: major ? "tk major" : "tk" }, s0);
        if (major && x > 16 && x < 264) svg("text", { x: x, y: 14, class: "tl", "text-anchor": "middle" }, s0).textContent = d + "°C";
      }
      const v0 = el("div", "tempval", null, tb);
      el("b", null, "–", v0);
      el("span", null, "°C", v0);
      el("p", "muted tempnone", "No temperature sensors here. Virtual machines usually have none.", tb);
      return;
    }
    const W = 280, H = 70, mid = W / 2, px = 7;   // px pixels for each degree
    const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "ruler", role: "img", "aria-label": t.c.toFixed(0) + " degrees Celsius" }, tb);
    const c0 = Math.floor(t.c - mid / px), c1 = Math.ceil(t.c + mid / px);
    for (let d = c0; d <= c1; d++) {
      const x = mid + (d - t.c) * px;
      if (x < 2 || x > W - 2) continue;
      const major = d % 5 === 0;
      svg("line", { x1: x, x2: x, y1: major ? 22 : 28, y2: 40, class: major ? "tk major" : "tk" }, s);
      if (major && x > 16 && x < W - 16) svg("text", { x: x, y: 14, class: "tl", "text-anchor": "middle" }, s).textContent = d + "°C";
      svg("rect", { x: x - px / 2, y: 46, width: px + 0.5, height: 3, fill: tempColor(d, t.high) }, s);
    }
    svg("line", { x1: mid, x2: mid, y1: 16, y2: 44, class: "tptr" }, s);
    svg("path", { d: `M${mid - 7} 58 L${mid} 50 L${mid + 7} 58 Z`, class: "tptr2" }, s);
    const v = el("div", "tempval", null, tb);
    el("b", null, t.c.toFixed(0), v);
    el("span", null, "°C", v);
    const [word, cls] = tempWord(t.c, t.high);
    el("div", "tempword " + cls, word + (t.high ? " · high at " + t.high.toFixed(0) + "°C" : ""), tb);
    if (t.label) el("div", "muted tempsrc", t.label, tb);
  }

  /* ---------- disk speed: two needle dials ---------- */
  const STEPS = [10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000];   // MB/s at the top of the scale
  function needle(id, label, mbs, max, kind) {
    const host = $(id);
    host.replaceChildren();
    const s = svg("svg", { viewBox: "0 0 140 140", class: "ndial " + kind, role: "img", "aria-label": label + " " + mbs.toFixed(1) + " megabytes a second" }, host);
    svg("circle", { cx: 70, cy: 70, r: 64, class: "bezel" }, s);
    svg("circle", { cx: 70, cy: 70, r: 57, class: "face" }, s);
    const a0 = 135, span = 270;   // degrees: from bottom left, clockwise over the top
    for (let i = 0; i <= 20; i++) {
      const a = ((a0 + (span * i) / 20) * Math.PI) / 180, major = i % 5 === 0;
      const r1 = major ? 46 : 50, r2 = 55;
      svg("line", { x1: 70 + r1 * Math.cos(a), y1: 70 + r1 * Math.sin(a), x2: 70 + r2 * Math.cos(a), y2: 70 + r2 * Math.sin(a), class: major ? "nt major" : "nt" }, s);
    }
    const f = Math.max(0, Math.min(1, mbs / max));
    const a = ((a0 + span * f) * Math.PI) / 180;
    svg("line", { x1: 70 - 8 * Math.cos(a), y1: 70 - 8 * Math.sin(a), x2: 70 + 40 * Math.cos(a), y2: 70 + 40 * Math.sin(a), class: "nd" }, s);
    svg("circle", { cx: 70, cy: 70, r: 4, class: "hub" }, s);
    svg("text", { x: 70, y: 106, "text-anchor": "middle", class: "nv" }, s).textContent = mbs < 10 ? mbs.toFixed(1) : mbs.toFixed(0);
    svg("text", { x: 70, y: 119, "text-anchor": "middle", class: "nl" }, s).textContent = label;
  }
  function speeds(d) {
    let r = 0, w = 0, ready = false;
    if (prev && d.io.read != null && prev.read != null && d.time > prev.time) {
      const dt = d.time - prev.time;
      r = Math.max(0, (d.io.read - prev.read) / dt) / 1048576;
      w = Math.max(0, (d.io.write - prev.write) / dt) / 1048576;
      ready = true;
    }
    prev = { read: d.io.read, write: d.io.write, time: d.time };
    peak = Math.max(peak, r, w);
    const max = STEPS.find((x) => x >= peak * 1.1) || STEPS[STEPS.length - 1];
    needle("rdial", "Read", r, max, "rd");
    needle("wdial", "Write", w, max, "wr");
    const st = $("iostats");
    st.replaceChildren();
    const item = (k, v) => { const b = el("div", "iost", null, st); el("span", "muted", k, b); el("b", null, v, b); };
    if (d.io.read == null) { el("p", "muted", "This machine does not report disk reads and writes.", st); return; }
    item("Scale", "0 to " + max + " MB/s");
    item("Peak (this visit)", ready ? peak.toFixed(peak < 10 ? 1 : 0) + " MB/s" : "–");
    item("Total read", bytes(d.io.read));
    item("Total written", bytes(d.io.write));
  }

  async function tick() {
    if (document.hidden) return;
    try {
      const r = await fetch("/api/meters");
      if (!r.ok) return;
      const d = await r.json();
      box.hidden = false;
      capacity(d.disks || [], d.more_disks || 0);
      if (d.health) health(d.health);
      temperature(d.temp);
      speeds(d);
    } catch (e) { /* the next tick tries again */ }
  }
  tick();
  timer = setInterval(tick, 5000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) tick(); });
  window.addEventListener("pagehide", () => clearInterval(timer));
})();
