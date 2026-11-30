**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.65.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: clock watch
Sign-in codes (two-step verification), certificates and update signatures all depend on the time. A test server that was paused for a day came back 5 hours slow, and every 6-digit code was refused. The panel now says when the clock is wrong, and how to fix it:
- **The self-check** has a line about the clock: *synchronized*, or a warning with the fix.
- **The Date & time page** shows a box when there is a problem, with two buttons:
  - **Restart network time.** It restarts chrony (or systemd-timesyncd), waits for a usable time server, then corrects the clock at once (`chronyc makestep`).
  - **Set the clock from the hardware clock** (`hwclock --hctosys`). This is usually right after a virtual machine was paused. It is only offered while the clock is not synchronized, and only to a date between 2024 and 2100.
- **An alert, also on the phone,** in these cases:

  | Event | When |
  |---|---|
  | `clock_ntp_off` | network time is off |
  | `clock_wrong` | the clock is not synchronized and is more than 2 minutes from the hardware clock |
  | `clock_unsynced` | the clock has not been synchronized for 30 minutes |

- **With chrony, the warning says when none of its time servers is usable** (all `^?` in `chronyc sources`). Ubuntu's NTS servers need TCP port 4460 out.

### Packages
`util-linux-extra` (hwclock) is recommended. The self-check lists it among the optional features.

### Under the hood
- **New `clockhealth.py`:** reads `timedatectl`, `systemctl is-active` and `chronyc`. It uses the standard library only.
- **`adminpanel-time` has two new commands, `resync` and `from-rtc`;** its sudo rule allows exactly these two.
- **New routes:** `POST /api/clock/resync` and `POST /api/clock/from-rtc`. These are for administrators and operators, like every clock change.
- **Contract:** `docs/mobile-api-v1.md` lists the three new event types.
- **New `tests/test_clockhealth.py`** covers:
  - today's 5-hour case;
  - network time off;
  - 30 minutes without synchronization;
  - chrony with no usable server;
  - no `timedatectl`;
  - the alert, the phone event types, the routes, the helper and sudo.
