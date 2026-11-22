**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.33.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: backup copies are checked on a schedule
Having a copy is not the same as being able to restore from it. A copy can be cut short or damaged on the disk or share and you would only find out on the day you need it.
- When scheduled backups are on, the hourly run now **reads one copy right through** (`tar -tz`; nothing is written or extracted) at most once every 20 hours. A copy never checked goes first, newest first, then the one checked longest ago, so every kept copy is tested in turn. It runs at idle priority, never while a backup is running, and never connects a destination that is not already connected.
- A failed read is tried once more before the copy is called damaged, and a slow check or a copy that was deleted while it was read records nothing.
- The Alerts list (and email, chat and phone alerts) shows **"A backup copy is damaged"** (critical). It clears when the copy is deleted, pushed out by newer ones, or checked again and found fine.
- The Backups page shows, under each copy, when it was last checked and whether it was fine. The **Check** button records its result the same way.
- The phone gets its own event type, `backup_damaged`, opening the Backups screen (app 0.28.2 gives it the backup icon).
- The root helper's `brief` report carries a new `verify` field ({copies, checked, bad, last_t, bad_t}); results are kept in `/var/lib/adminpanel/backup-verify.json`. The rule lives in `backupcheck.damaged_alert()`.
- New test `tests/test_backup_verify.py` (includes the real helper).
