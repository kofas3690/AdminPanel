**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.32.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a warning when backups you should still have are gone
"Keep the newest 7 copies" only means something if the copies are really there. Someone deleting copies by hand, a cleaned backup folder or a swapped disk used to go unnoticed until the day you needed a restore.
- The Alerts list (and email, chat and phone alerts) now shows **"A backup is missing"** or **"Some backups are missing"** when copies that the keep rule should still hold can no longer be found in the backup folder. It is a warning, and critical when all or all but one of the recent copies are gone.
- Normal pruning never triggers it: old copies are only removed once newer ones push them out of the newest N. Only copies recorded for the current destination count, and it needs two recorded copies before it can judge. It clears by itself once newer copies replace the missing ones.
- It does not look when the destination is not connected (a network share that is down says so in its own way), and it never connects one.
- The phone gets its own event type, `backup_missing`, opening the Backups screen (app 0.28.1 gives it the backup icon).
- The root helper's `brief` report carries a new `kept` field ({keep, expected, missing}). The rule lives in `backupcheck.missing_alert()`.
- New test `tests/test_backup_missing_alert.py` (includes the real helper).
