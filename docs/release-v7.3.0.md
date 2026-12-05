**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.3.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf upgrade ./adminpanel-7.3.0-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: software updates
Second step of Fedora support. These pages now work there, with dnf, and are no longer hidden:
- **Software updates:**
  - **Check for updates** refreshes dnf's package lists (`dnf makecache --refresh`);
  - the list shows each package's installed and new version, its repository, and whether a security advisory covers it (`dnf updateinfo`);
  - **Upgrade all** runs `dnf -y upgrade`.
  - It is the same job as on Debian: it keeps running when the panel restarts, and its output and progress are shown as before.
- **Packages:**
  - **Search** finds packages by name and summary.
  - **Install** and **Remove** first show dnf's own dry run: what the change would bring in and what it would take away.
  - The same safety rules as on Debian apply. Installing something that would remove or downgrade other packages is not started. Removing something that this machine needs is refused, also when it would only go as a side effect: sudo, SSH, nginx, systemd, dnf, rpm, the kernel, the boot loader, SELinux's policy, NetworkManager, firewalld, the release package, and the panel itself. These show as locked in the installed list.
- **Restart required:** after the panel installs, removes or upgrades packages, it asks `dnf needs-restarting -r`, and the Dashboard, the Software updates page, the alerts and the phone say when a restart is needed. A newer kernel installed by hand counts too.
- **Busy:** when dnf, dnf-automatic or PackageKit is changing packages, the Software updates page and the self-check say which program it is, in which terminal, and what to do, as they do for apt.
- **Scheduled reboot** is shown.
- **Updates from another panel:** `sudo adminpanel-setup remote-updates on` works here too, so a central panel's Servers page can refresh the package lists and install the updates on a Fedora machine.

Free space comes in 7.3.1, then the firewall in 7.4.0.

On Debian and Ubuntu nothing changes.

### Under the hood
- New `dnfquery.py` answers the pages' questions with dnf. It reads dnf 4's and dnf 5's output alike. It runs as root through the update helper: `adminpanel-apt query list|search|plan`, which only looks (`-C`, `--assumeno`). The helper keeps its name, so sudo rules and other panels keep working.
- On Fedora, `adminpanel-apt` runs dnf for update, upgrade, install and remove. After a change, the job writes `/run/reboot-required` as Ubuntu does, so every place that knows that file sees it.
- On Fedora, the restart check also compares the running kernel with the newest one in `/boot`, by architecture, since the release part (`.fc43`) changes with each Fedora upgrade.
- `aptbusy.py` watches dnf, dnf5, yum, rpm, dnf-automatic and PackageKit, and the rpm database's lock, on Fedora.
- The .rpm recommends `dnf5-plugins` or `dnf-plugins-core`, for `needs-restarting`. The self-check says when it is missing, and asks dnf through the update helper.
- New test: `tests/test_dnf_updates.py`.
