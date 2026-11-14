**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.3.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Restore from a backup, on the Backups page.** Until now the page could only list, check and delete copies and told you to restore on the console. Each copy now has a **Browse and restore** button. It shows what is inside the copy (search by part of a name), and you can restore everything or tick up to 50 files and folders.
- Restored files go into a **protected staging folder** on this machine (`/var/lib/adminpanel/restore/<copy>`, openable only by root). **Your live files are never overwritten.** A new *Restored folders* list shows each restore with its file count, size and path, and a Delete button. To put a file back you copy it from that folder on the console, for example `sudo cp -a /var/lib/adminpanel/restore/<folder>/etc/hostname /etc/hostname`, so you stay in control of what replaces what.
- Works for copies on this machine, on a network share and on another disk.

### Security note
- The Backups helper, `adminpanel-backup`, gained four commands: `contents`, `restore`, `restores` and `restore-delete` (exact sudo rules). A copy is named by its file name and must be one the helper lists. Extraction uses Python's standard `data` filter, which refuses names that leave the folder (`../`), links that point outside it, devices and other special files, and removes set-uid bits and world-writable permissions; anything refused is skipped and counted. The helper checks free space first, allows at most 3 restored folders at a time, and only ever writes inside its own staging folder. Restores and deletions of restored folders are recorded in the audit log. The remote-management account (Servers page) does **not** get these rules.
