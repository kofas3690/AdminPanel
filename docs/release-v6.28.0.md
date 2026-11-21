**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.28.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: see what makes a backup big, and choose folders to leave out (Backups page)
Prompted by a backup that grew from 110 MB to 600 MB because of a hidden editor folder.
- **Folders to leave out:** a new box in the settings. Each line is a full path inside a folder you save (for example `/home/you/Downloads`). Backups skip it and everything below it. The helper checks every line again: it must be a plain full path (no `..`, no `*`, `?` or `[`), it must exist and lie inside a saved folder, at most 30. A refused save changes nothing.
- **What makes a backup big:** a new Measure button lists the biggest folders one and two levels inside the folders you save, with their sizes (before compression), and a **Leave out** button on each that adds it to the box. The total, and how much of it is already left out, is shown. Measuring stops after 100 seconds.
- Editor servers and caches (`.vscode-server`, `.cursor-server`, `.cache`) stay left out as in 6.26.1.
- The audit record of a settings change now says how many folders are left out. Old settings files without the new field keep working.
- New root-helper command `adminpanel-backup sizes` (read only), new route `GET /api/backup/sizes`; new tests `tests/test_backup_exclude.py` (runs the real `tar` and `du`) and `tests/test_backup_route_exclude.py`.
