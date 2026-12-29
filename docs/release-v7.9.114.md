**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.114_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Find files

The File manager can now search below a folder, not just filter the one you are in.

- **Find…** beside the filter box (or Ctrl+Shift+F) searches below the current folder:
  - **by name:** a part of it (`log`), or a pattern (`*.conf`), in any case;
  - **by kind:** files, folders, or both;
  - **by size:** empty, under 100 KB, over 1 MB, 100 MB or 1 GB;
  - **by when it changed:** in the last day, 7 days or 30 days, or not for 30 days or a year.
- **Results** show the name, folder, size, date and owner. **Show** goes to the item's folder and selects it, and **Open**, **Download** and **Properties** do what they do in the list. Double-click opens it.
- **Careful by default:**
  - it stays on the folder's own disk unless **Other disks too** is ticked, and never looks in `/proc`, `/sys`, `/dev` or `/run`;
  - it skips hidden files and folders unless **Hidden too** is ticked;
  - it never follows links, so a link that loops is fine;
  - it stops after a minute and shows the first 1,000 matches, and says when either happens.
- **What it can't see:** folders the account may not read are counted ("14 folders could not be read"). Turn on sudo to look in them too.
- Names with spaces, tabs, line breaks or other alphabets come back whole. Every search is in the audit log.
- New route: `POST /api/fs/find`. New test: tests/test_fs_find.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).
