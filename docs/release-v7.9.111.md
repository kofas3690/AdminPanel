**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.111_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Owner, group and permissions in the File manager

A file's or folder's **Properties** now changes its owner and group as well as its permissions, for one item or for a folder and everything in it.

- **Owner and group:** type or pick from this server's users and groups (people and root first). **Change owner** runs `chown`, or `chgrp` when only the group changes. Giving a file to another account needs sudo (7.9.110). Without sudo you can still change the group to one of your own groups, and the page says so.
- **And everything inside** (folders): before anything changes, it shows how many files, folders and links are inside and who owns them now (for example "1,245 items. Now: 1,190 kofas:kofas, 55 root:root"), then asks. Links are changed themselves, never what they point to.
- **Permissions for everything inside:** folders get one mode and files another (for example 755 and 644), so files don't become executable. Links are left alone.
- **Refused:** the whole content of a system folder (`/`, `/etc`, `/usr`, `/var`, `/home` and the like), because that would break the server. A folder inside one is fine. The owner of `/` itself is not changed here either.
- **Audit log:** every change, with "(sudo)" when sudo did it.
- New routes: `GET /api/fs/owners`, `GET /api/fs/ownership`, `POST /api/fs/chown`; `POST /api/fs/chmod` takes `recursive` and `file_mode`. New test: tests/test_fs_ownership.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).
