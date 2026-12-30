**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.119_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Compress and extract

The File manager can now make and open archives.

- **Compress…** (toolbar or right-click) makes a `.zip` or `.tar.gz` of the selected files and folders, in the same folder. It never writes over an existing file. A `.zip` opens anywhere but can't hold links, so those are left out and the message says how many. A `.tar.gz` keeps links and permissions.
- **Extract…** (for `.zip`, `.tar`, `.tar.gz`, `.tgz`, `.tar.xz` and `.tar.bz2`) first shows what is inside: how many files and folders, how big once extracted, and the names at the top. It then always extracts **into a new folder** next to the archive, named after it by default, so nothing is ever written over.
- **Refused, and said so before anything is written:**
  - entries that would land outside that folder (`../` or absolute names);
  - device files;
  - links pointing out of the folder;
  - more than 200,000 entries;
  - an archive that would not fit in the free space;
  - a file that is not a zip or tar.
  Set-user-id bits are dropped.
- **How it runs:** on the server, by its own python3, as the account, or as root with sudo. The files belong to whoever extracted them. No zip or unzip program is needed.
- Every compress and extract is in the audit log.
- New module: archiver.py, packaged in the .deb (it needs only python3, which the panel already needs). New routes: `GET /api/fs/archive`, `POST /api/fs/extract` and `POST /api/fs/compress`. New test: tests/test_fs_archive.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).
