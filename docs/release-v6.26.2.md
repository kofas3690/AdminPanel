**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.26.2_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: a failed backup is reported even when scheduled backups are off
Found on the test server: a backup started by hand was refused because the disk was nearly full, and nothing warned about it, because the backup alerts only watched scheduled backups.
- With scheduled backups off, a backup that failed (for example "less than 500 MB free") now raises the critical alert "The last backup failed". It shows on the Alerts page, in email and chat alerts, and on the phone, and it goes away when a backup succeeds or after seven days.
- The phone's Backups screen shows the same problem instead of only "Scheduled backups are off".
- Scheduled backups behave as before.
- New test `tests/test_backupcheck.py`.
