**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.70_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Fix the clock
A server whose clock was almost 6 hours slow could not install updates (apt: "Release file is not valid yet"). Network time can miss this: when no time service is installed, or the hardware clock is wrong too (common on a virtual machine). Your browser's clock is usually right, so now:

- **Every page** compares this computer's clock with the server's. When they differ by more than 2 minutes, a banner at the top says by how much ("This server's clock is 5 h 43 min slow"), both times, and what breaks while it is wrong.
- **Fix the clock** (administrators) sets the server's clock to this computer's time, turns network time on, and saves the time to the hardware clock, so a restart keeps it. It says by how much it moved the clock, and whether network time is on.
- **No time service installed?** It says so and offers **Install chrony** (with the command beside it), since the clock would drift again.
- **Not now** hides the banner until the browser tab is closed. Other roles see the banner and are told an administrator can fix it.
- Only use it if your computer's clock is right: the banner says so too. A difference under a minute changes nothing.

## For the phone app
- The phone's summary now names the web page for each alert under "Needs attention" (`link` in `alerts.top`), so the app (0.74.3) opens the screen where it is dealt with when it is tapped. Nothing else in the summary changed.

## Under the hood
- `packaging/live/sbin/adminpanel-time`: `fix SECONDS`: checks the time is plausible (2024 to 2100), sets it with `date` through a systemd job of its own (the panel runs with ProtectClock=yes, as for "Set the clock from the hardware clock"), then `timedatectl set-ntp true` and, with chrony, `chronyc makestep`, then `hwclock --systohc` (also as a job). The sudoers file allows `fix *`.
- `clock.py`: `POST /api/clock/fix` with the browser's time; administrators only (`roles.ADMIN_WRITE`); written to the audit log with how far the clock was moved.
- `static/shell.js`: measures the difference on every page (the middle of the `/api/system` request, so the trip does not count) and loads `static/clockfix.js` only past 2 minutes.
- `static/clockfix.js`, `static/app.css` (the "7.9.70" block).
- `mobile.py`: `link` in the summary's `alerts.top`.
- Tests `tests/test_clock_fix.py` and `tests/test_summary_links.py`.
