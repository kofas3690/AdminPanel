**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.4_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: no distribution logo on Fedora, AlmaLinux and Rocky Linux
The sign-in page and the menu show the logo of the system the panel runs on, taken from the system's own files. On Ubuntu and Debian it was there; on Fedora, AlmaLinux and Rocky Linux it was missing.
- **Most servers had no logo files.** A minimal or cloud install of these systems often leaves out the logo package (`fedora-logos`, `almalinux-logos`, `rocky-logos`). The .rpm now recommends it (all of them answer to `system-logos`), so dnf installs it with the panel or with this update. The self-check names the package for your system when it is missing.
- **The smallest size was picked.** AlmaLinux and Rocky ship the logo only as PNG images from 16×16 to 256×256, and the panel took the 16×16 one. It now takes the largest. An SVG, where there is one, is still preferred.
- **`system-logo-icon`**, the name the RHEL family's logo package also uses, is now looked for too.

If the logo still does not show after the update, restart the panel once: it remembers the result of its search for a minute.

### Fixed: "nothing is listening on port 8000" straight after setup
Setup restarts the panel just before its checks, and the check looked only once, a moment too soon. It now waits up to 15 seconds for the panel to listen again.

### Under the hood
- `distrologo.py`: the size in the icon folder's name (`256x256`) ranks PNGs; `system-logo-icon` is a candidate.
- `packaging/rpm/build-rpm.sh`: `Recommends: system-logos`.
- `adminpanel-selfcheck`: names the logo package; the port 8000 check waits.
- Tests: `tests/test_distrologo.py` gained AlmaLinux's and Rocky's layouts, and `tests/test_rpm_python.py` the packaging checks.
