/* 7.9.1: AP_PKG.family and the helpers apPkg(name) / apInstall(name...) give each page this machine's package names
   and install command (dnf on Fedora and the RHEL family). The server adds window.AP_PKG at the end of this file for a
   signed-in browser; without it, Debian's names are used, as before. */
window.apPkg = function (name) {
  var p = window.AP_PKG || {};
  return (p.names && p.names[name]) || name;
};
window.apInstall = function () {
  var p = window.AP_PKG || {};
  var names = Array.prototype.slice.call(arguments).map(window.apPkg);
  return (p.family === "fedora" ? "sudo dnf install -y " : "sudo apt install -y ") + names.join(" ");
};

/* 7.9.8: apInstallBtn(name, opts) is an "Install" button for an optional program a page needs. It shows what will be
   installed (the Packages page's plan), installs it as a package job (the same job as Packages and Software updates),
   then, with opts.start, enables and starts that service, and reloads the page (or calls opts.done). Beside it, the
   command, for those who prefer the terminal. apStartBtn(unit) only enables and starts an installed service.
   Only names; everything else happens on the server, which checks the account's role. */
(function () {
  "use strict";
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  async function call(path, body) {
    var r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (r.status === 401) { location.href = "/login.html"; throw new Error("not signed in"); }
    var j = null; try { j = await r.json(); } catch (e) {}
    if (!r.ok) {
      var m = j && typeof j.detail === "string" ? j.detail : "Request failed (" + r.status + ")";
      if (r.status === 403) m = "Your account may not install software: " + m;
      if (r.status === 409) m = "Another install or update is running. Wait for it (Software updates shows it), then try again.";
      throw new Error(m);
    }
    return j;
  }
  function sleep(ms) { return new Promise(function (ok) { setTimeout(ok, ms); }); }
  async function startUnit(unit, say) {
    say("Starting " + unit + "…");
    await call("/api/units/action", { name: unit, action: "enable" });
    await call("/api/units/action", { name: unit, action: "start" });
  }
  function finish(opts, say) {
    say("Done.");
    if (opts.done) opts.done(); else setTimeout(function () { location.reload(); }, 800);
  }
  async function install(name, opts, wrap, say) {
    var pkg = window.apPkg(name);
    say("Checking what will be installed…");
    var plan;
    try { plan = await call("/api/packages/plan?action=install&name=" + encodeURIComponent(pkg)); }
    catch (e) {
      say(e.message);
      // AlmaLinux and Rocky Linux keep some programs (systemd-networkd, fail2ban...) in EPEL
      if ((window.AP_PKG || {}).family === "fedora" && pkg !== "epel-release" && /no match|unable to find|not find|no package/i.test(e.message)) {
        var eb = el("button", null, "Add EPEL first");
        eb.type = "button"; eb.title = "Extra Packages for Enterprise Linux: AlmaLinux and Rocky Linux keep " + pkg + " there";
        eb.onclick = function () { eb.remove(); install("epel-release", { done: function () { install(name, opts, wrap, say); } }, wrap, say); };
        wrap.append(" ", eb);
      }
      return;
    }
    var n = (plan.add || []).length;
    if (!n && !(plan.remove || []).length) {         // already installed: only the service is left
      try { if (opts.start) await startUnit(opts.start, say); finish(opts, say); } catch (e) { say(e.message); }
      return;
    }
    say("");
    var q = el("span", "apinst-plan",
      "Installs " + n + " package" + (n === 1 ? "" : "s") + ((plan.remove || []).length ? " and removes " + plan.remove.length : "") +
      (plan.size ? " (" + plan.size.replace(/^After this operation,\s*/, "") + ")" : "") + ". ");
    q.title = (plan.add || []).join("\n");
    var go = el("button", null, "Install"), no = el("button", null, "Cancel");
    go.type = no.type = "button";
    q.append(go, " ", no);
    wrap.append(q);
    no.onclick = function () { q.remove(); wrap.btn.disabled = false; };
    go.onclick = async function () {
      q.remove();
      try {
        var r = await call("/api/packages/run", { action: "install", name: pkg });
        var since = 0, last = "";
        for (;;) {
          await sleep(1500);
          var d = await call("/api/updates/job?since=" + since + "&id=" + encodeURIComponent(r.id || ""));
          if (d.status === "none") continue;
          since = d.next || since;
          if (d.lines && d.lines.length) last = d.lines[d.lines.length - 1];
          if (d.status === "running") { say("Installing " + pkg + "… " + (last || "").slice(0, 90)); continue; }
          if (d.status !== "done") { say("The install failed (exit code " + d.returncode + "): " + (last || "") + " The whole output is on the Software updates page."); wrap.btn.disabled = false; return; }
          break;
        }
        if (opts.start) await startUnit(opts.start, say);
        finish(opts, say);
      } catch (e) { say(e.message); wrap.btn.disabled = false; }
    };
  }
  function box(label, cmd, run) {
    var wrap = el("span", "apinst"), b = el("button", null, label), msg = el("span", "small apinst-msg");
    b.type = "button"; wrap.btn = b;
    var say = function (t) { msg.textContent = t ? " " + t : ""; };
    b.onclick = function () { b.disabled = true; say(""); run(wrap, say); };
    wrap.append(b);
    if (cmd) { var c = el("code", null, cmd); wrap.append(" or run ", c); }
    wrap.append(msg);
    return wrap;
  }
  // 7.9.10: RHEL, AlmaLinux, Rocky Linux and CentOS Stream have no Docker in their own repositories (Red Hat ships
  // Podman). Docker's repository is added by hand, once; the panel never adds a third-party repository by itself.
  var DOCKER = { "docker.io": 1, "docker-compose-v2": 1, "docker-compose-plugin": 1 };
  function dockerFromDocker(name) {
    var p = window.AP_PKG || {};
    if (!DOCKER[name]) return null;
    // 7.9.11 to 7.9.14: with Podman installed, every container page but Docker cleanup works with it
    if (p.podman) {
      var pw = el("span", "apinst");
      if (name === "docker.io") {
        pw.append("This server has Podman, which the Containers, Images, Volumes, Networks and Stacks pages use. This page still needs Docker and will work with Podman in a later version.");
        return pw;
      }
      if (p.id === "fedora") return null;            // Fedora packages Docker Compose as docker-compose: the button
      // RHEL, AlmaLinux, Rocky Linux: Docker Compose's own program, from Docker's repository (not Docker itself)
      pw.append("With Podman, Stacks use Docker Compose's own program. On this system it comes from Docker's repository: only this one package, not Docker itself:");
      pw.append(el("pre", "apinst-cmd",
        "sudo curl -fsSLo /etc/yum.repos.d/docker-ce.repo https://download.docker.com/linux/" + (p.id === "rhel" ? "rhel" : "centos") + "/docker-ce.repo\n" +
        "sudo dnf install -y docker-compose-plugin"), "Then reload this page.");
      return pw;
    }
    if (p.family !== "fedora" || !p.id || p.id === "fedora") return null;
    var repo = p.id === "rhel" ? "rhel" : "centos";
    var wrap = el("span", "apinst");
    if (name === "docker.io") {     // Podman comes from the system's own repositories, so it gets a button
      wrap.append("Install Podman, from this system's own repositories (the Containers page works with it): ",
        window.apInstallBtn("podman"), el("br"), "Or Docker instead: ");
    }
    wrap.append((name === "docker.io" ? "Docker" : "The Compose plugin") + " is not in this system's own repositories. Add Docker's repository once, then install it (if dnf reports a conflict with podman or runc, remove those first: ",
      el("code", null, "sudo dnf remove podman runc"), "):");
    var pre = el("pre", "apinst-cmd",
      "sudo curl -fsSLo /etc/yum.repos.d/docker-ce.repo https://download.docker.com/linux/" + repo + "/docker-ce.repo\n" +
      "sudo dnf install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin\n" +
      "sudo systemctl enable --now docker");
    wrap.append(pre, "Then reload this page.");
    return wrap;
  }
  window.apInstallBtn = function (name, opts) {
    opts = opts || {};
    var dd = dockerFromDocker(name); if (dd) return dd;
    var cmd = window.apInstall(name) + (opts.start ? " && sudo systemctl enable --now " + opts.start.replace(/\.service$/, "") : "");
    return box(opts.label || "Install " + window.apPkg(name), cmd, function (wrap, say) { install(name, opts, wrap, say); });
  };
  // the page's #banner: the text and a button; left as it is when a page redraws with the same message, so an install
  // that is running keeps its progress
  window.apBanner = function (text, node) {
    var b = document.getElementById("banner");
    if (!b || (b.dataset.ap === text && b.querySelector(".apinst"))) return;
    b.dataset.ap = text; b.replaceChildren(text, node);
  };
  window.apStartBtn = function (unit, opts) {
    opts = opts || {};
    var short = unit.replace(/\.service$/, "");
    return box(opts.label || "Start " + short, "sudo systemctl enable --now " + short, async function (wrap, say) {
      try { await startUnit(unit, say); finish(opts, say); } catch (e) { say(e.message); wrap.btn.disabled = false; }
    });
  };
})();

/* 7.9.15: apOpenLinks(ports) turns a container's published ports ("0.0.0.0:8088->80/tcp, [::]:8088->80/tcp") into
   links to open them, so nobody types the server's address and port. A port on every address opens at the address this
   page came from; one on a single address (the Quick VPN's) opens there; one on 127.0.0.1 only is skipped, because the
   browser cannot reach it. https for container ports 443, 8443 and 9443, else http.
   7.9.22: opt.vpn = {address, ports: [n...]}: a port on 127.0.0.1 that the Quick VPN passes on (a container's port on the
   VPN only) opens at the VPN address; opt.image: 8443 of code-server (LinuxServer.io) is plain http. */
window.apOpenLinks = function (ports, opt) {
  opt = opt || {};
  var vpn = opt.vpn && opt.vpn.address ? opt.vpn : null;
  var plain8443 = /code-server|openvscode/i.test(opt.image || "");
  var seen = {}, out = [];
  String(ports || "").split(/,\s*/).forEach(function (p) {
    var m = /^(?:\[?([0-9a-fA-F:.]*)\]?:)?(\d+)(?:-\d+)?->(\d+)(?:-\d+)?\/tcp$/.exec(p.trim());
    if (!m) return;
    var ip = m[1] || "", host = m[2], inner = +m[3];
    if (/^127\.|^::1$/.test(ip)) {
      if (!vpn || (vpn.ports || []).indexOf(+host) < 0) return;
      ip = vpn.address;                                 // passed on by the Quick VPN: open it there
    }
    var any = !ip || ip === "0.0.0.0" || ip === "::";
    var addr = any ? location.hostname : (ip.indexOf(":") >= 0 ? "[" + ip + "]" : ip);
    if (!any && !/^[0-9a-fA-F:.\[\]]+$/.test(addr)) return;
    var key = addr + ":" + host;
    if (seen[key]) return;
    seen[key] = 1;
    var scheme = [443, 8443, 9443].indexOf(inner) >= 0 && !(inner === 8443 && plain8443) ? "https" : "http";
    var a = document.createElement("a");
    a.className = "openport"; a.target = "_blank"; a.rel = "noopener noreferrer";
    a.href = scheme + "://" + (any && location.hostname.indexOf(":") >= 0 ? "[" + location.hostname + "]" : addr) + ":" + host + "/";
    a.textContent = "Open " + host + (any ? "" : " (" + (ip.indexOf("10.") === 0 || ip.indexOf("100.") === 0 ? "VPN" : ip) + ")");
    a.title = "Open " + a.href + " in a new tab (port " + host + " here goes to " + inner + " in the container)";
    out.push(a);
  });
  return out;
};

/* Dark / Light theme.
   Loaded first on every page (no "defer"), so the theme is set before anything is drawn.
   The choice is kept in this browser only (localStorage). Dark is the default. */
(function () {
  "use strict";
  const KEY = "adminpanel-theme";
  const root = document.documentElement;

  function stored() {
    try {
      const v = localStorage.getItem(KEY);
      return v === "light" || v === "dark" ? v : null;
    } catch (e) { return null; }          // storage blocked or private window
  }
  function get() { return root.getAttribute("data-theme") === "light" ? "light" : "dark"; }
  function apply(t) { root.setAttribute("data-theme", t); }
  function announce() { window.dispatchEvent(new CustomEvent("themechange", { detail: get() })); }
  function set(t) {
    t = t === "light" ? "light" : "dark";
    try { localStorage.setItem(KEY, t); } catch (e) {}
    apply(t);
    announce();
  }
  function toggle() { set(get() === "light" ? "dark" : "light"); }
  /* Current value of a CSS variable, for things drawn in JavaScript (charts, terminal). */
  function css(name) { return getComputedStyle(root).getPropertyValue(name).trim(); }

  /* A button that shows the theme you would switch to. */
  function button(extraClass) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "themebtn" + (extraClass ? " " + extraClass : "");
    const paint = () => {
      const light = get() === "light";
      b.textContent = light ? "☾ Dark" : "☀ Light";
      b.title = light ? "Switch to the dark theme" : "Switch to the light theme";
      b.setAttribute("aria-label", b.title);
    };
    b.addEventListener("click", toggle);
    window.addEventListener("themechange", paint);
    paint();
    return b;
  }

  apply(stored() || "dark");

  /* Another tab changed the theme: follow it. */
  window.addEventListener("storage", (e) => {
    if (e.key === KEY) { apply(stored() || "dark"); announce(); }
  });

  window.AdminTheme = { get, set, toggle, css, button };

  /* Browser-tab icon: the logo of this server's Linux distribution, when the system has one (the same file the sign-in page
     shows). It is tried first with a hidden image, so a server without a logo keeps the browser's default icon. */
  (function tabIcon() {
    try {
      const probe = new Image();
      probe.onload = () => {
        const head = document.head || document.getElementsByTagName("head")[0];
        if (!head) return;
        let link = head.querySelector('link[rel="icon"]');
        if (!link) { link = document.createElement("link"); link.rel = "icon"; head.appendChild(link); }
        link.removeAttribute("type");
        link.href = "/api/distro-logo";
      };
      probe.src = "/api/distro-logo";
    } catch (e) { /* the icon is decoration only */ }
  })();

  /* The sign-in page has no top bar, so it gets a small floating button. */
  document.addEventListener("DOMContentLoaded", () => {
    if (document.body && document.body.classList.contains("login"))
      document.body.appendChild(button("float"));
  });
})();

/* 7.9.20: the SELinux page belongs to Fedora and the RHEL family; elsewhere its tab is hidden */
document.addEventListener("DOMContentLoaded", () => {
  if (window.AP_PKG && AP_PKG.family === "fedora") return;
  for (const a of document.querySelectorAll("a[data-selinux]")) a.hidden = true;
});
