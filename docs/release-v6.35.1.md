**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.35.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: deleting a backup copy on purpose no longer raises "A backup is missing"
The check for vanished copies compared the recorded backups with the files on disk, so a copy you deleted yourself, from the web page or from the phone (6.35.0), was reported as missing and raised a critical alert. The helper now remembers which copies were removed on purpose and leaves them out. A copy that disappears by itself is still reported.
- Copies you already deleted before this update keep the old count until they drop out of the "keep N" window.
- Test extended: `tests/test_backup_missing_alert.py`.
