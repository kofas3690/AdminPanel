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
