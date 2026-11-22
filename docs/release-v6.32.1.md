**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.32.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: the "Open" button on backup alerts
The **Open** link on every backup alert (backup failed, overdue, grew, and the new "A backup is missing") pointed at `/backup.html`, which does not exist, so it showed "Not Found". It now opens the Backups page (`/backups.html`). Found while testing the missing-backups alert.
- Tests for the backup alerts now check the correct link.
