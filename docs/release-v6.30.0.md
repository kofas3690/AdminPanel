**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.30.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a warning when a backup is much bigger than usual
A hidden editor folder once took a backup from 110 MB to 600 MB and nothing said so until the disk was full.
- The Alerts list (and email, chat and phone alerts, like every other alert) now shows the warning **"The newest backup is much bigger than usual"** when the latest successful backup is at least twice the usual size (the median of the seven before it) and at least 50 MB bigger. It says how big it is and where to look: Backups, "What makes a backup big".
- It needs three backups before it can say what is usual, and it works for scheduled and manual backups. It clears by itself after the next normal-sized backup. A failed latest run still shows only "The last backup failed".
- The phone gets its own event type, `backup_grew` (it was never mislabelled as a failure), opening the Backups screen.
- The root helper's `brief` report now carries the sizes of the last successful runs. The one rule for "bigger than usual" lives in `backupcheck.growth()` and is shared with the phone's Backups screen.
- New test `tests/test_backup_jump_alert.py` (includes the real helper).
