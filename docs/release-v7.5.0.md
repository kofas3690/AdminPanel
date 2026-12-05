**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.5.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf upgrade ./adminpanel-7.5.0-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: automatic updates and the security check
Fourth step of Fedora support. Both pages work there now and are no longer hidden.
- **Automatic updates:**
  - **Turn on** starts a daily timer of the panel's own, `adminpanel-autoupdate.timer`. Between 6:00 and 7:00 it runs `dnf -y upgrade --security`, then records whether a restart is needed (the Dashboard, Software updates and the phone say so).
  - It installs security fixes only, as unattended-upgrades does on Debian. It does not restart the machine.
  - The last run's output comes from the journal.
  - It works the same with dnf 4 and dnf 5, and leaves dnf-automatic's own settings alone. If dnf-automatic's timer is on as well, the page says so: that one follows `/etc/dnf/automatic.conf`, not this switch.
  - Removing the .rpm removes the timer.
- **Security check:**
  - The firewall item asks firewalld.
  - The automatic-updates item asks the panel's timer, or dnf-automatic's.
  - A new **SELinux** item: enforcing is good, permissive is a warning, disabled is a failure, each with how to turn it back on.

Still to come on Fedora: network settings, Proxy and VPN (7.6.0), then Websites (7.7.0), then a dnf repository (7.8.0).

On Debian and Ubuntu nothing changes.

### Under the hood
- `adminpanel-autoupd` writes two unit files with fixed content on Fedora. The only input is still on or off.
- `adminpanel-audit` reads `/etc/os-release` itself. Its SELinux check is left out on Debian.
- The busy detector counts the timer's run as automatic updates.
- The self-check asks both helpers on Fedora.
- New test: `tests/test_fedora_autoupdates.py`.
