**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.123_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Recycle bin in the File manager

**Delete** no longer has to be final. It asks whether to **Move to recycle bin** or **Delete for good**.

- **Undo** appears in the status bar right after something is moved to the bin.
- **Bin…** (in the toolbar, and under Places) lists what was deleted, where it was, when, how big it is and how long it is still kept. **Put back** returns an item to where it was, with its owner and permissions. If its folder is gone, the folder is made again.
- **Never written over:** when something is in the old place now, it asks whether to put the item back beside it, with "(restored)" in the name.
- **30 days:** items older than that are removed for good the next time the bin or the Space window is opened. Until then they still use disk space. **Empty it…** does it at once, and **Ways to free space** shows how much the bin holds.
- **Whose bin:** without sudo, your account's own (`~/.local/share/Trash`, the same one a desktop on the server uses, so items deleted there show too and are never removed by the 30 days). With sudo on, root's, which is listed and used only while sudo is on.
- **Other disks:** items are moved, never copied, so each disk has its own bin. Where your account may not have one, it says so and offers to delete for good.
- The folders Delete never takes (7.9.115) are never moved to the bin either.
- Deleting from the Space window is still for good, because its purpose is to free space.
- Moving to the bin, putting back and emptying are in the audit log.
- New modules: recyclebin.py and binstore.py (run by the server's own python3, which the panel already needs, so there are no new packages). New routes: `GET /api/fs/bin` and `POST /api/fs/bin/put`, `/restore` and `/purge`. New test: tests/test_fs_bin.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).
