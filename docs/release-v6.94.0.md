**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.94.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: scheduled container and stack backups
Container and stack backups (6.92.0) no longer need you to press **Back up now**. The **Backups** page has a new section, **Containers and stacks** (administrators):

- **Choose what to back up:** tick containers and stacks.
- **Choose when:** a time, and the days of the week (every day, or only some days).
- **Stop each one while it is copied** (on by default), for a clean copy of a database. It starts again right after, even when the copy fails.
- **Keep the newest N backups of each** (1 to 60, 10 by default). The same number now applies to **Back up now**.
- **Back them up now** runs the schedule at once.

At that time the panel backs each one up in turn, into the same backup place as the server backup. A container backup or restore that is already running is waited for, up to half an hour.

**When one fails** (the backup share is not connected, the disk is full, a container keeps no data...):
- it is an **alert** on the Alerts page, by email or chat, and on the phone (`container_backup_failed`);
- the alert stays until that container's or stack's next backup works, or it is no longer chosen.

The last 20 results are shown under the schedule, with the size of each backup or why it failed.

### Under the hood
- **The backup helper:** `cbackup KIND NAME STOP BY [KEEP]`. KEEP is 1 to 60; without it, 10 are kept, as before.
- **`cbackups.py`:**
  - `GET` and `PUT /api/containers/backups/schedule`, and `POST /api/containers/backups/schedule/run` (administrators only, like the other container backup routes; never from a phone);
  - a watcher that looks every 5 minutes whether a run is due;
  - the last 50 results are kept;
  - audited as `container_backup` with `scheduled`, and `container_backup_schedule` for a change of the settings.
- **Alerts:** kind `container-backup`, which the phone receives as `container_backup_failed` (contract section 5).
- **New `tests/test_cbackup_schedule.py`.** `tests/test_container_backups.py` also checks the number kept.
- `tests/test_audit_v1.py` looked for `abc"` anywhere in the answer, which a random request ID ending in "abc" matched about once in 4000 runs; it now looks for `"abc"` whole.
- No new packages.
