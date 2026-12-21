**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.58_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Maintenance during updates
Updates now start a maintenance window by themselves. While containers are recreated or packages upgraded, services restart, uptime monitors fail for a minute and alerts fire, then clear. Now those minutes are a maintenance window, as if an administrator had started one by hand:
- alerts are held (still recorded and shown, but no email, chat message or phone notification);
- every uptime monitor is paused;
- anything still wrong when the window ends is sent then.

**Alerts, Maintenance, During updates** has a switch for each kind of update:
- **Container and stack automatic updates** (on): the daily run, when it has something to update. The window is planned for the run's length and ends 2 minutes after it.
- **Automatic system updates** (on): unattended-upgrades (`apt-daily-upgrade.service`), or on Fedora and the RHEL family the panel's own `adminpanel-autoupdate.service`. It starts once the update has been running for 30 seconds, so a run with nothing to install starts nothing. It ends 2 minutes after the update finishes, and an update still running near its window's end gets 30 minutes more, up to a day.
- **Updates started by an administrator** (off, since you are watching): **Update all** on the phone, and **Upgrade** on Software updates.

The rules:
- No window is started while another one is on.
- A window never runs into a planned one: it stops where the planned one starts, and is not started if less than 5 minutes would be left.
- These windows are listed with the others, "by system", and can be ended early like any other.
- Every start, extension and end is in the audit log.
- If a window cannot be started, the update still runs.

The phone shows these windows like any other. Its maintenance overview also lists which updates start one (`auto`).
