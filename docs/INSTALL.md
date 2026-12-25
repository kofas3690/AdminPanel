# AdminPanel: installation and setup guide

This guide takes you from a fresh Ubuntu, Debian, Fedora, AlmaLinux or Rocky Linux machine to a working, signed-in panel. Version 7.9.106.

- [ Requirements](#1-requirements)
- [ Install the package](#2-install-the-package)
- [ First-run setup](#3-first-run-setup)
- [ Open the panel](#4-open-the-panel)
- [ Terminal and File manager: SSH setup](#5-terminal-and-file-manager-ssh-setup)
- [ Optional components](#6-optional-components)
- [ Day-to-day operation](#7-day-to-day-operation)
- [ Upgrading](#8-upgrading)
- [ Uninstalling](#9-uninstalling)
- [ Troubleshooting](#10-troubleshooting)
- [Developing from a git checkout](#developing-from-a-git-checkout)

---

## 1. Requirements

| | |
|---|---|
| **OS** | Ubuntu 22.04+, Debian 12+ (or a derivative), Fedora 43+, AlmaLinux, Rocky Linux or Red Hat Enterprise Linux 9 or 10, with **systemd**. Developed on Ubuntu; tested on Ubuntu 24.04, Fedora 45, AlmaLinux 9 and RHEL 10 |
| **Python** | 3.10 or newer (the installer checks; on AlmaLinux and Rocky Linux 9, dnf adds `python3.11`) |
| **Access** | A user with `sudo` |
| **Internet** | Needed during install (Python packages are downloaded from PyPI) |
| **Architecture** | Any (the package is `all`) |
| **Memory** | 1 GB is enough to run the panel. With 2 GB or less and no swap, add a swap file **before** installing: dnf, and sometimes apt, can run out of memory and be killed (see [Small servers](#small-servers-add-swap-first)) |

Installed automatically as dependencies (the programs the pages call; on Fedora, AlmaLinux and Rocky Linux the .rpm lists the same programs under their own names): `python3-venv`, `nginx`, `openssl`, `sudo`, `curl`, `iproute2`, `util-linux`, `systemd`, `openssh-client`, `openssh-server`, `passwd`, `procps`, `kmod`, `apt`, `dpkg`, `tar`, `e2fsprogs`, `iputils-ping`, `iputils-tracepath`, `bind9-dnsutils`, `cron`, `ufw`, `fail2ban`, `smartmontools`, `unattended-upgrades`.

Recommended (installed with the package unless you disable recommends): `certbot`, `python3-certbot-nginx`, `cifs-utils`, `nfs-common`, `parted`, `lvm2`, `xfsprogs`, `mdadm`, `cryptsetup`, `open-iscsi`, `wireguard-tools`, `multipath-tools`, `targetcli-fb`, `dmidecode`. Without one of these, only the matching page is limited.

Suggested (not installed automatically, because they are large or change the server): `docker.io` and `docker-compose-v2` for the Docker pages, `mariadb-client` and `postgresql-client` for the Databases page, `squid` for the proxy cache and `msmtp-mta` for e-mail alerts. `sudo adminpanel-selfcheck` lists every program that is missing and the command that installs it.

> ⚠️ Install only on machines you control. The panel can repartition disks, change networking and manage accounts. Try it in a VM first.

## 2. Install the package

Pick your system below. Every way ends the same: run the first-run setup (section 3), then the self-check.

There are two ways for each system:

- **A. The repository (recommended).** Signed, limited to AdminPanel, and new versions come with your system's own updates (`apt upgrade` or `dnf upgrade`).
- **B. One release file.** For a quick try, or a machine that cannot reach the repository. Updates are then by hand.

The commands can be pasted as they are. In B, the first two lines find the newest release on GitHub; to install a particular version instead, set it yourself, for example `VER=7.9.6`.

### Small servers: add swap first

On a cloud server with 1 GB of memory or less (a small Lightsail, EC2 or DigitalOcean plan, for example), dnf loads the full package lists into memory and the kernel can stop it: the install ends with just `Killed`. Check first:

```bash
free -h
```

If the `Swap:` line says `0B`, add a 1 GB swap file, kept after a restart:

```bash
sudo dd if=/dev/zero of=/swapfile bs=1M count=1024
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap defaults 0 0' | sudo tee -a /etc/fstab
```

On Fedora with Btrfs (its default), use `sudo btrfs filesystem mkswapfile --size 1g /swapfile` instead of the first three lines. (Fedora usually has swap already, in memory, so `free -h` shows some.) Once the panel is installed, `sudo adminpanel-setup swap` does all of this for you, and the setup offers it on a small server with no swap.

### 2.1 Ubuntu and Debian

Ubuntu 22.04 or newer, Debian 12 or newer, or a distribution based on them.

**A. From the APT repository**

```bash
# A minimal Debian or Ubuntu has no curl or gpg yet
sudo apt update && sudo apt install -y curl gnupg ca-certificates

# The signing key. The fingerprint shown must be 824670AEDF4D6E09B9DBCA583C5046BCCA01F9F7: if it is not, stop here.
curl -fsSL https://kofas3690.github.io/apt/key.asc | sudo gpg --dearmor -o /usr/share/keyrings/adminpanel.gpg
gpg --show-keys /usr/share/keyrings/adminpanel.gpg

# The repository, trusted with this key only
echo "deb [signed-by=/usr/share/keyrings/adminpanel.gpg] https://kofas3690.github.io/apt stable main" | sudo tee /etc/apt/sources.list.d/adminpanel.list

# Only AdminPanel may come from it, never a package that shares a system package's name
sudo tee /etc/apt/preferences.d/adminpanel >/dev/null <<'EOF'
Package: *
Pin: origin kofas3690.github.io
Pin-Priority: 1

Package: adminpanel
Pin: origin kofas3690.github.io
Pin-Priority: 500
EOF

sudo apt update && sudo apt install -y adminpanel
apt policy adminpanel        # shows that it came from kofas3690.github.io
```

To remove the repository later: `sudo rm /etc/apt/sources.list.d/adminpanel.list /etc/apt/preferences.d/adminpanel /usr/share/keyrings/adminpanel.gpg`.

**B. One release file**

```bash
sudo apt update && sudo apt install -y curl
VER=$(curl -fsSLI -o /dev/null -w '%{url_effective}' https://github.com/kofas3690/AdminPanel/releases/latest); VER=${VER##*/v}
curl -fLO "https://github.com/kofas3690/AdminPanel/releases/download/v$VER/adminpanel_${VER}_all.deb"
sudo apt install ./adminpanel_${VER}_all.deb
```

Use `apt install ./file` (not `dpkg -i`): it installs the programs the panel needs as well. apt may note that the download is "performed unsandboxed as root"; that is harmless for a file in your own folder. The current version is `adminpanel_7.9.106_all.deb`.

### 2.2 Fedora

Fedora 43 or newer: Server, Cloud or Workstation.

**A. From the dnf repository**

```bash
sudo curl -fsSL -o /etc/yum.repos.d/adminpanel.repo https://kofas3690.github.io/apt/rpm/adminpanel.repo
sudo dnf install adminpanel
```

The first time, dnf shows the signing key's fingerprint and asks whether to import it. Answer yes only if it is `824670AEDF4D6E09B9DBCA583C5046BCCA01F9F7`. The repository offers only AdminPanel (`includepkgs=adminpanel`), and both the package and its index are signed. To remove it later: `sudo rm /etc/yum.repos.d/adminpanel.repo`.

**B. One release file**

```bash
VER=$(curl -fsSLI -o /dev/null -w '%{url_effective}' https://github.com/kofas3690/AdminPanel/releases/latest); VER=${VER##*/v}
curl -fLO "https://github.com/kofas3690/AdminPanel/releases/download/v$VER/adminpanel-${VER}-1.noarch.rpm"
sudo dnf install ./adminpanel-${VER}-1.noarch.rpm
```

On Fedora:

- **SELinux** stays on. Setup lets the web server reach the panel (`httpd_can_network_connect`), makes the panel's port a web port, and the Websites page tells you when a site's folder or port needs a label.
- **The firewall** is firewalld. When it is running, setup opens the panel's port in it and says how to close it again.
- **The Network page** changes interfaces as NetworkManager connections named `adminpanel-NAME`; your own connections are left as they are.
- **The VPN** needs systemd-networkd running beside NetworkManager. dnf installs it with the panel; start it once: `sudo systemctl enable --now systemd-networkd`.
- **dnf also installs** Fedora's logo (for the sign-in page), firewalld and the other optional programs the panel recommends.

### 2.3 AlmaLinux and Rocky Linux

Version 9 or 10. First add EPEL, where some optional programs live (systemd-networkd for the VPN, fail2ban, certbot):

```bash
sudo dnf install -y epel-release
```

Then install exactly as on Fedora, with **A** (the dnf repository) or **B** (one release file) from section 2.2. Everything in the Fedora notes applies here too.

On version 9, `python3` is Python 3.9, which is too old for the panel. dnf installs `python3.11` beside it by itself, and the panel uses that (since 7.9.3). Do not point `python3` at a newer Python: the system's own tools (dnf, semanage, firewalld) are built for 3.9.

### 2.4 Red Hat Enterprise Linux

Version 9 or 10, for example on AWS. RHEL has no `epel-release` package of its own: add EPEL from Fedora's site, with the number that matches your RHEL (check with `grep VERSION_ID /etc/os-release`):

```bash
# RHEL 10
sudo dnf install -y https://dl.fedoraproject.org/pub/epel/epel-release-latest-10.noarch.rpm
# RHEL 9
sudo dnf install -y https://dl.fedoraproject.org/pub/epel/epel-release-latest-9.noarch.rpm
```

Then install exactly as on Fedora, with **A** or **B** from section 2.2. On RHEL 9 dnf adds `python3.11`, as on AlmaLinux 9.

Notes for RHEL:

- **"This system is not registered with an entitlement server"**: on AWS's and other clouds' pay-as-you-go RHEL images, updates come from the cloud's own Red Hat mirrors, so this message is harmless and the install works. On a machine of your own, register it first (`sudo rhc connect` or `sudo subscription-manager register`).
- **EPEL says to enable CRB** ("CodeReady Builder"). The panel does not need it. Enable it only if dnf says a package needs something it cannot find: `sudo /usr/bin/crb enable`.
- **firewalld is off on AWS's images.** There the cloud's security group is the firewall: allow the panel's port there (TCP 8443, source: your own address). To also filter on the server, turn firewalld on and keep SSH open: `sudo systemctl enable --now firewalld && sudo firewall-cmd --permanent --add-service=ssh --add-port=8443/tcp && sudo firewall-cmd --reload`.
- **The logo**: the package recommends `redhat-logos`, which AWS's image lacks; dnf installs it with the panel (since 7.9.10).
- **Containers:** RHEL ships Podman, not Docker. Since 7.9.11 the Containers page works with Podman (list, start, stop, logs, details, starting new containers), and offers to install it; since 7.9.12 the Images, Volumes and Networks pages do too, and since 7.9.14 Stacks, with Docker Compose's own program (`docker-compose-plugin` from Docker's repository, only that one package) talking to Podman's socket. The Docker cleanup page still needs Docker. For those, the pages show the commands that add Docker's own repository; AlmaLinux and Rocky Linux use Docker's CentOS repository the same way.
- **A proxy:** some cloud guides tell you to `export http_proxy=http://hostname:port`. Copied as it is, that breaks every `curl` ("Unsupported proxy syntax"). If you have no proxy, undo it with `unset http_proxy https_proxy`.

### What the installer does

On every system it creates the `adminpanel` service account, a Python environment in `/opt/adminpanel/.venv`, the sudo rules and root helpers, and starts `adminpanel.service`. It ends with:

```
adminpanel: installed. Next step:  sudo adminpanel-setup
```

If the Python packages fail to install, read `/var/log/adminpanel-pip.log`. The usual cause is no internet access from the server.

On a remote server without direct internet access, download the file on your computer and copy it over first, for example `scp adminpanel_7.9.106_all.deb YOURUSER@SERVER:/tmp/`, then install it from `/tmp` as in B.

## 3. First-run setup

```bash
sudo adminpanel-setup
```

It runs these steps in order and is safe to re-run:

| Step | What it does |
|---|---|
| **ssh** | Pins this machine's SSH host key so the Terminal and File manager can trust it |
| **ssh-local** | Allows **password** sign-in over SSH from this machine only (needed on cloud images that disable passwords). Skipped when already allowed |
| **tls** | Creates a self-signed certificate (valid for this machine's addresses) and the nginx site on port **8443** |
| **user** | Creates the panel administrator. The password needs **at least 8 characters and one symbol** (longer is safer). Setup tells you the rule and asks again if it is too short |
| **2fa** | Shows a QR code. Scan it with an authenticator app, then type the 6-digit code. It also prints **recovery codes**: store them offline |

You can run a single step:

```bash
sudo adminpanel-setup tls --port 9443   # use another port
sudo adminpanel-setup tls --regen       # new certificate
sudo adminpanel-setup user              # add or reset an administrator
sudo adminpanel-setup 2fa               # redo two-step verification
sudo adminpanel-setup ssh               # re-pin the SSH host key
sudo adminpanel-setup ssh-local         # password sign-in over SSH from this machine only
```

Then verify:

```bash
sudo adminpanel-selfcheck
```

You want no `FAIL` lines. `WARN` lines name optional parts that are not set up (for example, a missing firewall tool).

## 4. Open the panel

The panel listens on **TCP 8443** (or the port you chose; `cat /var/lib/adminpanel/port`). The application itself is only on `127.0.0.1:8000`.

### Option A: direct HTTPS

1. Allow the port in your **provider's firewall** (VPS dashboard), preferably only from your own IP (`curl -4 ifconfig.me` on your PC shows it).
2. If `sudo ufw status` says `active`:
   ```bash
   sudo ufw allow from YOUR.PC.IP to any port 8443 proto tcp
   ```
   If it says `inactive`, leave it. If you enable it later, run `sudo ufw allow OpenSSH` first.
3. Browse to `https://SERVER-IP:8443`.

The certificate is self-signed, so the browser warns the first time. The connection is still encrypted.

### Option B: SSH tunnel (recommended for a VPS)

No firewall change, nothing exposed:

```bash
ssh -L 8443:127.0.0.1:8443 YOURUSER@SERVER-IP
```

Keep that window open and browse to `https://localhost:8443`. The certificate covers `localhost`.

### Signing in

Enter the administrator name and password, then the current 6-digit code from your authenticator app (or a recovery code, each usable once).

## 5. Terminal and File manager: SSH setup

These two pages sign in to a **Linux account on the same machine** over SSH, as that account (never `root`). You need:

1. **An SSH server running:** `sudo apt install openssh-server`, then `sudo adminpanel-setup ssh`.
2. **A way to sign in:** a password or an SSH key.

### Password

The account needs a password: `sudo passwd YOURUSER`. On cloud images that disable SSH passwords, run `sudo adminpanel-setup ssh-local`. It allows passwords only for connections coming from the machine itself.

### SSH key (recommended on a VPS)

On the Terminal or File manager page, choose **Sign in with: SSH key**. You can:

- **Generate a key pair** in the page (Ed25519, optional passphrase). It shows the private key once (save it) and a command to run **as the account you will sign in to**, which authorizes the key:
  ```
  from="127.0.0.1,::1",no-agent-forwarding,no-X11-forwarding,no-port-forwarding ssh-ed25519 AAAA... admin-panel
  ```
  The `from=` restriction means the key only works from the server itself, so a stolen copy is useless elsewhere.
- **Or use your own key:** pick the private key file or paste it. OpenSSH and PEM formats work (Ed25519, RSA, ECDSA). PuTTY `.ppk` files must be converted first (PuTTYgen: Conversions, Export OpenSSH key). Hardware keys (`sk-`) and DSA are not supported.

The panel never installs keys for you: authorizing the key is done by you, as that account. The key is used once and never stored or logged. In the Terminal it exists for up to 30 seconds as a private file in RAM (readable only by the panel account) so that ssh can read it. A key with a passphrase: in the File manager you type the passphrase in the form; in the Terminal, `ssh` asks for it in the terminal.

**Quick test from your PC** that the restriction works: `ssh -i panel_key YOURUSER@SERVER` must fail with `Permission denied (publickey)`.

### If a key is refused: `Permission denied (publickey,password)`

That line comes from the server's SSH, not from the panel: the account (`NAME@127.0.0.1`) did not accept what was offered. With no `Password:` prompt before it, a **key** was tried and not accepted. Find out why on the server:

```
sudo journalctl -u ssh -n 30 --no-pager
```

| Its last lines say | Meaning and fix |
|---|---|
| `Failed password for NAME` | Password sign-in, wrong password. It is the account's **Linux** password, not the panel's. An account made with a key only has none: `sudo passwd NAME` |
| `Connection closed by authenticating user NAME ... [preauth]` | The key is not one that account accepts. Its public half must be in `/home/NAME/.ssh/authorized_keys` (the SSH keys page adds it; a key for another account, such as Lightsail's `admin`, does not work for `NAME`) |
| `Authentication refused: bad ownership or modes` | The key is right, but the home folder, `~/.ssh` or `authorized_keys` is open to others. SSH keys page, **Fix permissions** (6.91.0), or: `chmod 750 ~ ; chmod 700 ~/.ssh ; chmod 600 ~/.ssh/authorized_keys ; chown -R NAME:NAME ~/.ssh` |

### Guides that tell you to change SSH: what to keep and what to undo

Guides for "web SSH terminals" often tell you to make an RSA key on the server, loosen folders and turn old signatures back on. With this panel:

- **Do not turn SHA-1 back on.** A line such as `PubkeyAcceptedAlgorithms +ssh-rsa` (often in `/etc/ssh/sshd_config.d/99-allow-rsa.conf`) lets every SSH sign-in to the server use old SHA-1 RSA signatures, from anywhere. The panel does not need it: its Terminal uses the server's own `ssh` program, which signs RSA keys with SHA-2 (tested with a 4096-bit PEM key on OpenSSH 9.6). Remove it: `sudo rm /etc/ssh/sshd_config.d/99-allow-rsa.conf ; sudo systemctl reload ssh`, then `sudo sshd -T | grep -i pubkeyacceptedalgorithms` must not list `ssh-rsa`. Or, since 6.91.0, **SSH server page, Turn SHA-1 off**, which overrides such a file without editing it. Open the Terminal with your key again afterwards: it still connects.
- **Do not make your home folder readable by everyone** (`chmod 755 ~`). SSH only needs it not to be *writable* by others; `750` (Ubuntu's own default) is enough: `chmod 750 ~`.
- **Fine to keep:** a 4096-bit RSA key in PEM format (the panel reads PEM and OpenSSH keys: Ed25519, RSA, ECDSA); `chmod 700 ~/.ssh` and `chmod 600 ~/.ssh/authorized_keys`.
- **Do not leave the private key on the server.** A key made on the server and copied to your PC must then be deleted from the server (`rm ~/.ssh/id_rsa.pem ~/.ssh/id_rsa.pem.pub`, keeping `authorized_keys`). Without a passphrase, anyone who gets that file signs in as you from anywhere. Since 6.91.0 the SSH keys page finds such a file and deletes it with **Delete it from this server**.
- **Better, for a key used only by the panel:** **Generate a key pair for the panel** on the Terminal or File manager page (above). It makes an Ed25519 key with an optional passphrase (recommended), shows the private half once and keeps nothing, and its `authorized_keys` line carries `from="127.0.0.1,::1"`, so a leaked copy does not work from the internet. A key you also use from your own PC can stay as it is; since 6.91.0 the SSH keys page shows where each key works from, and **Only from this server** limits one that only the panel uses.
- **Check it all at once:** Users, **Security check** (6.91.0): *Old SHA-1 RSA signatures* and *SSH keys and home folders* say what is still open, with a link to the fix.

## 6. Optional components

| Want | Install |
|---|---|
| Firewall page | `sudo apt install ufw` (and allow SSH before enabling) |
| Storage: partitions, LVM, RAID, encryption | `sudo apt install parted lvm2 mdadm cryptsetup xfsprogs` |
| iSCSI initiator / multipath | `sudo apt install open-iscsi multipath-tools` |
| iSCSI **target** | `sudo apt install targetcli-fb` |
| WireGuard VPN | `sudo apt install wireguard-tools` |
| Proxy cache | `sudo apt install squid` |

Refresh the page afterwards. `sudo adminpanel-selfcheck` shows what is detected.

## 7. Day-to-day operation

```bash
systemctl status adminpanel nginx        # service state
sudo journalctl -u adminpanel -n 50      # application log
sudo tail -n 20 /opt/adminpanel/audit.log   # audit trail (JSON lines)
sudo systemctl restart adminpanel        # logs everyone out
```

| Path | Purpose |
|---|---|
| `/opt/adminpanel` | Application and Python environment (owned by root; the panel cannot change them) |
| `/opt/adminpanel/data` | `users.json`, `panel.db`, `audit.log`: the only place the panel account can write |
| `/var/lib/adminpanel` | Chosen port, WireGuard keys, RAID/VPN/disk-job data |
| `/usr/local/sbin/adminpanel-*` | Root helpers (root-owned) |
| `/etc/sudoers.d/adminpanel*` | The sudo rules (one per helper) |
| `/etc/nginx/sites-available/adminpanel.conf` | Web server site |
| `/etc/ssl/certs/adminpanel.crt`, `/etc/ssl/private/adminpanel.key` | TLS certificate |

**Back up** `/opt/adminpanel/users.json` (accounts and 2FA secrets) and `/opt/adminpanel/panel.db` (sessions). Keep them private (mode 600).

**Locked out or lost your authenticator:** use a recovery code. If you have none, a server administrator can reset on the machine: `sudo adminpanel-setup user` then `sudo adminpanel-setup 2fa`.

## 8. Upgrading

The panel tells you when a newer version is out (6.51.0): a line on the Overview, the details and the exact command under **Software updates, AdminPanel itself**, and one alert that phones see too. It asks apt (no network) and GitHub's latest release; an administrator can switch the GitHub part off there. It never updates itself.

From a repository, update as you update the rest of the system, then check:

```bash
sudo apt update && sudo apt upgrade          # Ubuntu and Debian
sudo dnf upgrade --refresh                   # Fedora, AlmaLinux and Rocky Linux
sudo adminpanel-selfcheck
```

Or press **Upgrade all** on the Software updates page. From a release file, download the new one as in section 2 (B), then:

```bash
sudo apt install ./adminpanel_${VER}_all.deb             # Ubuntu and Debian
sudo dnf upgrade ./adminpanel-${VER}-1.noarch.rpm        # Fedora, AlmaLinux and Rocky Linux
sudo adminpanel-selfcheck
```

Your administrator account, certificate, port and settings are kept. The service restarts, so users sign in again.

## 9. Uninstalling

```bash
sudo apt remove adminpanel     # Ubuntu and Debian: keeps your data and settings
sudo apt purge adminpanel      # Ubuntu and Debian: deletes /opt/adminpanel, the certificate, the service account
sudo dnf remove adminpanel     # Fedora, AlmaLinux and Rocky Linux: keeps your data, certificate and account, and says how to remove them too
```

Purging leaves settings the panel made for the machine: network files `/etc/systemd/network/05-ap-*`, lines marked `adminpanel` in `/etc/fstab` and `/etc/crypttab`, and RAID, VPN and disk-job data in `/var/lib/adminpanel`. Remove them by hand if you want them gone.

## 10. Troubleshooting

| Symptom | Check / fix |
|---|---|
| Page does not load from outside | `curl -k https://127.0.0.1:8443/login.html` on the server. If that gives HTML, the panel is fine: open the port in the provider firewall and `ufw`, or use the SSH tunnel |
| Nothing listens on 8443 | Setup has not run, or you chose another port: `cat /var/lib/adminpanel/port`. Run `sudo adminpanel-setup tls` |
| `502 Bad Gateway` | The application is down: `sudo journalctl -u adminpanel -n 30` |
| `adminpanel-selfcheck` shows FAIL | The line names the part. Re-run `sudo adminpanel-setup` for setup problems |
| "Port 8443 is already used" | `sudo adminpanel-setup tls --port 9443` |
| Install fails installing Python packages | The server needs internet; see `/var/log/adminpanel-pip.log`. On unusual CPUs install `build-essential python3-dev libffi-dev` |
| "Python 3.10 or newer is required" | Use Ubuntu 22.04+ or Debian 12+ |
| The install or an update stops with just `Killed` | The server ran out of memory. Add swap (see [Small servers](#small-servers-add-swap-first)), or once the panel is installed: `sudo adminpanel-setup swap`. Then run the install again |
| 2FA code is always wrong | The server clock is off: `timedatectl`, enable NTP (`sudo timedatectl set-ntp true`) |
| Login says too many attempts (429) | Wait a minute; login is rate limited |
| Terminal/File manager: "host key" or cannot connect | `sudo apt install openssh-server`, `sudo adminpanel-setup ssh` |
| Terminal/File manager: wrong user or password | Account needs a password (`sudo passwd NAME`) and `sudo adminpanel-setup ssh-local` on cloud images, or use an SSH key |
| File manager download: "File wasn't available on site" or a download manager says "SSL HandShake Error" | Update to 6.47.1 or newer. On a server running an older version, turn off the download manager's browser extension for the panel's address |
| SSH key: "did not accept that key" | The key is not authorized for that account. Add the public key line to that account's `~/.ssh/authorized_keys` |
| Terminal: `Permission denied (publickey,password)` and `[connection closed]` | The server's SSH refused the key or password: see *If a key is refused* in section 5 (`sudo journalctl -u ssh -n 30 --no-pager` says which) |
| Terminal works only after a guide's `+ssh-rsa` change | It does not need it: remove that file and check again (section 5, *Guides that tell you to change SSH*). Security check flags it |
| SSH key: "does not look like a private key" | Use the private file (not `.pub`), whole file from `-----BEGIN` to `-----END`. Convert `.ppk` files |
| Services / Logs pages empty | `sudo adminpanel-selfcheck`; the panel account must read the journal (group `systemd-journal`) |
| Network change cut me off | It rolls back by itself after the timeout if not confirmed. Wait, or use the provider's console |

Still stuck? Open an issue with the output of `sudo adminpanel-selfcheck` and `sudo journalctl -u adminpanel -n 50 --no-pager` (remove anything private).

---

## Publishing to the APT repository (maintainers)

Since 7.2.1, GitHub builds every release and publishes the APT repository after you approve it, signed with a subkey: see [RELEASING.md](RELEASING.md) for the one-time setup and for releasing from any machine. What follows is the way it is done by hand on one machine (`tools/release.sh --local`).

The repository is a separate GitHub repository (`kofas3690/apt`) served by GitHub Pages. `tools/apt-publish.sh` adds a release, rebuilds the index and signs it; you commit and push. The signing key is the one named by your `git config user.email` (or `--key`).

One time, on the build machine:
```bash
sudo apt install apt-utils gnupg
export GPG_TTY=$(tty) && gpg --quick-gen-key "AdminPanel APT <$(git config user.email)>" rsa4096 sign 5y
gpg --export-secret-keys --armor "$(git config user.email)" > /media/USB/adminpanel-apt-PRIVATE.asc   # keep it offline, never in a repository
cd ~ && gh repo create kofas3690/apt --public --clone
tools/apt-publish.sh --check          # shows the fingerprint: put it in README.md under "APT signing key"
```
Each release, after `gh release create`, one command (6.50.0) publishes, commits, pushes and waits until GitHub Pages serves it:
```bash
tools/apt-publish.sh --push dist/adminpanel_<version>_all.deb
```
It first checks that `~/apt` has no changes of its own and brings it up to date (`git pull --ff-only`), commits as your git user from the AdminPanel folder, and works out the address from the GitHub remote (`--url` to give another). If Pages is slow it says so after 5 minutes (`--wait` to change that); the push itself is done. Without `--push` it only prints the commands.
The first time, switch GitHub Pages on: `gh api -X POST repos/kofas3690/apt/pages -f 'source[branch]=main' -f 'source[path]=/'`.

The script refuses to publish a private key (in either folder), any package other than AdminPanel, and a version that is already published with different contents. `--valid-days 35` makes the signed index expire, so nobody can keep serving an old one to hide a fix; then run `tools/apt-publish.sh --resign --valid-days 35` and push at least monthly. Before the key expires (5 years), extend it: `gpg --quick-set-expire <fingerprint> 5y`, then `--resign` and push.

## Developing from a git checkout

The supported install is the package. For development on a test machine:

```bash
git clone https://github.com/kofas3690/AdminPanel.git ~/adminpanel
cd ~/adminpanel
# Install the package once for the user, sudo rules and helpers, then deploy your working copy over it:
./deploy.sh        # rsyncs ~/adminpanel to /opt/adminpanel, restarts when .py files changed
```

`deploy.sh` expects the checkout at `~/adminpanel` and an installed package. Always run the application as the `adminpanel` user (through systemd), not as your own user, or file permissions break. After adding a Python module, add it to `MODULES` in `packaging/build.sh`.
