**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.49_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: maintenance windows for the Uptime monitors
As in Uptime Kuma. An update, a reboot or a move takes a website down on purpose, and that should not page anyone or count against its uptime. On the **Uptime** page, **Schedule maintenance**:
- **Now, for a while:** 15 minutes to a day, from now.
- **Once:** from a start to an end (up to 30 days long, starting within a year).
- **Every week:** on chosen days, at a time of day on this server's clock (daylight saving time is followed), for up to a day. A window past midnight carries on into the next day.

It covers chosen monitors, or **all monitors**, which includes those added later.

**During a window** its monitors:
- are not checked;
- show **Maintenance** (blue), with the window's name and when it ends;
- raise no "is down" alert. Certificate expiry warnings still come.

No heartbeats are recorded, so the time does not count against their uptime, and the response-time chart shows it as a blue band. **After it**, they start afresh: checked at once, with their failures from before the window forgotten.

The **Maintenance** card lists each window: on now and until when, planned and when next, or over. Administrators can **End now** (for a weekly window, only this time) and **Remove**. Everyone may look. Windows that ended more than 30 days ago are cleared away; at most 50 windows.

**The phone:** apps before the next one know no "maintenance" status, so a monitor in a window shows as **Paused**, with a message naming the window and when it ends.

### Under the hood
- New `uptimemaint.py`: `GET /api/uptime/maintenance`, `POST /api/uptime/maintenance` (`now`, `once` or `weekly`), `POST /api/uptime/maintenance/{id}/end`, `DELETE /api/uptime/maintenance/{id}`; `active_for()`, `periods()`.
- `uptime.py`: `due()` skips monitors in a window and resets them after it; the status `maintenance` with the window; the down alert is held back; the history and the Dashboard's series carry the windows (`maintenance`: `[[start, end]]`).
- `mobileuptime.py`: maintenance is shown to the phone as paused, with the reason, and counted with the paused ones.
- New test: `tests/test_uptime_maintenance.py`.
