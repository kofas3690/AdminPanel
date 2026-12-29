**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.116_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Reload after a safe save

A checked save (7.9.112) of a service's settings now offers to make the service use them, without leaving the editor.

- **Reload nginx now** (or Apache, or SSH) appears after a checked save with sudo on. It runs the check once more (a file saved with Save anyway is not reloaded while its check fails), then `systemctl reload`. It never restarts, so connections stay. Then it watches the service for a few seconds.
- **It says how it went:**
  - reloaded and running with the new settings;
  - the reload failed but the service is still running with its old settings;
  - the service is not running after the reload.
  When it did not go well, it shows the service's own last log lines (for example nginx's `cannot load certificate ...`).
- **SSH:** where SSH starts for each new connection (ssh.socket, as on newer Ubuntu), it says new connections already use the new settings. Fedora's `sshd.service` is found too.
- **fstab:** **Tell systemd (daemon-reload)** makes systemd read the new mounts. Nothing is mounted or unmounted.
- A service that is not running is not reloaded; start it on the Services page. Every reload is in the audit log.
- New route: `POST /api/fs/reload`. New test: tests/test_fs_reload.py. It uses the real nginx -t and sudo, with stand-ins for systemctl and journalctl, and runs only as root with ADMINPANEL_SUDO_TEST=1.
