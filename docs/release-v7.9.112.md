**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.112_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Editing as root, safely

With sudo on (7.9.110), the File manager's editor now protects the files a mistake in which can lock you out or stop a service.

- **A copy of the old version first:** saving a file that is not your own account's (a system file) first copies the old version to `/var/backups/adminpanel-edits`. The folder is root's only, the last 10 copies of each file are kept, and they sit outside the config folders so that nginx's `sites-enabled/*` or cron never load a copy. The editor says where the copy went.
- **Checked before it counts:**
  - `/etc/sudoers` and `/etc/sudoers.d/*` with `visudo -c`, `/etc/ssh/sshd_config` with `sshd -t`, and `/etc/fstab` with `findmnt --verify`: the new text is checked as a file of its own before it replaces the old one. A broken one is not saved, and the file stays as it was.
  - nginx (`/etc/nginx/`), Apache (`/etc/apache2/`, `/etc/httpd/`) and `sshd_config.d`: the program checks its whole configuration with the new text in place. If that fails, the old text is put back at once. The service is not reloaded, so it never sees a broken file.
- **What you see:** opening such a file says how it will be checked and that a copy is kept. A failed check shows the checker's own words (for example `invalid number of arguments in "index" directive ... :5`) with **Back to the text** and **Save anyway**.
- **Save anyway** saves without the check, after asking, and the audit log records it. It is never offered for sudoers, because a mistake there can take away sudo.
- **Fair to files that were already broken:** if the check already failed before your change, it does not stop the save, and the editor says so. For fstab, only new errors stop it.
- A checker that is not installed is skipped, and the editor says so.
- Without sudo, saving works as before.
- New test: tests/test_fs_safe_edit.py. It runs the real visudo, nginx -t, sshd -t and findmnt --verify, only as root with ADMINPANEL_SUDO_TEST=1.
