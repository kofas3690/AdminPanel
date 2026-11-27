**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.56.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: who is holding apt
Only one program can change packages at a time. The others stop with *Could not get lock /var/lib/dpkg/lock-frontend*. **Software updates** and `sudo adminpanel-selfcheck` now say which program that is and what to do about it:
- **What is shown:** the program and its command, the process number, who started it and in which terminal (such as `pts/2`, the one the person typed in, even with sudo), how long it has run, and which of apt's locks it holds.
- **What it is doing, and what to do:**

  | It is | What to do |
  |---|---|
  | **Waiting for an answer** (in the foreground of a terminal, with nothing running under it) | Answer it in that terminal, or press Ctrl+C there |
  | **Paused with Ctrl+Z** (it keeps the lock while paused) | Type `fg` in that terminal, then answer it or press Ctrl+C |
  | **Installing** (dpkg is running under it) | Do not stop it; wait |
  | **Downloading** | Wait, or press Ctrl+C in its terminal |
  | **Automatic updates** | Wait, usually a few minutes |

- **When the page shows it:** when you open the page, and again when an update job fails because of the lock. The box refreshes every 5 seconds and goes away when apt is free.
- **The self-check:** a warning line for each one, or *no other program is using apt*.

It only looks: it reads `/proc`, runs nothing and stops nothing. Never delete apt's lock files to get past a busy apt, because that can break the package database.

### Under the hood
- New `aptbusy.py` (standard library only, so `python3 /opt/adminpanel/aptbusy.py` works on its own): reads `/proc/*/stat` and `/proc/locks`, and finds the panel's own job by its `adminpanel-apt-job` cgroup.
- `updates.py`: `GET /api/updates/busy`, for everyone who may view the panel.
- The Software updates page (`updates.js`, `app.css`) and `adminpanel-selfcheck`.
- Tests: `tests/test_aptbusy.py`, on a made-up `/proc`.
