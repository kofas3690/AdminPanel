**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.5_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the right logo package on Fedora, AlmaLinux and Rocky Linux
7.9.4 asked for the logo package by the name they all share, `system-logos`. That name is also met by `generic-logos`, which has no distribution's logo, so dnf could pick that one instead. The .rpm now names each system's own package: `fedora-logos` on Fedora, `almalinux-logos` on AlmaLinux and `rocky-logos` on Rocky Linux.

On a Fedora 45 server the only logo package was `fedora-logos-httpd` (the web server's test page), so there were no logo files to show. `sudo dnf upgrade --refresh adminpanel` now installs `fedora-logos`; then `sudo systemctl restart adminpanel` once, and the logo shows on the sign-in page and in the menu.

### Under the hood
- `packaging/rpm/build-rpm.sh`: `Recommends: (fedora-logos if fedora-release-common)`, `(almalinux-logos if almalinux-release)`, `(rocky-logos if rocky-release)`.
- `tests/test_rpm_python.py` checks them.
