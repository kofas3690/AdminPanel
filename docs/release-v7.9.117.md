**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.117_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Ways to free space

The File manager's **Space…** dialog (7.9.115) now starts with **Ways to free space**: what can be cleaned safely, with how much each would free, biggest first. Only those worth 1 MB or more are shown.

- **Each one uses the panel's own tool for it**, the same careful way as on its page:
  - **Package cache:** downloaded packages already installed (Free up space's *Empty the package cache*).
  - **Packages nothing needs:** usually old kernels. The running kernel and the newest stay.
  - **System journal:** keep the last two weeks (the Journal page's vacuum).
  - **Update kit folders, crash reports and old snap versions** (Free up space).
  - **Unused Docker images and build cache:** **Open** goes to the Docker clean-up page, because choosing what goes is done there.
- **New: old rotated logs in /var/log.** These are the copies logrotate already set aside (`.gz`, `.xz`, `.bz2`, `.zst`, `syslog.1`, `.old`). The logs being written are never touched. Measuring works as the account; removing needs sudo, and the dialog says so.
- Every button asks first, and the list and the folder sizes are measured again afterwards. Docker can take a while to measure, so it is added when it comes, without holding up the rest.
- Every clean-up is in the audit log, as on its own page.
- New routes: `GET /api/fs/rotated` and `POST /api/fs/rotated/clean`. New test: tests/test_fs_rotated.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).
