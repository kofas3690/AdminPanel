# 🛡️ AdminPanel

**A web control panel for Ubuntu and Debian servers.** Manage services, updates, firewall, users, storage, networking, logs, files and a terminal from one HTTPS page, protected by a password and two-step verification.

![Dashboard](screenshots/dashboard.png)

> **Status:** version 7.9.101, active development. Install only on machines you control. The panel can change disks, networking and accounts.

---

## Contents

- [Features](#-features)
- [Quick start](#-quick-start)
- [Documentation](#-documentation)
- [How it stays safe](#-how-it-stays-safe)
- [Screenshots](#-screenshots)
- [Building from source](#-building-from-source)
- [Project layout](#-project-layout)
- [Roadmap](#-roadmap)
- [Contributing](#-contributing)

---

## ✨ Features

| Area | What you can do |
|---|---|
| **Sign-in** | Password (argon2) + TOTP two-step verification, one-time recovery codes, persistent sessions with a session list, lockout after repeated failures |
| **Dashboard** | CPU, memory, disk, load, uptime |
| **Services** | System and per-user systemd units: start, stop, restart, enable, disable, with System / User switch |
| **Logs** | Live log viewer, journal browser |
| **Updates** | Check for APT updates and run update / upgrade jobs |
| **Firewall** | UFW rules, status, routing rules |
| **Users** | Create, lock, unlock, delete Linux accounts and set passwords |
| **Themes** | Dark and Light, switched from the top bar and remembered per browser |
| **Terminal** | Browser terminal (xterm.js) over SSH to this machine, password or **SSH key** |
| **File manager** | Explorer-style SFTP browser: upload, download, and a **code editor** with line numbers, colours for Python, JavaScript, HTML, CSS, Java, shell and 20 more, find and replace; as a chosen non-root account, password or **SSH key** |
| **Storage** | Disks and mounts, partitions, LVM, RAID (mdadm), LUKS encryption, iSCSI initiator and target, secure erase jobs |
| **Network** | Live activity, IP configuration, bridges, VLANs, bonds, WireGuard VPN (Quick VPN: one button, devices added by QR code, other servers join with a code; plus an advanced editor), proxies, automatic rollback of risky changes |
| **Audit trail** | Every administrative action is written to a JSON-lines audit log |

---

## 🚀 Quick start

Requirements: Ubuntu 22.04+, Debian 12+ (or a derivative), Fedora 43+, or AlmaLinux, Rocky Linux or Red Hat Enterprise Linux 9 or 10, with systemd, and internet access during install. On a small cloud server (1 to 2 GB of memory, no swap), [add swap first](docs/INSTALL.md#small-servers-add-swap-first), or the install can be killed for lack of memory.

**Ubuntu and Debian** (the newest release file; or the [APT repository](docs/INSTALL.md#21-ubuntu-and-debian), which updates with `apt upgrade`):

```bash
sudo apt update && sudo apt install -y curl
VER=$(curl -fsSLI -o /dev/null -w '%{url_effective}' https://github.com/kofas3690/AdminPanel/releases/latest); VER=${VER##*/v}
curl -fLO "https://github.com/kofas3690/AdminPanel/releases/download/v$VER/adminpanel_${VER}_all.deb"
sudo apt install ./adminpanel_${VER}_all.deb
```

**Fedora** (the signed dnf repository, which updates with `dnf upgrade`; the first time, check that dnf shows the key fingerprint below):

```bash
sudo curl -fsSL -o /etc/yum.repos.d/adminpanel.repo https://kofas3690.github.io/apt/rpm/adminpanel.repo
sudo dnf install adminpanel
```

**AlmaLinux and Rocky Linux 9 or 10:** as Fedora, after `sudo dnf install -y epel-release`.

**Red Hat Enterprise Linux 9 or 10:** as Fedora, after adding EPEL from Fedora's site (`sudo dnf install -y https://dl.fedoraproject.org/pub/epel/epel-release-latest-10.noarch.rpm`, or `-9` on RHEL 9). See [section 2.4](docs/INSTALL.md#24-red-hat-enterprise-linux).

**Then, on every system:**

```bash
sudo adminpanel-setup        # certificate, web server, administrator account, two-step verification
sudo adminpanel-selfcheck    # checks the installation
```

Then open **`https://YOUR-SERVER-IP:8443`** and sign in. The certificate is self-signed, so the browser warns the first time.

On a VPS, the safer option is an SSH tunnel instead of opening port 8443:

```bash
ssh -L 8443:127.0.0.1:8443 YOURUSER@YOUR-SERVER-IP
# then browse to https://localhost:8443
```

➡️ The complete walkthrough, with troubleshooting, is in **[docs/INSTALL.md](docs/INSTALL.md)**.

---

### Signed repositories

AdminPanel is a signed APT repository and a signed dnf repository, limited to AdminPanel only, so `sudo apt upgrade` or `sudo dnf upgrade` keeps it up to date. Every command, for every system, is in [docs/INSTALL.md, section 2](docs/INSTALL.md#2-install-the-package).

<a id="apt-signing-key"></a>**Signing key** fingerprint (APT and dnf): `824670AEDF4D6E09B9DBCA583C5046BCCA01F9F7`

## 📚 Documentation

| Document | Contents |
|---|---|
| [docs/INSTALL.md](docs/INSTALL.md) | Full installation and setup guide: requirements, install, first run, VPS access, SSH keys, upgrade, backup, uninstall, troubleshooting |
| [RELEASE_NOTES.md](RELEASE_NOTES.md) | What changed in each version, with upgrade notes |

---

## 🔒 How it stays safe

- **The web application runs as an unprivileged `adminpanel` user**, listening on `127.0.0.1:8000` only. nginx terminates HTTPS in front of it, with a rate limit on login.
- **Privileged actions go through small root helpers** (`/usr/local/sbin/adminpanel-*`) that sudo allows by exact command. Each helper re-validates its input; the panel account cannot run arbitrary commands as root (`adminpanel-selfcheck` tests this).
- **Disk changes need extra proof:** password + authenticator code ("unlock", valid for 10 minutes), typed confirmations, and a preview of the exact commands. One rule protects the system disk from every destructive action.
- **Network changes roll back automatically** unless you confirm them.
- **Terminal and File manager** use a pinned SSH host key, refuse `root`, count failed attempts, and time out when idle. An SSH key you supply is used once and never stored or logged (in the Terminal it lives for up to 30 seconds in a private RAM file).
- **Sessions** use HttpOnly, SameSite=Strict, Secure cookies, and are stored hashed.

Recommendations: keep port 8443 closed to the public internet where possible (use the SSH tunnel or allow only your own IP), keep the system updated, and keep your recovery codes offline.

---

## 🖼️ Screenshots

<!-- screenshots: made by tools/screenshots.py; keep the names in step with its list -->
| | |
|---|---|
| ![Overview](screenshots/dashboard.png) | ![History graphs on the Overview](screenshots/history.png) |
| ![Services](screenshots/systemd-units.png) | ![Containers](screenshots/containers.png) |
| ![A container's own page](screenshots/container.png) | ![Stacks (Compose)](screenshots/stacks.png) |
| ![Images](screenshots/images.png) | ![Docker disk and container logs](screenshots/docker-disk.png) |
| ![Storage](screenshots/storage-overview.png) | ![Disk health](screenshots/health.png) |
| ![Networking, activity](screenshots/network-management.png) | ![Networking, configuration](screenshots/network-configuration.png) |
| ![Quick VPN](screenshots/vpn.png) | ![Proxy](screenshots/proxy.png) |
| ![Firewall](screenshots/firewall.png) | ![Servers](screenshots/servers.png) |
| ![Another server's services](screenshots/remote-services.png) | ![Software updates](screenshots/system-updates.png) |
| ![Backups](screenshots/backups.png) | ![Copy to another server, and getting a backup back](screenshots/offsite.png) |
| ![Hardware](screenshots/hardware.png) | ![Processes](screenshots/processes.png) |
| ![Logs](screenshots/logs.png) | ![Alerts](screenshots/alerts.png) |
| ![Accounts](screenshots/users.png) | ![Security check](screenshots/security-check.png) |
| ![SSH keys](screenshots/ssh-keys.png) | ![Login history](screenshots/logins.png) |
| ![Failed login attempts](screenshots/logins-failed.png) | ![Groups](screenshots/groups.png) |
| ![File manager](screenshots/file-manager.png) | ![Terminal](screenshots/terminal.png) |

To take them again from your own test server (it asks for the password and code, and signs out at the end):
`python3 tools/screenshots.py https://SERVER:PORT --user NAME --hide-ips` (needs `pip install playwright` and `python3 -m playwright install chromium`). Look at each picture before committing it.
<!-- /screenshots -->

---

## 🔨 Building from source

```bash
git clone https://github.com/kofas3690/AdminPanel.git
cd AdminPanel
bash packaging/build.sh        # produces dist/adminpanel_<version>_all.deb
```

The version comes from `packaging/VERSION`. The build checks that every module is listed, compiles and import-checks the Python code, validates the root helpers and sudoers rules, and refuses to build if anything is missing. When you add a Python module, add it to `MODULES` in `packaging/build.sh`.

`bash packaging/rpm/build-rpm.sh` makes the `.rpm` for Fedora and the RHEL family from the same files (it needs `rpmbuild`). Releases are built by GitHub when a version tag is pushed, and the APT repository is published after approval: see [docs/RELEASING.md](docs/RELEASING.md).

`packaging/collect.sh` copies the working files and helpers from a deployed development machine into `packaging/`. `packaging/test-multipass.sh` installs the package in a clean Multipass VM.

### Running from source (development)

The package is the supported install. For development, see [docs/INSTALL.md](docs/INSTALL.md#developing-from-a-git-checkout).

---

## 📁 Project layout

```text
AdminPanel/
├── app.py                 FastAPI application, includes all routers
├── auth.py, store.py      Sign-in, TOTP, sessions (SQLite)
├── audit.py               Audit log
├── system.py, units.py, userunits.py, services.py, logs.py, journal.py, updates.py
├── firewall.py, users.py, security.py
├── storage.py, storage_admin.py, fs.py
├── network.py             Network, proxy and WireGuard (Quick VPN in static/page/vpneasy.js)
├── terminal.py, sshkeys.py
├── create_user.py, enroll_2fa.py
├── static/                HTML, CSS and JS (code editor in static/page/editor.js, xterm.js in static/vendor)
├── system/                Reference copies of the root helpers
├── packaging/             build.sh, collect.sh, debian/ scripts, files/, live/ helpers
├── docs/INSTALL.md        Full setup guide
├── RELEASE_NOTES.md
└── screenshots/
```

Installed layout: application in `/opt/adminpanel`, root helpers in `/usr/local/sbin`, sudo rules in `/etc/sudoers.d`, nginx site `adminpanel.conf`, certificate `/etc/ssl/certs/adminpanel.crt`, state in `/var/lib/adminpanel`, service `adminpanel.service`.

---

## 🗺️ Roadmap

- [ ] Backup and restore of panel settings
- [ ] Real domain and Let's Encrypt certificate option in `adminpanel-setup`
- [ ] Root-owned application code (hardening)
- [ ] Offline package with bundled Python wheels
- [ ] Automated tests and release builds with GitHub Actions

---

## 🤝 Contributing

Issues and pull requests are welcome.

```bash
git checkout -b feature/my-change
# make changes, then
bash packaging/build.sh        # must pass
git commit -am "Describe the change"
git push origin feature/my-change
```

---

## 📄 License

This project is licensed under the MIT License.
See the [LICENSE](LICENSE) file for details.

Copyright (c) 2026 Kofi Agyapong Agyemang

## 👨‍💻 Author

**Kofi Agyapong Agyemang**: [@kofas3690](https://github.com/kofas3690)
