**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.35_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Time servers on the Date & time page
**The problem:** Ubuntu's chrony (from 25.10) uses NTS time servers only. NTS needs TCP port 4460 out, and where a network blocks it, the clock never synchronizes. testserver1 was like this: `System clock synchronized: no`, with every server `^?`.

The panel already warned about this (6.65.0), but the fix was a command to type. Now the Date & time page has a **Time servers** part:
- **The servers in use:** chrony's time servers, each with how it is doing: in use, usable, not reached, seems wrong.
- **Use these too:** up to 5 time servers of your own, such as `pool.ntp.org`, used **beside** the system's own with plain NTP (UDP port 123). The panel waits a few seconds for an answer, then steps the clock once one answers.
- **Back to the system's own:** removes only what the panel added.

When chrony reaches none of its servers, the warning at the top has a one-click **Add plain NTP servers (pool.ntp.org)**. Time servers are for administrators.

**Where the panel keeps them,** always in a place of its own:
- **chrony with a sourcedir under /etc (Debian, Ubuntu):** `/etc/chrony/sources.d/adminpanel.sources`, then `chronyc reload sources` (no restart).
- **chrony with a confdir:** its `adminpanel.conf`, then a restart.
- **chrony otherwise (Fedora, RHEL):** a marked block at the end of `chrony.conf`. The file as it was is kept beside it as `chrony.conf.adminpanel-orig`.
- **systemd-timesyncd:** `/etc/systemd/timesyncd.conf.d/50-adminpanel.conf`.

### Under the hood
- `adminpanel-time`: `servers set NAME...`, `servers clear` and `servers show` (added to its sudo rule). Every name is checked as a host name or an address.
- `clock.py`: `POST /api/clock/servers` (administrators, audited), and the status gives `servers` and `chrony`. `clockhealth.py`: `chrony_list()`, and the warning points to the fix.
- Packages: the .deb recommends `chrony | systemd-timesyncd` and the rpm `chrony`; the self-check says when neither is there.
- New test: `tests/test_time_servers.py`.
