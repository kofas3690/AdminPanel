(function () {
  "use strict";
  const NAV = [
    ["System", [["Overview", "/"], ["Dashboard", "/dashboard.html", "grafana graphs charts metrics monitoring history cpu memory disk network load temperature response time zoom 30 days"], ["Servers", "/fleet.html", "remote services ssh bridge reboot shut down panels"], ["Services", "/units.html", "systemd units cron crontab scheduled jobs anacron docker containers startup boot time slow failed services systemd-analyze blame websites nginx sites web server virtual host reload network tools ping dns lookup dig traceroute tracepath port check connectivity password aging expiry chage expire password change days warn docker volumes volume data remove docker images prune docker networks network subnet bridge dangling disk space databases database mysql mariadb postgres postgresql db size compose docker-compose yml stack pull images up web logs access log error log visitors 404 500 requests"], ["Processes", "/processes.html", "top task manager cpu memory kill end process htop"], ["Storage", "/storage.html", "disk space usage du large files what is using space network share smb cifs nas windows mount swap swapfile memory out of memory oom swappiness"], ["Backups", "/backups.html", "backup restore copy archive tar schedule nas smb network share"],
                ["Hang guard", "/hangguard.html", "hang freeze frozen crash crashed unresponsive stuck out of memory oom earlyoom killed panic lockup watchdog instance status check failed persistent journal logs lost reboot restart by itself"],
                ["Hardware", "/hardware.html", "cpu processor memory ram dimm disks pci usb temperature sensors gpu model kernel modules lsmod sysctl taint kernel settings sysctl tuning hardening ip forwarding syn cookies aslr swappiness"],
                ["Date & time", "/clock.html", "clock timezone time zone ntp hostname name date chrony"], ["Networking", "/network.html", "vpn proxy wireguard interfaces dns hosts file etc hosts name resolution block website point domain to ip"], ["Firewall", "/firewall.html", "ufw fail2ban banned blocked ip addresses unban brute force jail listening open ports netstat ss exposed"], ["Certificates", "/certs.html", "tls ssl https expiry expire lets encrypt letsencrypt nginx renew certbot renewal dry run"], ["Accounts", "/users.html", "sudo sudoers privilege login history sign-in failed attempts ssh brute force users groups members security check audit hardening root login password ssh keys authorized_keys public key passwordless login panel access audit log who did what history of changes panel administrators change my password two-step 2fa authenticator recovery codes sessions sign out everywhere ssh server sshd config permitrootlogin passwordauthentication"],
                ["Uptime", "/uptime.html", "uptime kuma monitors monitoring status page website down outage http https ping tcp port response time heartbeat certificate expiry reachable"],
                ["Logs", "/logs.html", "journal journalctl errors messages syslog log cleanup vacuum disk full big logs rotate trim explore loki grafana chart volume histogram"],
                ["Alerts", "/alerts.html", "warnings disk full memory failed services problems notifications email telegram whatsapp"]]],
    ["Tools", [["Software updates", "/updates.html", "apt upgrade packages automatic updates unattended upgrades security patches schedule reboot restart"], ["File manager", "/files.html"], ["Deploys", "/deploys.html", "deploy on push git repository pull branch commit go back undo release run command ci cd"],
               ["Command presets", "/presets.html", "phone app commands quick actions saved commands run from the phone"],
               ["Terminal", "/terminal.html"]]],
  ];

  // Reboot or shut down this machine, after the person types its name. Used by the Overview page and
  // by the "Reboot required" chip. Returns the answer text, or null if they cancelled.
  window.AdminPower = {
    async run(action) {
      const label = action === "reboot" ? "Reboot" : "Shut down";
      const host = (await (await fetch("/api/system")).json()).hostname;
      const typed = prompt(label + " this machine now?\nType its name (" + host + ") to confirm.");
      if (typed === null) return null;
      const r = await fetch("/api/power/" + action, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ confirm: typed }) });
      if (r.status === 401) { location.href = "/login.html"; return null; }
      try { const j = await r.json(); return j.message || j.detail || "Request failed"; } catch (e) { return "Request failed"; }
    },
  };

  const el = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  };
  // VPN and Proxy are tabs under Networking, so that sidebar entry stays highlighted on their pages.
  const SUBPAGES = { "/vpn.html": "/network.html", "/proxy.html": "/network.html", "/hosts.html": "/network.html", "/nettools.html": "/network.html", "/remote.html": "/fleet.html", "/logins.html": "/users.html", "/panel.html": "/users.html", "/audit.html": "/users.html", "/groups.html": "/users.html", "/cron.html": "/units.html", "/kernel.html": "/hardware.html", "/sysctl.html": "/hardware.html", "/sudo.html": "/users.html", "/seccheck.html": "/users.html", "/aging.html": "/users.html", "/logclean.html": "/logs.html", "/sshkeys.html": "/users.html", "/sshd.html": "/users.html", "/packages.html": "/updates.html", "/autoupdates.html": "/updates.html", "/schedule.html": "/updates.html", "/usage.html": "/storage.html", "/freespace.html": "/storage.html", "/shares.html": "/storage.html", "/swap.html": "/storage.html", "/containers.html": "/units.html", "/compose.html": "/units.html", "/databases.html": "/units.html", "/images.html": "/units.html", "/volumes.html": "/units.html", "/dnetworks.html": "/units.html", "/dockerclean.html": "/units.html", "/startup.html": "/units.html", "/websites.html": "/units.html", "/renewal.html": "/certs.html", "/weblogs.html": "/units.html", "/blocked.html": "/firewall.html", "/listening.html": "/firewall.html", "/selinux.html": "/firewall.html", "/approvals.html": "/users.html" };
  const isHere = (href) =>
    location.pathname === href || SUBPAGES[location.pathname] === href || (href === "/" && location.pathname === "/index.html");

  /* 7.9.62: on a phone a wide table made the whole page scroll sideways. Each table now sits in a box of its own that
     scrolls sideways (.tscroll), unless something around it already scrolls; tables a page draws later are wrapped as
     they appear. */
  function fitTables(root) {
    const wrap = (t) => {
      if (t.closest(".tscroll, .noscrollwrap")) return;
      for (let p = t.parentElement; p && p !== root; p = p.parentElement) {
        if (/(auto|scroll)/.test(getComputedStyle(p).overflowX)) return;
      }
      const w = document.createElement("div");
      w.className = "tscroll";
      t.parentNode.insertBefore(w, t);
      w.appendChild(t);
    };
    const all = () => root.querySelectorAll("table").forEach(wrap);
    all();
    let queued = false;
    new MutationObserver(() => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => { queued = false; all(); });
    }).observe(root, { childList: true, subtree: true });
  }

  function build() {
    // The old "Back" links are replaced by the sidebar.
    for (const p of Array.from(document.body.children)) {
      const a = p.tagName === "P" ? p.firstElementChild : null;
      if (a && a.tagName === "A" && a.getAttribute("href") === "/" &&
          p.textContent.trim().startsWith("\u2190")) p.remove();
    }

    /* top bar */
    const top = el("header", "topbar");
    const burger = el("button", "burger", "\u2630");
    burger.setAttribute("aria-label", "Menu");
    const brand = el("div", "brand");
    const bu = el("span", "u", ""), bh = el("strong", "h", "\u2026");
    const bt = el("div", "bt");
    bt.append(bu, bh);
    /* the logo of this server's Linux distribution, when the system has one (hidden on any error) */
    const logo = el("img", "distro");
    logo.alt = ""; logo.hidden = true;
    // 7.9.104: with no logo on this system, the panel's own mark instead of an empty space (an administrator can install
    // the logo from the Date & time page, where the mark leads)
    const mark = el("a", "distro mark");
    mark.hidden = true; mark.href = "/clock.html#hostcard"; mark.title = "No logo was found for this system";
    mark.setAttribute("aria-label", "This server");
    mark.innerHTML = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5h.01M7 16.5h.01M11 7.5h6M11 16.5h6"/></svg>';
    logo.onload = () => { logo.hidden = false; mark.hidden = true; };
    logo.onerror = () => { logo.hidden = true; mark.hidden = false; };
    logo.src = "/api/distro-logo";
    brand.append(logo, mark, bt);
    const chip = el("a", "chip warn", "Reboot required");
    chip.href = "/updates.html";
    chip.title = "Click to reboot this machine now";
    chip.onclick = async (e) => {
      e.preventDefault();
      const msg = await window.AdminPower.run("reboot");
      if (msg) alert(msg);
    };
    chip.hidden = true;
    const nameChip = el("a", "chip", "Name this server");
    nameChip.href = "/clock.html#hostcard";
    nameChip.title = "This server is still called localhost. Give it a name on the Date & time page.";
    nameChip.hidden = true;
    // Problems found on this machine (disk, memory, failed services); hidden when there are none.
    const alertChip = el("a", "chip warn", "");
    alertChip.href = "/alerts.html";
    alertChip.hidden = true;
    // 7.9.52: a whole-server maintenance window is on (alerts held)
    const maintChip = el("a", "chip", "");
    maintChip.href = "/alerts.html#maintenance";
    maintChip.style.color = maintChip.style.borderColor = "#3b82f6";
    maintChip.hidden = true;
    const menu = el("div", "menu");
    const sess = el("button", "", "Session \u25be");
    const pop = el("div", "menu-pop");
    pop.hidden = true;
    const who = el("div", "muted", "");
    const out = el("button", "", "Log out");
    pop.append(who, out);
    menu.append(sess, pop);
    const themeBtn = window.AdminTheme ? window.AdminTheme.button() : null;
    top.append(burger, brand, el("div", "spacer"), nameChip, maintChip, alertChip, chip);
    if (themeBtn) top.append(themeBtn);
    top.append(menu);

    /* sidebar */
    const side = el("aside", "side");
    const search = el("input", "navsearch");
    search.type = "search";
    search.placeholder = "Search";
    search.setAttribute("aria-label", "Search pages");
    const nav = el("nav", "nav");
    const groups = [];
    for (const [name, items] of NAV) {
      const g = { h: el("h4", "", name), links: [] };
      nav.appendChild(g.h);
      for (const [label, href, words] of items) {
        const a = el("a", isHere(href) ? "on" : "", label);
        a.href = href;
        nav.appendChild(a);
        a.dataset.words = words || "";
        g.links.push(a);
      }
      groups.push(g);
    }
    side.append(search, nav);
    search.addEventListener("input", () => {
      const q = search.value.trim().toLowerCase();
      for (const g of groups) {
        let shown = 0;
        for (const a of g.links) {
          a.hidden = a.dataset.denied === "1" || q !== "" && !(a.textContent + " " + a.dataset.words).toLowerCase().includes(q);
          if (!a.hidden) shown++;
        }
        g.h.hidden = shown === 0;
      }
    });

    /* page content */
    const content = el("main", "content");
    for (const n of Array.from(document.body.childNodes)) {
      if (n.nodeType === 1 && ["SCRIPT", "STYLE", "LINK"].includes(n.tagName)) continue;
      content.appendChild(n);
    }
    const app = el("div", "app");
    app.append(top, side, content);
    document.body.insertBefore(app, document.body.firstChild);

    /* behaviour */
    sess.onclick = (e) => { e.stopPropagation(); pop.hidden = !pop.hidden; };
    burger.onclick = (e) => { e.stopPropagation(); document.body.classList.toggle("nav-open"); };
    document.addEventListener("click", () => { pop.hidden = true; });
    content.addEventListener("click", () => document.body.classList.remove("nav-open"));
    document.addEventListener("click", (e) => {        // 7.9.62: a tap on the dimmed page beside the open menu closes it
      if (document.body.classList.contains("nav-open") && !side.contains(e.target)) document.body.classList.remove("nav-open");
    });
    fitTables(content);
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") { pop.hidden = true; document.body.classList.remove("nav-open"); }
    });
    out.onclick = async () => {
      try { await fetch("/api/logout", { method: "POST" }); } catch (e) {}
      location.href = "/login.html";
    };

    document.body.classList.add("ready");
    { const t = document.createElement("script"); t.src = "/tour.js"; t.defer = true; document.head.appendChild(t); }   // 7.9.65: tours
    window.dispatchEvent(new Event("resize"));   // lets the terminal re-measure its new width

    const sent = Date.now();
    fetch("/api/system").then(async (r) => {
      if (r.status === 401) { location.href = "/login.html"; return; }
      if (!r.ok) return;
      const got = Date.now();
      const d = await r.json();
      // 7.9.70: this computer's clock against the server's (the middle of the request, so the trip does not count).
      // Past 2 minutes, /clockfix.js says so on every page and offers to fix it; it is loaded only then.
      const skew = (sent + got) / 2000 - d.time;
      if (typeof d.time === "number" && Math.abs(skew) > 120 && got - sent < 10000) {
        window.AP_CLOCK = { skew: skew, admin: !d.panel_role || d.panel_role === "admin", family: d.os_family || "" };
        const t = document.createElement("script"); t.src = "/clockfix.js"; t.defer = true; document.head.appendChild(t);
      }
      // 7.9.76: this page was opened on the panel's old port after a move: say where it is now
      fetch("/api/panelport").then((pr) => pr.ok ? pr.json() : null).then((pp) => {
        const content = document.querySelector("main.content");
        if (!pp || !pp.moved || !content || document.getElementById("portmoved")) return;
        const url = location.protocol + "//" + location.hostname.replace(/^([0-9a-f:]*:[0-9a-f:]*)$/i, "[$1]") +
          (pp.moved.port === 443 ? "" : ":" + pp.moved.port) + location.pathname + location.search;
        const box = document.createElement("div");
        box.id = "portmoved"; box.className = "clockfix portmoved"; box.setAttribute("role", "status");
        const b = document.createElement("b"); b.textContent = "This panel moved to port " + pp.moved.port;
        const p = document.createElement("p");
        p.textContent = "This old address keeps working until " + new Date(pp.moved.until * 1000).toLocaleDateString() + ". Update your bookmark.";
        const a = document.createElement("a"); a.href = url; a.className = "btn primary"; a.textContent = "Open the new address";
        box.append(b, p, a);
        content.prepend(box);
      }).catch(() => {});
      bu.textContent = d.panel_user + "@";
      bh.textContent = d.hostname;
      // 7.9.104: a server still called localhost (a fresh Fedora or RHEL install) is hard to tell apart in emails, alerts
      // and the Servers page: an administrator is reminded to name it, on the Date & time page
      if (/^localhost(\.localdomain)?$/i.test(d.hostname || "") && (!d.panel_role || d.panel_role === "admin")) {
        nameChip.hidden = false;
      }
      who.textContent = "Signed in as " + d.panel_user + (d.panel_role && d.panel_role !== "admin" ? " (" + d.panel_role + ")" : "");
      if (d.panel_role && d.panel_role !== "admin") {
        bu.textContent = d.panel_user + " (" + d.panel_role + ")@";
        for (const g of groups) for (const a of g.links) if (["/terminal.html", "/files.html", "/deploys.html"].includes(a.getAttribute("href"))) { a.hidden = true; a.dataset.denied = "1"; }
        document.body.dataset.role = d.panel_role;
      }
      chip.hidden = !d.reboot_required;
      // 7.2.0: on Fedora and the RHEL family, pages that do not work there yet are hidden, and opening one says when it comes
      const later = d.not_here || {};
      if (Object.keys(later).length) {
        for (const g of groups) {
          for (const a of g.links) if (later[a.getAttribute("href")]) { a.hidden = true; a.dataset.denied = "1"; }
          g.h.hidden = g.links.every((a) => a.hidden);
        }
        for (const a of content.querySelectorAll(".subtabs a")) if (later[a.getAttribute("href")]) a.hidden = true;
        const v = later[location.pathname];
        if (v) {
          for (const n of Array.from(content.children)) n.hidden = true;
          const box = el("section", "notice");
          box.append(el("h1", "", document.title.replace(/ [-\u2013\u2014|] .*$/, "") || "Not here yet"),
                     el("p", "", "This page does not work on " + (d.os || "this system") + " yet. It comes to Fedora and the RHEL family in AdminPanel " + v + "."),
                     el("p", "", "The rest of the panel works here. Software updates, the firewall and network changes come one at a time."));
          content.prepend(box);
        }
      }
    }).catch(() => {});

    const checkAlerts = () => {
      if (document.hidden) return;
      fetch("/api/alerts").then(async (r) => {
        if (!r.ok) return;
        const a = await r.json(), total = a.critical + a.warning;
        const mw = a.maintenance;
        maintChip.hidden = !mw;
        if (mw) {
          const t = new Date(mw.end * 1000);
          maintChip.textContent = "Maintenance until " + t.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
          maintChip.title = (mw.reason || "Maintenance") + (mw.mute ? ": alerts are held" : "");
        }
        alertChip.hidden = total === 0;
        if (total) {
          alertChip.textContent = total + (total === 1 ? " alert" : " alerts");
          alertChip.style.color = a.critical ? "var(--crit)" : "";
          alertChip.style.borderColor = a.critical ? "var(--crit)" : "";
          alertChip.title = a.critical + " critical, " + a.warning + " warning";
        }
      }).catch(() => {});
    };
    checkAlerts();
    setInterval(checkAlerts, 60000);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", build);
  else build();
})();
