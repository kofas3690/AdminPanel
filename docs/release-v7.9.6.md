**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.6_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

7.3.0 to 7.9.5 were mostly about Fedora, but many of them changed code that Ubuntu and Debian use too. This release comes from re-testing those changes on a minimal Ubuntu 24.04 without IPv6. Setup, the self-check, the install hints, Software updates and the busy box, Packages, Free space, Websites and its new reload check, the VPN's clean-up after a failed try, the proxy page, automatic updates, the firewall and the Terminal's new copy and paste (in a real Chromium) all work. It found four things to fix.

### Fixed: setup on a server without IPv6
Some servers have IPv6 switched off. There, nginx cannot start while any site listens on an IPv6 address, and Ubuntu's own `default` site does (`listen [::]:80`). Setup stopped with only nginx's "Address family not supported by protocol". The panel's own site already leaves IPv6 out on such servers; setup now also names the file that listens on `[::]`, and says to remove those lines (or that site) and run setup again.

### Fixed: "Package lists refreshed: unknown" on Debian
The Software updates page reads how old the package lists are from a file that Ubuntu's `update-notifier-common` keeps. Debian, and minimal Ubuntu images, do not have that package, so the age was always unknown. The .deb now adds its own small apt hook (`/etc/apt/apt.conf.d/15adminpanel-update-stamp`), which notes each successful `apt update`, by the panel or by hand. The page uses the newer of the two.

### Fixed: the size of an install or removal on Ubuntu and Debian
Packages shows what an install or removal will do before you start it. On Ubuntu and Debian the size line was always empty, because apt's simulation never prints it. The panel now also asks apt for its summary and stops it before it changes anything.

### Fixed: the VPN's error names the real cause more often
When systemd-networkd cannot make the VPN, the error quotes its reason (7.9.1). It now also recognises "netdev could not be created", and still says to check the WireGuard kernel module when the reason is "Operation not supported".

### Under the hood
- `packaging/files/usr/sbin/adminpanel-setup`: the IPv6 hint when `nginx -t` fails.
- `packaging/files/etc/apt/apt.conf.d/15adminpanel-update-stamp` (a conffile; not in the .rpm); `updates.py` reads `STAMPS`.
- `packages.py`: the apt plan's size from `apt-get --assume-no` (no lock, nothing changed).
- `adminpanel-net`: `networkd_reason()` matches "could not".
- New test: `tests/test_debian_regress.py`.
