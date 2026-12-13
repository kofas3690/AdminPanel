**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.31_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: a run started by hand now counts as the last run
For a container on a schedule, the panel only counted runs started by its **timer**. A run started by **Start** (on the web, or **Run once now** on the phone) was ignored. Two things went wrong after such a run:
- the list and the phone showed no last run;
- if it failed, the alert **The job NAME failed its last run** (7.9.29) never came.

Now the last run is the service's last start, however it was started. A run going on is not judged until it ends. An older systemd without the service's start time still uses the timer's, as before.

`tools/apcheck.py`, run on a real Ubuntu 26.04 server with systemd 259, found this. Runs and their logs, Recreate of a waiting job and Change schedule all passed there.

### New: `tools/apcheck.py`, the real-server check
A check you run as root on a server with the panel installed: `sudo python3 tools/apcheck.py`. It tests what was built with stand-ins, for real, through the panel's own helper and code:
- a container on a schedule and its timer;
- a run that fails and one that ends well, their runs and logs from the journal;
- the failed-run alert, judged by the panel's own alert code with the panel's own Python;
- Recreate while waiting, and Change schedule;
- with Podman, a container as a systemd service;
- that History records running containers.

It touches only containers, a timer and a folder named `apcheck…`, removes them at the end, and writes `apcheck-report.txt`. If an earlier check was interrupted, `--clean` removes what it left. It stops at once on a panel older than 7.9.29.

### Under the hood
- `adminpanel-docker`: `sched_info()` reads the service's `ExecMainStartTimestamp`.
- New test: `tests/test_sched_last_run.py`.
