**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.48_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Hang guard (System, Hang guard)
A small server that runs out of memory can stop answering altogether: no SSH, no panel, and a failed "instance status check" at the cloud provider, until someone restarts it by hand. The new page keeps that from happening, or makes the server restart by itself, and keeps the log so that you can see why afterwards.

**How the last boot ended.** At the top: shut down cleanly, or **stopped without shutting down**, with when it stopped, when it started again, and the signs in that boot's log: out of memory (the kernel's or earlyoom's), a processor stuck in the kernel, a blocked task, a kernel error, disk errors. **Logs for the last minutes before it stopped** opens the Logs explorer at that moment. An alert says the same for a week after such a restart.

**The protections, each with a switch:**
- **Free memory before the server freezes (earlyoom):** when memory and swap are almost full, it ends the program using the most memory instead of letting everything slow to a stop. It never chooses SSH, systemd, nginx, the panel and its helpers, the VPN or the container engines. This is the most useful one on a small server.
- **Restart by itself after a kernel crash:** `kernel.panic = 10`, `kernel.panic_on_oops = 1` and `kernel.softlockup_panic = 1`, set and saved through the Kernel settings page's helper. The three settings are also on that page now.
- **Keep the log across restarts:** the journal is kept on disk (at most 300 MB) instead of in memory only, where a restart loses it, with the reason it froze. Turning it off deletes only the folder this page made.
- **Swap** and the **hardware watchdog** are shown, with a link to the Swap page.

**Turn on everything recommended** does all three at once. The page is also a tab beside Kernel settings, and the menu's search finds it by "frozen", "oom", "crash", "instance status check" and the like.

**Installs:** earlyoom is now recommended by the package (Debian and Ubuntu: `earlyoom`; Fedora: `earlyoom`; the RHEL family: from EPEL), so new installs bring it along, and the self-check names it when it is missing. On an existing server: `sudo apt install earlyoom`, then turn it on here.

### Under the hood
- New root helper `adminpanel-hangguard`: `status`, `journal on|off`, `earlyoom on|off` and nothing else (its own sudo rule, no wildcards). It writes `/etc/systemd/journald.conf.d/90-adminpanel.conf`, `/etc/systemd/system/earlyoom.service.d/90-adminpanel.conf` and `/var/lib/adminpanel/hangguard.json`.
- New `hangguard.py` (`GET /api/hangguard`, `POST /api/hangguard/{journal|earlyoom|restart}`, administrators only), `hang_alerts` in `alerts.py`, `static/hangguard.html`, `static/page/hangguard.js`.
- `adminpanel-sysctl`: `kernel.panic`, `kernel.panic_on_oops`, `kernel.softlockup_panic`.
- New test: `tests/test_hangguard.py`.
