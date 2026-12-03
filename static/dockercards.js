/* Shared pieces of the Docker pages in the style of Portainer (6.73.0): Volumes and Docker networks; stacks on Compose (6.74.0); Images (6.75.0). Text only: every
   value from Docker is put on the page with textContent, never as HTML. */
const DK = (() => {
  const SVG = {
    volume: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3v12c0 1.7-3.6 3-8 3s-8-1.3-8-3V6ZM4 6c0 1.7 3.6 3 8 3s8-1.3 8-3M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
    network: "M12 3v6M5 15v-3h14v3M12 9a1 1 0 1 0 0 .01M3 15h4v6H3zM10 15h4v6h-4zM17 15h4v6h-4z",
    trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6",
    lock: "M6 11h12v9H6zM8 11V8a4 4 0 0 1 8 0v3",
    clock: "M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z",
    box: "M21 8.5 12 3 3 8.5v7L12 21l9-5.5v-7ZM12 3v18M3 8.5l9 5.5 9-5.5",
    stack: "M12 3 3 7.5l9 4.5 9-4.5L12 3ZM3 12l9 4.5 9-4.5M3 16.5 12 21l9-4.5",
    edit: "M4 20h4L19 9l-4-4L4 16v4ZM13.5 6.5l4 4",
    play: "M7 4.5v15l12-7.5-12-7.5Z",
    stop: "M6 6h12v12H6z",
    info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM12 11v5M12 8v.01",
    update: "M12 4v11M7 10l5 5 5-5M5 20h14",
    log: "M6 3h9l4 4v14H6zM9 9h6M9 13h7M9 17h5",
    backup: "M4 5h16v4H4zM5 9v10h14V9M10 13h4",       // 6.92.0
  };
  function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined && text !== null) e.textContent = text; if (cls) e.className = cls; return e; }
  function icon(name, size) {
    const NS = "http://www.w3.org/2000/svg", s = document.createElementNS(NS, "svg"), p = document.createElementNS(NS, "path");
    s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor"); s.setAttribute("stroke-width", "1.8");
    s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round"); s.setAttribute("aria-hidden", "true");
    if (size) s.style.cssText = `width:${size}px;height:${size}px;vertical-align:-2px`;
    p.setAttribute("d", SVG[name]); s.append(p); return s;
  }
  /* 6.76.0: the box at the left of a card: the logo of the app when the server knows one, else the drawn icon
     (also when the logo cannot be loaded, e.g. no internet) */
  function logoBox(logo, fallback) {
    const box = el("div", undefined, "cicon");
    if (logo && /^[a-z0-9][a-z0-9-]{0,79}$/.test(logo)) {
      const img = document.createElement("img");
      img.alt = ""; img.loading = "lazy"; img.decoding = "async"; img.src = "/api/containers/logo/" + logo + ".png";
      img.onerror = () => { box.classList.remove("haslogo"); box.replaceChildren(icon(fallback)); };
      box.classList.add("haslogo"); box.append(img);
    } else box.append(icon(fallback));
    return box;
  }
  function ib(name, label, fn) { const b = el("button", undefined, "ib"); b.type = "button"; b.title = label; b.setAttribute("aria-label", label); b.append(icon(name)); b.onclick = fn; return b; }
  function tile(k, v, title) { const t = el("div", undefined, "tile"); t.append(el("div", k, "k"), el("div", v, "v")); if (title) t.title = title; return t; }
  function tag(text, kind) { return el("span", text, "state " + kind); }
  /* the count strip: items [[key, label, dotClass, count]]; the chosen key is shown pressed; click again for all */
  function summary(box, items, chosen, onPick) {
    box.replaceChildren();
    for (const [key, label, dot, n] of items) {
      const b = el("button", undefined, key === "all" ? "total" : ""); b.type = "button";
      b.setAttribute("aria-pressed", String(chosen === key)); if (chosen === key) b.classList.add("on");
      const num = el("span", String(n), "n"), lab = el("span", undefined, "l");
      if (dot) { lab.append(el("span", undefined, "dot " + dot)); num.style.color = `var(--${{ g: "ok", r: "crit", a: "warn", m: "muted" }[dot]})`; }
      lab.append(document.createTextNode(label)); b.append(num, lab);
      b.onclick = () => onPick(chosen === key ? "all" : key);
      box.append(b);
    }
  }
  function sorts(box, list, sortBy, desc, onPick) {
    box.replaceChildren();
    for (const [key, label, asc, dsc] of list) {
      const b = el("button", label); b.type = "button"; b.setAttribute("aria-pressed", String(sortBy === key));
      if (sortBy === key) { b.classList.add("on"); b.append(el("span", desc ? dsc : asc, "tag")); }
      b.onclick = () => onPick(key, sortBy === key ? !desc : false);
      box.append(b);
    }
  }
  /* "12.3MB" -> bytes, for sorting by size */
  function sizeOf(s) {
    const m = /^([\d.]+)\s*([kMGT]?)i?B$/i.exec((s || "").trim()); if (!m) return -1;
    return parseFloat(m[1]) * Math.pow(1000, Math.max(0, "_KMGT".indexOf((m[2] || "_").toUpperCase())));
  }
  async function api(path, opts) {
    const r = await fetch(path, opts);
    if (r.status === 401) { location.href = "/login.html"; throw new Error("not logged in"); }
    return r;
  }
  async function errText(r) {
    try { const j = await r.json(); if (typeof j.detail === "string") return j.detail; if (Array.isArray(j.detail) && j.detail[0] && j.detail[0].msg) return j.detail[0].msg; } catch (e) {}
    return "Request failed (" + r.status + ")";
  }
  return { el, icon, logoBox, ib, tile, tag, summary, sorts, sizeOf, api, errText };
})();
