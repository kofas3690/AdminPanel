**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.41_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Uptime monitors (System, Uptime)
In the manner of Uptime Kuma: monitors that check, every so often, that something is up, and keep each check (a heartbeat) for 30 days.

**What a monitor can check:**
- **A website (HTTP or HTTPS):** it answers with a status below 400, after redirects. It can also be told a keyword the page must contain. For https the certificate is checked, and its expiry date is read (every 6 hours). A self-signed certificate can be accepted, and then its expiry is not watched.
- **A TCP port:** something accepts a connection on host:port (a database, SSH, a game server).
- **Ping:** a host answers ping, with its round-trip time.
- **A container on this server:** it runs and is not unhealthy.
- **A service on this server:** the systemd service is active.

**The page:**
- **The list:** for each monitor, its uptime over 24 hours, whether it is up, and a heartbeat bar of its last 30 checks (hover one for its time, response time and why it failed).
- **A monitor's details:** its uptime over 24 hours, 7 and 30 days, its average response time, the certificate's days left, and a response-time chart over 1 hour to 30 days, with failed stretches in red.
- **Who can do what:** everyone may look. Administrators add, edit, pause, check now and remove monitors.

**Down and alerts.** A monitor is **failing** after a failed check and **down** after as many failures in a row as it allows (2 by default). A monitor that is down is a **critical alert**: the Alerts page, email, chat and the phone's alerts, like any other. A certificate that expires within its warning days (14 by default) is a warning, and critical in its last 3 days.

**Where the checks run.** Checks run in the panel, from this server, as the panel account, up to 8 at a time. Each check may take 1 to 30 seconds, and a monitor is checked every 20 seconds to an hour (60 by default). Up to 50 monitors. No user name or password may be put in a web address, because it would be stored and shown. Redirects are followed only to http and https.

No new program is needed: ping (iputils-ping, or iputils) is already installed with the panel.

### Under the hood
- `uptime.py`: the monitors (kept in the panel database), the checks, the heartbeats (the `uptime_beats` table, kept 30 days), the loop (every 5 seconds it starts what is due), and `/api/uptime` (GET for everyone; POST, PUT and DELETE for administrators, audited as `uptime_add`, `uptime_change`, `uptime_pause`, `uptime_resume` and `uptime_remove`).
- `alerts.py`: `uptime_alerts()`. `roles.py`: `/api/uptime` in ADMIN_WRITE. The menu has Uptime under System.
- Next: Uptime on the phone, then a Dashboard of graphs (with the monitors' response times) and a Logs explorer.
- New test: `tests/test_uptime.py`, with real checks against a small web server here.
