/* 7.9.70: this server's clock is more than 2 minutes from this computer's (shell.js measured it and loaded this file).
   A clock that far off breaks package updates ("Release file is not valid yet"), sign-in codes and certificates, so
   every page says so at the top, by how much, and offers to fix it: POST /api/clock/fix with this computer's time sets
   the server's clock, turns network time on and saves the time to the hardware clock. Administrators only; others are
   told who can. "Not now" hides it until this browser tab is closed. Text only, no HTML. */
(function () {
  "use strict";
  const c = window.AP_CLOCK;
  const content = document.querySelector("main.content");
  if (!c || !content || document.getElementById("clockfix")) return;
  try { if (sessionStorage.getItem("adminpanel.clockfix.later") === "1") return; } catch (e) {}
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const span = (s) => {
    s = Math.abs(Math.round(s));
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
    if (s >= 86400) return Math.round(s / 86400) + (Math.round(s / 86400) === 1 ? " day" : " days");
    if (h) return h + " h" + (m ? " " + m + " min" : "");
    return m + " min";
  };
  const hm = (ms) => new Date(ms).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const box = el("div", "clockfix");
  box.id = "clockfix";
  box.setAttribute("role", "alert");
  const title = el("b", null, "This server's clock is " + span(c.skew) + (c.skew > 0 ? " slow" : " fast"));
  const serverNow = Date.now() - c.skew * 1000;
  const p = el("p", null, "Your computer says " + hm(Date.now()) + ", the server says " + hm(serverNow) +
    ". While its clock is wrong, software updates fail (\"Release file is not valid yet\"), and sign-in codes and certificates can fail too.");
  const row = el("div", "cfrow");
  const msg = el("p", "muted cfmsg");
  box.append(title, p, row, msg);
  if (c.admin) {
    const fix = el("button", "primary", "Fix the clock");
    fix.title = "Sets the server's clock to this computer's time, turns network time on, and saves the time to the hardware clock";
    const later = el("button", null, "Not now");
    row.append(fix, later);
    msg.textContent = "Fix the clock uses this computer's time, so only use it if this computer's clock is right.";
    later.onclick = () => { try { sessionStorage.setItem("adminpanel.clockfix.later", "1"); } catch (e) {} box.remove(); };
    fix.onclick = async () => {
      fix.disabled = later.disabled = true;
      msg.textContent = "Setting the clock...";
      try {
        const r = await fetch("/api/clock/fix", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ now: Date.now() }) });
        const d = await r.json().catch(() => ({}));
        if (!r.ok) {
          msg.textContent = (d && d.detail ? String(d.detail) : "The clock could not be set.") + " The Date & time page has more.";
          fix.disabled = later.disabled = false;
          return;
        }
        box.classList.add("done");
        title.textContent = "The clock is right now";
        p.textContent = "It was moved " + span(d.offset) + (d.offset > 0 ? " forward" : " back") + "." +
          (d.rtc ? " The hardware clock was set too, so a restart keeps it." : "");
        row.replaceChildren();
        box.insertBefore(msg, row);   // what to do next reads before its buttons
        if (d.ntp === "on") {
          msg.textContent = "Network time is on (" + d.service + "), so it stays right from now on.";
        } else if (d.ntp === "missing") {
          msg.textContent = "No time service is installed, so the clock will drift again. Install one:";
          if (window.apInstallBtn) row.append(window.apInstallBtn("chrony", { start: c.family === "fedora" ? "chronyd" : "chrony" }));
          else row.append(el("code", null, c.family === "fedora" ? "sudo dnf install -y chrony && sudo systemctl enable --now chronyd" : "sudo apt install -y chrony"));
        } else {
          msg.textContent = "Network time could not be turned on here; try it on the Date & time page.";
        }
        const done = el("a", "btn", "Date & time");
        done.href = "/clock.html";
        row.append(done);
      } catch (e) {
        msg.textContent = "The panel did not answer. Try again in a moment.";
        fix.disabled = later.disabled = false;
      }
    };
  } else {
    msg.textContent = "An administrator can fix it from any page, or on the Date & time page.";
    const later = el("button", null, "Not now");
    later.onclick = () => { try { sessionStorage.setItem("adminpanel.clockfix.later", "1"); } catch (e) {} box.remove(); };
    row.append(later);
  }
  content.prepend(box);
})();
