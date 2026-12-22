**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.80_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The release check passes on a nearly full disk

Five tests needed free space on the machine running them, not only the code they test:

- **The backup tests** (`test_backup_exclude.py`, `test_backup_helper.py`, `test_backup_skip.py`, `test_container_backups.py`) failed when the temporary folder had less than 500 MB free. The backup helper rightly refuses to write a backup then.
- **`test_offsite_restore.py`** needed 256 MB free to bring a backup back.

Each now lowers that limit to 1 MB in its own copy of the helper, since free space is not what it tests. The whole release check was run with only 150 MB free in the temporary folder, and passes.

Nothing changes on a server. The real limits stay as they were: a backup needs 500 MB free, a restore 200 MB more than it puts back, and bringing back an off-site backup 256 MB. That last one now has a name in `adminpanel-offsite` (`FETCH_HEADROOM`), with the same value.
