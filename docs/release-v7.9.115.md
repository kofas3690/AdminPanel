**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.115_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## What is using space

The File manager can now show what is filling a disk.

- **Space…** beside Find shows the current folder's contents, files and folders and hidden ones, biggest first. Each has a bar, its size and its share of the folder.
- **The disk:** above the list, a bar shows the disk the folder is on (used, size and free). It turns red at 90%.
- **Drill down:** click a folder's name to see inside it, and the path at the top to go back up.
- **From a row:** **Show** goes to it in the file list, **Find…** searches in that folder (7.9.114), and **Delete** deletes it for good, after saying how much it frees.
- **Like Find:** it stays on the folder's own disk unless **Other disks too** is ticked, never follows links, and stops after two minutes (then it shows what it measured so far and says so). Folders the account may not read are counted; turn on sudo to measure them.
- **Delete never takes a folder the server needs, even with sudo.** That means the system folders themselves (`/etc`, `/usr`, `/var/lib` and the like) and any folder right inside `/`, `/etc`, `/usr`, `/var`, `/var/lib`, `/boot` and similar (for example `/etc/ssh`, `/var/cache` or `/var/lib/dpkg`). Their contents, and files there, can still be deleted. The same rule now applies to Delete in the file list.
- Every measurement is in the audit log.
- New route: `GET /api/fs/usage`. New test: tests/test_fs_usage.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).
