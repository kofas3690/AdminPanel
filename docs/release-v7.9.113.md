**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.113_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Earlier versions of a system file

7.9.112 keeps a copy of a system file's old version each time it is saved with sudo. The editor can now show those copies and put one back.

- **History** in the editor (for a system file, with sudo on) lists the kept versions, newest first, with their date and size. They are the last 10 saves with sudo, kept in `/var/backups/adminpanel-edits`.
- **Side by side:** picking a version compares it with the file as it is now. Changed lines are red on the left (that version) and green on the right (now), with line numbers and three lines of context around each change, and a count of the lines that differ.
- **Restore this version** puts it in the editor and saves it, after asking. That is an ordinary save: it is checked like any other (visudo, sshd -t, nginx -t and the rest), and the version it replaces is kept too, so a restore can itself be undone.
- Reading a kept version is in the audit log. Without sudo, History says to turn sudo on, because the copies are root's only.
- New routes: `GET /api/fs/history`, `/api/fs/history/diff` and `/api/fs/history/copy`. New test: tests/test_fs_history.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).
