/* Help for new users (7.9.65): a short tour of a page the first time it is opened, the "Set up this server" checklist
   on the Overview, and their switches in the Session menu. Loaded by shell.js on every page; the tours themselves are
   in tours.js. What a panel user has seen, and whether they want this at all, is kept on the server for their account
   (/api/firstrun), so it follows them to any browser. */
(function () {
  "use strict";
  const $ = (s, r) => (r || document).querySelector(s);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const page = (location.pathname.replace(/^\/+/, "").replace(/\.html$/, "") || "index").replace(/[^a-z0-9_-]/gi, "").toLowerCase() || "index";
  let st = null;

  async function call(method, path, body) {
    try {
      const r = await fetch(path, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
      return r.ok ? await r.json() : null;
    } catch (e) { return null; }
  }

  /* The target of a step: the first of its selectors (separated by |) that is on the screen. */
  function target(sel) {
    if (!sel) return null;
    for (const s of sel.split("|")) {
      let e = null;
      try { e = document.querySelector(s.trim()); } catch (x) { e = null; }
      if (e) {
        const r = e.getBoundingClientRect();         // on the screen sideways too: a phone's menu waits off to the left
        if (r.width > 0 && r.height > 0 && r.right > 0 && r.left < window.innerWidth && getComputedStyle(e).visibility !== "hidden") return e;
      }
    }
    return null;
  }

  /* ---------- the tour ---------- */
  let run = null;
  function stop(done) {
    if (!run) return;
    const r = run; run = null;
    r.layer.remove();
    window.removeEventListener("resize", r.place); window.removeEventListener("scroll", r.place, true);
    document.removeEventListener("keydown", r.keys, true);
    if (r.back) try { r.back.focus(); } catch (e) {}
    if (done !== false) call("POST", "/api/firstrun/seen", { page: r.page });
  }

  function start(steps, pageName) {
    if (run) stop(false);
    steps = steps.filter((s) => !s.el || target(s.el));         // a step whose part is not on this page now is left out
    if (!steps.length) return;
    const layer = el("div", "tour"), hole = el("div", "tour-hole"), card = el("div", "tour-card");
    card.setAttribute("role", "dialog"); card.setAttribute("aria-modal", "true"); card.setAttribute("aria-labelledby", "tourtitle");
    layer.append(el("div", "tour-block"), hole, card);
    document.body.appendChild(layer);
    let i = 0;
    const r = run = { layer, page: pageName, back: document.activeElement };
    function place() {
      const s = steps[i], t = target(s.el);
      const narrow = window.innerWidth < 640;
      card.classList.toggle("sheet", narrow);
      if (!t) {                                               // no part to point at: a card in the middle
        hole.hidden = true;
        card.style.left = card.style.top = ""; card.classList.add("center");
        layer.classList.add("dim");
        return;
      }
      layer.classList.remove("dim"); card.classList.remove("center");
      const b = t.getBoundingClientRect(), pad = 6;
      hole.hidden = false;
      Object.assign(hole.style, { left: b.left - pad + "px", top: b.top - pad + "px", width: b.width + 2 * pad + "px", height: b.height + 2 * pad + "px" });
      if (narrow) { card.style.left = card.style.top = ""; return; }   // a sheet at the bottom on a phone
      const cw = card.offsetWidth, ch = card.offsetHeight, vw = window.innerWidth, vh = window.innerHeight;
      if (b.height > vh * 0.45) {                     // a tall part (a list, the menu): the card beside it, or in a corner
        const beside = b.right + 12 + cw <= vw - 8;
        card.style.left = (beside ? b.right + 12 : vw - cw - 16) + "px";
        card.style.top = Math.max(8, Math.min(vh - ch - 16, beside ? Math.max(b.top, 80) : vh - ch - 16)) + "px";
        return;
      }
      let top = b.bottom + 12;
      if (top + ch > vh - 8) top = b.top - ch - 12 >= 8 ? b.top - ch - 12 : Math.max(8, vh - ch - 8);
      const left = Math.min(Math.max(8, b.left), vw - cw - 8);
      card.style.left = left + "px"; card.style.top = top + "px";
    }
    function show() {
      const s = steps[i], t = target(s.el);
      card.textContent = "";
      const h = el("h3", "", s.title); h.id = "tourtitle";
      const p = el("p", "", "");
      p.innerHTML = s.text;                                     // tours.js is the panel's own text, with <b> and <code> only
      const foot = el("div", "tour-foot");
      const count = el("span", "muted", steps.length > 1 ? `${i + 1} of ${steps.length}` : "");
      const skip = el("button", "link", i === steps.length - 1 ? "" : "Skip");
      skip.hidden = i === steps.length - 1;
      const back = el("button", "", "Back"); back.hidden = i === 0;
      const next = el("button", "primary", i === steps.length - 1 ? "Done" : "Next");
      skip.onclick = () => stop(); back.onclick = () => { i--; show(); };
      next.onclick = () => { if (i === steps.length - 1) stop(); else { i++; show(); } };
      foot.append(count, el("span", "sp"), skip, back, next);
      const off = el("button", "link small", "Turn off tours");
      off.title = "No more tours or setup list. The Session menu turns them on again.";
      off.onclick = async () => { stop(); st = await call("PUT", "/api/firstrun", { enabled: false }) || st; removeSetup(); };
      card.append(h, p, foot, off);
      if (t) t.scrollIntoView({ block: t.getBoundingClientRect().height > window.innerHeight * 0.45 ? "start" : "center" });
      requestAnimationFrame(() => { place(); next.focus(); });
    }
    r.place = place;
    r.keys = (e) => {
      if (e.key === "Escape") { e.preventDefault(); stop(); }
      else if (e.key === "ArrowRight") { e.preventDefault(); if (i < steps.length - 1) { i++; show(); } }
      else if (e.key === "ArrowLeft") { e.preventDefault(); if (i > 0) { i--; show(); } }
    };
    window.addEventListener("resize", place); window.addEventListener("scroll", place, true);
    document.addEventListener("keydown", r.keys, true);
    show();
  }

  function tourOf(name) {
    const T = window.ADMIN_TOURS || {};
    const t = T[name];
    return Array.isArray(t) ? t : null;
  }

  /* The first time: ask once whether tours are wanted, on any page. */
  function ask(then) {
    start([{ title: "New: short tours of each page",
      text: "The first time you open a page, a few cards show what it is for and where things are. They take a few seconds, and you can skip any of them.<br><br>The <b>Session</b> menu, top right, turns them off or on, and shows a page's tour again." }], "_ask");
    const c = $(".tour-card");
    if (!c) return;
    const foot = $(".tour-foot", c);
    foot.textContent = "";
    const no = el("button", "", "No thanks"), yes = el("button", "primary", "Show tours");
    no.onclick = async () => { stop(false); st = await call("PUT", "/api/firstrun", { enabled: false }) || st; removeSetup(); };
    yes.onclick = async () => { stop(false); st = await call("POST", "/api/firstrun/asked") || st; then(); };
    foot.append(el("span", "sp"), no, yes);
    const off = $(".link.small", c); if (off) off.remove();
    yes.focus();
  }

  /* ---------- the Overview's checklist ---------- */
  function removeSetup() { const c = $("#setupcard"); if (c) c.remove(); }
  async function setupCard() {
    if (page !== "index" || !st.enabled || st.setup_hidden) return;
    const d = await call("GET", "/api/setup");
    if (!d || !Array.isArray(d.items)) return;
    removeSetup();
    const card = el("section", "setupcard"); card.id = "setupcard";
    const head = el("div", "sh");
    const all = d.done >= d.total;
    head.append(el("b", "", all ? "This server is set up" : "Set up this server"), el("span", "muted", ` ${d.done} of ${d.total} done`));
    const hide = el("button", "link", "Hide this list");
    hide.onclick = async () => { st = await call("PUT", "/api/firstrun/setup", { hidden: true }) || st; removeSetup(); };
    head.appendChild(hide);
    const bar = el("div", "sbar"); const fill = el("i"); fill.style.width = Math.round(100 * d.done / Math.max(1, d.total)) + "%"; bar.appendChild(fill);
    card.append(head, bar);
    const list = el("ul", "slist");
    const row = (it) => {
      const li = el("li", it.done ? "ok" : it.done === null ? "unk" : "");
      li.appendChild(el("span", "mark", it.done ? "\u2713" : it.done === null ? "?" : "\u25cb"));
      const txt = el("div", "st");
      txt.append(el("b", "", it.title), el("div", "muted", it.detail));
      li.appendChild(txt);
      if (!it.done) { const a = el("a", "btn", it.done === null ? "Open" : "Set up"); a.href = it.link; li.appendChild(a); }
      return li;
    };
    for (const it of d.items.filter((x) => !x.optional)) list.appendChild(row(it));
    const opt = d.items.filter((x) => x.optional);
    if (opt.length) {
      const h = el("li", "sub muted", "Also useful"); list.appendChild(h);
      for (const it of opt) list.appendChild(row(it));
    }
    card.appendChild(list);
    if (all) { list.hidden = true; const more = el("button", "link", "Show the list"); more.onclick = () => { list.hidden = !list.hidden; more.textContent = list.hidden ? "Show the list" : "Hide the list"; }; head.insertBefore(more, hide); }
    const anchor = $("#subtitle") || $(".content h1");
    if (anchor) anchor.after(card); else ($(".content") || document.body).prepend(card);
  }

  /* ---------- the Session menu ---------- */
  function menu() {
    const pop = $(".menu-pop");
    if (!pop || $("#tourmenu", pop)) return;
    const box = el("div", "tourmenu"); box.id = "tourmenu";
    const tour = el("button", "", "Tour of this page");
    tour.onclick = () => { pop.hidden = true; const t = tourOf(page); if (t) start(t, page); };
    tour.hidden = !tourOf(page);
    const tog = el("button", "", "");
    const again = el("button", "", "Show all tours again");
    const paint = () => { tog.textContent = st && st.enabled ? "Turn off tours and setup list" : "Turn on tours and setup list"; again.hidden = !(st && st.enabled); };
    tog.onclick = async () => {
      pop.hidden = true;
      st = await call("PUT", "/api/firstrun", { enabled: !(st && st.enabled) }) || st;
      paint();
      if (st.enabled) setupCard(); else removeSetup();
    };
    again.onclick = async () => { pop.hidden = true; st = await call("POST", "/api/firstrun/reset") || st; paint(); setupCard(); const t = tourOf(page); if (t) start(t, page); };
    paint();
    box.append(tour, tog, again);
    const out = Array.from(pop.querySelectorAll("button")).find((b) => b.textContent === "Log out");
    pop.insertBefore(box, out || null);
  }

  async function init() {
    st = await call("GET", "/api/firstrun");
    if (!st) return;                                            // not signed in, or an older panel
    menu();
    setupCard();
    if (!st.enabled || !tourOf(page) || st.seen.includes(page)) return;
    // let the page draw what it loads, then start
    setTimeout(() => {
      if (document.querySelector(".tour") || document.hidden) return;
      const t = tourOf(page);
      if (!st.asked) ask(() => start(t, page)); else start(t, page);
    }, 1200);
  }

  window.AdminTour = { start: (name) => { const t = tourOf(name || page); if (t) start(t, name || page); }, stop };
  const s = document.createElement("script");
  s.src = "/tours.js";
  s.onload = init;
  s.onerror = init;
  document.head.appendChild(s);
})();
