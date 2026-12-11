**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.8_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: install optional programs with one click
Pages that need an optional program used to say "Run `sudo dnf install -y wireguard-tools` on the server" or "Install the package on the Packages page". They now have an **Install** button. It first shows what will be installed and how much space it takes, and installs only after a second click. The install runs as the same job as the Packages and Software updates pages, so its progress and full output are there too. When the program comes with a service (Docker, fail2ban, systemd-networkd, MariaDB), the button also enables and starts it. Then the page reloads. The command is still shown beside the button, for those who prefer the terminal.

| Page | Button |
|---|---|
| VPN, Quick VPN | Install wireguard-tools; on Fedora and the RHEL family, Install and start systemd-networkd |
| Containers, Images, Volumes, Docker networks, Stacks | Install Docker (`docker.io`, or `moby-engine` on Fedora) and start it; Start docker when it is installed but off; Install the Compose plugin |
| Blocked addresses | Install fail2ban and start it; Start fail2ban |
| Certificate renewal | Install certbot |
| Automatic updates (Ubuntu, Debian) | Install unattended-upgrades |
| Storage | Install smartmontools, lvm2, mdadm, cryptsetup, open-iscsi or multipath-tools; a mail program for RAID alerts |
| Databases | Install MariaDB and start it; Install PostgreSQL (Ubuntu and Debian; on Fedora it needs `postgresql-setup --initdb`, so the command is shown) |
| Hardware | Install dmidecode and the other tools its notes name |
| Shares | Install cifs-utils or nfs-common when a mount says it is missing |

On AlmaLinux and Rocky Linux some programs (systemd-networkd, fail2ban) are only in EPEL. When dnf cannot find one, the button shows dnf's message and offers **Add EPEL first**.

The button uses the same permissions as the Packages page, so an account whose role may not install software is told so. If another install or update is running, it says to wait for it.

### Changed: systemd-networkd can be started from the panel
The Services helper never touched systemd-networkd, because stopping it can cut a server off the network. It can now be started and enabled, so that the VPN page can turn it on. Stopping, disabling and restarting it are still refused.

### Under the hood
- `static/theme.js`: `apInstallBtn(name, {start})`, `apStartBtn(unit)` and `apBanner(text, node)`. A page that redraws with the same message keeps an install that is running.
- `packaging/live/sbin/adminpanel-units`: `START_ONLY = ("systemd-networkd.service",)`.
- Shares: the "not installed" error when mounting gets an Install button for `cifs-utils` or `nfs-common`.
- The pages above, `static/app.css` (`.apinst`).
- New test: `tests/test_install_buttons.py`. The button was also tried in Chromium with the API faked: the plan first, the job, the service started, Add EPEL first, a failed install, a busy job, a viewer, and a redraw.
