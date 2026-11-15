**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.9.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Changed
- **The package now installs the programs its pages need.** `apt install ./adminpanel_5.9.0_all.deb` also installs everything the panel calls, so no page fails with "not installed" on a fresh server. New required packages: `openssh-server`, `passwd`, `procps`, `kmod`, `apt`, `dpkg`, `tar`, `e2fsprogs`, `iputils-ping`, `iputils-tracepath`, `bind9-dnsutils` (or `dnsutils`), `cron`, `ufw`, `fail2ban`, `smartmontools` and `unattended-upgrades`. Programs for optional pages are **recommended** (`certbot`, `python3-certbot-nginx`, `cifs-utils`, `nfs-common`, `parted`, `lvm2`, `xfsprogs`, `mdadm`, `cryptsetup`, `open-iscsi`, `wireguard-tools`, `multipath-tools`, `targetcli-fb`, `dmidecode`), so `apt` installs them too unless you use `--no-install-recommends`. Large or invasive extras are only **suggested**: `docker.io` with `docker-compose-v2`, `mariadb-client`, `postgresql-client`, `squid` and `msmtp-mta`.
- **`adminpanel-selfcheck` checks for the programs the panel needs.** If any is missing it fails with the exact `sudo apt install ...` command, and it lists the optional ones that are not installed.

### Notes
- Installing `ufw`, `fail2ban` and `openssh-server` does not change your firewall rules: UFW stays off until you enable it, and `fail2ban` starts with the distribution's default settings (an SSH jail). Review them on the *Firewall* and *Fail2ban* pages.
- On upgrade, `apt` installs the new required packages from your normal package sources, so the server needs access to them.
