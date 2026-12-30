**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.120_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Versions of every file

Before, only system files saved with sudo kept their earlier versions (7.9.112 and 7.9.113). Now every file saved in the File manager's editor does.

- **Every save keeps the old version:**
  - **without sudo:** in your account's own `~/.local/share/adminpanel-versions`, a folder only your account can read (0700). You can list, compare and restore them yourself, and other accounts can't see them;
  - **with sudo:** in `/var/backups/adminpanel-edits` as before, root's only.
  The last 10 versions of each file are kept in each place.
- **History** (in the editor) and the new **Versions…** (right-click a file) list them newest first. Versions saved with sudo are marked, and are shown only while sudo is on.
- **Compare with:** a version can be compared with the file now, or with another kept version.
- **Restore this version** saves it back as an ordinary save, so it is checked like any save (for config files) and the version it replaces is kept too.
- A kept version is never itself kept again.
- Messages from checks no longer start with sudo's own `[sudo] password for …:` prompt.
- New test: tests/test_fs_versions.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1). `GET /api/fs/history/diff` takes `against` (another version). Version ids now start with `p` (yours) or `s` (with sudo).
