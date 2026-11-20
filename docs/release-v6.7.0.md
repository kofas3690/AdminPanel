**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.7.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: backup management for the phone app
The phone app can now see and manage backups: `GET /api/mobile/v1/backups` says whether a backup is idle, starting or running (with elapsed time and the size written so far), the last result, the last good copy, the destination, the schedule, how many copies exist and how much disk is free, and whether the next run will remove the oldest copy. There is also a history of runs (successes, failures and cancellations, newest first) and the list of copies on the destination.

**Back up now** and **Cancel** are available from the phone for roles that may run backups. Both need an `Idempotency-Key`, so a bad connection and a retry can never start two backups. Only one backup runs at a time; asking for a second gets a clear 409. Both actions are written to the audit log with the phone and the request ID (`backup_start`, `backup_cancel`).

Cancelling stops the running backup safely: the unfinished file is removed, finished copies and the last result stay untouched, so cancelling never raises a false "backup failed" alert. Only backups started from the panel or the timer can be cancelled; one started by hand in a terminal is refused with an explanation.

The backup helper now keeps a bounded history of the last 30 runs (`/var/lib/adminpanel/backup-history.json`) with start time, duration and how many old copies were removed. It also reports progress while a backup runs.

The phone never sees host paths, share passwords or the contents of a copy. Details: [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 12. The capabilities answer now says `"backups": true`.

### Good to know
- The package adds two permitted helper commands (`history`, `cancel`) to the backup sudoers file. Nothing else about privileges changes.
- The web Backups page works as before. Older app versions keep working; they do not show the backups screen.
- No new package is needed.
