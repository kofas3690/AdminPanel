**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

This release fixes what a full test round on Fedora 45 (SELinux enforcing, dnf 5, NetworkManager 1.58) found in 7.3.0 to 7.9.0. The firewall, automatic updates, security check, proxy and updating AdminPanel itself all passed. The fixes are below, the most serious first.

### Fixed: the Network page's automatic revert on Fedora
If you changed the address of an interface the panel already manages and did not press **Keep**, the timeout put the old settings back in the file but not on the interface: it kept the new address. That is exactly the case the timer is for (you change the address you reach the panel through and lose contact), so on a real server it could lock you out.

NetworkManager keeps running a connection's settings until that connection is activated again. The revert now activates again every connection whose settings the change had altered, not only those that switched to a different connection. A connection the change did not touch is left running. The rollback also now says in the journal what it did (`journalctl -u adminpanel-net-rollback`).

### Fixed: the VPN on Fedora with SELinux
Quick VPN could not be turned on at all with SELinux enforcing (Fedora's default). SELinux did not let systemd-networkd read the VPN's keys in `/var/lib/adminpanel/wg`. The page said instead "is the WireGuard kernel module available?", which was wrong.

- **The keys** now carry the SELinux label of systemd-networkd's own key files. The network helper sets it each time it uses them, and the .rpm adds a lasting rule, so a relabel keeps it.
- **The error** now gives systemd-networkd's own reason when it has one, instead of guessing at the kernel module.

### Fixed: Websites and SELinux
- **The port.** SELinux also decides which ports nginx may listen on. A site on port 8081, say, could not start, and the page said nothing about it. Each site's ports are now checked too, and the note gives the command that allows the port (`sudo semanage port -a -t http_port_t -p tcp 8081`).
- **The note no longer disappears too early.** After its own two commands the site folder was fine, so the note went away while the site still could not start because of its port. It now stays until both are right.
- **Reload tells you when nginx could not use the new settings.** On a reload nginx keeps its old settings if the new ones fail, and only says so in its error log, so the page reported success. The page now reads what nginx wrote and shows the error, for example `bind() to 0.0.0.0:8081 failed (13: Permission denied)`. This applies on Debian and Ubuntu too.

### Fixed: Software updates and Packages on Fedora
- **"Restart required" after updates.** After each job the panel asks dnf whether a restart is needed. The first time, dnf 5 downloaded about 80 MB of package lists for that question and took more than two minutes. So every job on a new machine waited two minutes, said "could not tell (dnf needs-restarting is missing)", and missed a restart a glibc or systemd update needs. dnf is now asked with every repository switched off, so it downloads nothing. If dnf cannot answer, the panel checks the same thing with rpm: whether a core package (kernel, glibc, systemd, and so on) was installed after the machine started. The automatic security updates use the same check.
- **"Package lists are N minutes old"** now resets when you press Check for updates, even when nothing new was found.
- **Removing a package dnf protects** (sudo, for example) gave only "Failed to resolve the transaction:". It now gives dnf's reason.
- **The size of an install or removal** is shown again before you start it.
- **The busy box** quotes dnf's question ("Is this ok [y/N]:") instead of apt's, and no longer lists the panel's own read-only look at the package lists.

### Smaller fixes
- **Free space on btrfs** (Fedora's default): the "freed" figure was read before the file system had caught up, so it could show almost nothing. It is now read once the figure settles.
- **Setup's SSH step** printed "unknown; unknown" with OpenSSH 10.6, which writes its settings with capital letters. The setting itself already worked.
- **Updating or downgrading the .rpm** no longer says "Next step: sudo adminpanel-setup", as if on a first install.
- **The self-check** gives only `sudo systemctl enable --now systemd-networkd` when systemd-networkd is installed but off, as on Fedora.
- **The proxy page's Test** checks Fedora's servers on Fedora instead of Ubuntu's.

### Fixed: install hints name Fedora's packages
On Fedora, AlmaLinux and Rocky Linux, pages still told you to install Debian's packages. The Containers page said "Install the package docker.io", which does not exist there, and searching for it found nothing.

- **The hints:** every page that tells you to install something now names the package and command this machine uses. On Fedora, Docker is `moby-engine` and Compose is `docker-compose`; iSCSI, multipath, NFS and mail have their Fedora names too, all with `sudo dnf install -y`. This covers the Containers, Compose, Images, Volumes, Docker networks, Storage, Disk health, Backups and VPN pages, and the server's own messages.
- **Searching:** on the Packages page, a Debian name such as `docker.io` now finds Fedora's package, with a line saying "On this system docker.io is called moby-engine".

### Fixed: two self-check lines on a Fedora desktop
- **"dnf is busy: packagekitd ... Automatic updates are running"** appeared all the time on Fedora Workstation and KDE, because PackageKit's daemon (behind GNOME Software and Discover) keeps running. It now counts only while it holds the rpm database's lock, that is, while it really changes packages. The Software updates page's busy box follows the same rule.
- **"changing them from the panel comes to Fedora in 7.6.0"** is gone. Since 7.9.0 the Network page changes interfaces through NetworkManager, and the self-check's NetworkManager line says so.

On Debian and Ubuntu nothing changes.

### Under the hood
- `osfamily.FEDORA_NAMES` holds the names that differ. `osfamily.install_hint()` gives the server's messages the right command.
- `theme.js`, the first script on every page, now carries the family and those names for a signed-in browser, so `apPkg()` and `apInstall()` work before any page's own script runs.
- `adminpanel-net`: `nm_restore()` activates again the connections whose keyfiles the change altered; `label_keys()` (`chcon -t etc_t`) and `networkd_reason()`.
- `adminpanel-nginx`: `port_labels()` / `port_note()` read `semanage port -l`; `reload_errors()` reads nginx's error log after a reload.
- `dnfquery.py`: `mark_reboot()` runs `dnf needs-restarting -r` with `--disablerepo=*`, then falls back on `rpm_needs_restart()`.
- The .rpm's `%post` adds the SELinux rule `semanage fcontext -a -t etc_t '/var/lib/adminpanel/wg(/.*)?'`.
- New test: `tests/test_package_names.py`. Each fix above has a test of its own in the Fedora tests, built from what Fedora 45 actually printed.
