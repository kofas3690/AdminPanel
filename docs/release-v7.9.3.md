**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.3_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

This release makes AdminPanel install on AlmaLinux and Rocky Linux 9. Found on AlmaLinux 9.9.

### AlmaLinux and Rocky Linux 9
Version 9 keeps Python 3.9 as `python3`, and the panel needs 3.10 or newer. The .rpm refused to install ("nothing provides python3 >= 3.10"), and pointing `python3` at a newer Python is not a way round it: dnf, semanage and firewalld are built for the system's 3.9.
- **The .rpm accepts `python3.11` or `python3.12`.** On version 9, dnf installs `python3.11` beside 3.9 by itself. `python3` keeps meaning 3.9.
- **The panel uses the newest Python that is 3.10 or newer:** the system's `python3` where it is new enough (Fedora, version 10), else `python3.12` or `python3.11`. The root helpers keep using the system's `python3`, and they work on 3.9 (their tests pass on it).
- **An environment made with a Python that is now too old is made again.** This is the case if `python3` was pointed at 3.11 and then back at 3.9.
- **Optional programs from EPEL.** On version 9, systemd-networkd (for the VPN), fail2ban and certbot come from EPEL. The self-check and the VPN page say so.

### Fixed: the self-check's "no logo of this distribution was found"
This warning showed on every Fedora, AlmaLinux and Rocky Linux machine, even with a logo. The check ran with the system's Python, which does not have the panel's packages. It now runs with the panel's own Python.

### Setup says why SELinux could not allow the port
When `semanage` failed, setup said only "could not make port 8443 a web port". It now adds semanage's own error.

### Under the hood
- `packaging/rpm/build-rpm.sh`: `Requires: (python3 >= 3.10 or python3.11 or python3.12)`.
- `packaging/rpm/post.sh`: chooses `$PY`, and makes `/opt/adminpanel/.venv` again when its Python is older than 3.10.
- New test: `tests/test_rpm_python.py`, with stand-in Pythons for AlmaLinux 9, version 9 with only 3.11, and Fedora.
