**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.52_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: whole-server maintenance on the web
The whole-server maintenance (6.8.0) could only be started from the phone. Now the **Alerts** page has a **Maintenance** section:
- **Start maintenance** now or at a time (up to 30 days ahead), for 15 minutes to a day, with a reason. **Hold alerts** is on by default and pauses the uptime monitors too (7.9.51).
- The window that is on, with when it ends and how many alerts it has held so far, and **End now**.
- Planned windows, with **Cancel**.
- **Recent windows**, with how many alerts each held.

They are the same windows as on the phone: one started on the web shows on the phone, and the other way round, with the same rules (no overlaps, at most 20 planned) and the same audit log entries. Everyone can see them; administrators start, end and cancel.

**A blue chip, "Maintenance until 23:54",** shows in the top bar of every page while a window is on, and opens the section.

### Fixed: email and chat did not hold alerts
"Holds alerts" only held them on phones. Email, Telegram and WhatsApp still sent every alert during a maintenance window, so a planned reboot still woke people up. Now nothing is sent on any channel while a window holds alerts. When it ends, anything still wrong is sent once, and anything that cleared up during it is not.

### Under the hood
- `mobilemaint.py`: `overview_data()`, `do_start()` and `do_end()`, shared by the phone's routes and the new web routes `GET /api/maintenance`, `POST /api/maintenance`, `POST /api/maintenance/{id}/end` (administrators; `roles.py`).
- `alerts.py`: `notify_once()` sends nothing while `mobilemaint.muting()`; `GET /api/alerts` has `maintenance` (the window that is on).
- `static/alerts.html`, `static/page/alerts.js`, `static/shell.js`. New test: `tests/test_maintenance_web.py`.
