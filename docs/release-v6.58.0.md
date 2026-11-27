**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.58.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a phone alert when apt is held too long
Phones now get one **warning** alert when a program has held apt for **30 minutes** while it needs a person:
- **Paused with Ctrl+Z:** *apt is paused and holding apt (2 h 1 min)*.
- **Waiting for an answer in a terminal:** *apt is waiting for an answer and holding apt (31 min)*.
- **Any other program holding one of apt's locks.**

The alert names the program, its terminal (such as `pts/2`), who started it, and what to do. Tapping it opens the **Updates** screen, where app 0.43.0 shows the details. When the program has ended, one **ok** alert says *apt is free again*.

There is one alert for each program, not one on every check. Some programs end by themselves, so they never cause an alert:
- the panel's own update job;
- automatic updates;
- a program that is installing or downloading.

This works with every app version that shows alerts. App 0.43.0 shows them with a general icon.

### Under the hood
- `mobileevents.py`: `_sweep_apt()` runs with the other event checks (every 30 to 60 seconds) and uses `aptbusy.py`. New event types `apt_held` and `apt_free` (contract sections 7 and 30).
- Tests: `tests/test_apt_held.py`.
