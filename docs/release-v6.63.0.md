**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.63.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: scheduled updates of your servers
The Servers page has **Scheduled updates**: switch it on, pick **Every day** or a day of the week, and a time in this server's local time (for example Sunday 03:00).

**What happens at that time:** the servers that meet all three conditions are updated one after another, exactly as with **Update all behind**. It stops at the first that fails.
- They are behind.
- They are on the remote list.
- They allow it. The panel asks each one with `sudo -n -l`, which only asks and runs nothing, so only servers with `sudo adminpanel-setup remote-updates on` are touched.

**Servers that are left out:**
- **Not answering, not allowed, or older than 6.63.0:** left out, and named in **Last run** with the reason. A server older than 6.63.0 cannot say whether it is allowed, so update it to 6.63.0 once by hand first. If that leaves nothing to update, a *warning* alert says so.
- **Nothing behind:** nothing happens, and no alert is sent.

**Timing:**
- Each slot runs once. If the panel is down at that minute, it still runs within the next 30 minutes; after that the slot is missed.
- Switching it on during an open slot does not start it at once; the next slot counts.

**Results:** each server's result arrives as an alert, as since 6.62.2, marked *(on schedule)*.

**Who:** only administrators can change the schedule. Every change and every run is in the audit log.

### Under the hood
- `remote.py`: `due()`, `next_run()`, `run_scheduled()` and a worker thread started with the panel. `GET` and `PUT /api/remote/updates/schedule`.
- `actions.updates_job()` now also says whether this machine allows it (`allowed`).
- `fleet.html`, `fleet.js`, `app.css`, `docs/REMOTE.md`.
- New alert type: `fleet_update_skipped`.
- Tests: `tests/test_remote_updates.py`. It covers the slot window, weekdays, once per slot, allowed or not, servers that do not answer, nothing behind, and the alerts.
