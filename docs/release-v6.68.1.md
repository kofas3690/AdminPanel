**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.68.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: Set the clock from the hardware clock was refused
The panel's service runs with `ProtectClock=yes`, which takes the right to set the clock from the panel and from everything it starts, `sudo` and its helpers included. So **Set the clock from the hardware clock** (6.65.0, on the Date & time page and on the phone) was refused on servers that use the package's own unit.

Now `adminpanel-time from-rtc` runs `hwclock --hctosys` as a short systemd job of its own (`systemd-run --wait --pipe`), outside those limits, the way the apt job already runs. The checks before it are unchanged: it refuses while network time has synchronized the clock, and when the hardware clock's year is outside 2024 to 2100. The hardening stays.

**Restart network time** was not affected: chrony sets the clock itself.

### Fixed: a restart of the panel no longer holds up apt for 90 seconds
When automatic updates restarted the panel, an open page (a live view, the Terminal, the phone app) kept the old process waiting for its connections to close. systemd killed it only after 90 seconds. Automatic updates waited for that, and an `apt install` behind them waited too.

Now open connections get 5 seconds (`--timeout-graceful-shutdown 5`), and systemd stops the panel within 20 seconds at most (`TimeoutStopSec=20`). Pages reconnect by themselves.

### New in the self-check
It warns when `/etc/systemd/system/adminpanel.service` exists. A copy there (often a hand-made unit from an early install) overrides the package's own, so updates to the unit, like the two above, never apply. The warning gives the command to remove it.

### Under the hood
- **New `tests/test_time_from_rtc.py`** covers:
  - the systemd job;
  - `hwclock` run directly where there is no systemd (a container);
  - both refusals happening before anything runs;
  - the unit's two timeouts, and that `ProtectClock` stays;
  - the self-check line.
- **The stop timeout was tried** with uvicorn 0.54.0 and an open streaming connection: without the flag the process was still running after 30 seconds; with it, it ended after 6.
- **No new packages.**
