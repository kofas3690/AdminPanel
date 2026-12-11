**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.7_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: pages that change the system on AlmaLinux and Rocky Linux 9, Debian 12 and Ubuntu 22.04
The first install on AlmaLinux 9 showed "Configuration unavailable: sudo: The "no new privileges" flag is set" on the Network page, and every page that changes the system failed the same way. The panel's service runs as its own user with some extra hardening (`LockPersonality`, `ProtectClock`, `RestrictNamespaces` and a few more). systemd 254 and newer apply those without side effects. Older systemd (252 on AlmaLinux and Rocky Linux 9 and on Debian 12, 249 on Ubuntu 22.04) can only apply them by also setting "no new privileges" on the panel, and then `sudo` can never become root.

On those systems the package now adds `/etc/systemd/system/adminpanel.service.d/40-adminpanel-older-systemd.conf`, which turns those options off. The panel still runs as its own user and only listens on 127.0.0.1. On systemd 254 and newer (Ubuntu 24.04, Debian 13, Fedora) nothing changes, and the file is removed if it is there. Removing the package removes it too.

If you added your own drop-in by hand to get past this, you can delete it after updating.

### New in the self-check
It now checks that the running panel does not have "no new privileges" set. If it does, it says how to fix it: reinstall the package on older systemd, or look for extra hardening with `systemctl cat adminpanel`.

### Under the hood
- `packaging/debian/postinst` and `packaging/rpm/post.sh`: the drop-in when `systemctl --version` is below 254, removed otherwise.
- `packaging/debian/postrm` and `packaging/rpm/postun.sh`: remove it with the package.
- `adminpanel-selfcheck`: reads `NoNewPrivs` from the panel's `/proc/PID/status`.
- New test: `tests/test_older_systemd.py`, which also checks that the drop-in covers every such option the unit sets.
