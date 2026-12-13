**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.30_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a job's runs on the phone
The phone app (0.60.0) shows the runs of a container on a schedule, as the web's Runs tab does (7.9.29). This release gives it what it needs.

- **The list:** `GET /api/mobile/v1/containers/{id}/runs` gives the last 50 runs in 31 days: when each began and ended, how it ended (`running`, `ok`, `failed` with its exit code, signal or systemd's reason, or `unknown`), and how many lines it wrote.
- **One run:** `GET /api/mobile/v1/containers/{id}/runs/{run}` gives what that run wrote, with systemd's own lines marked. A phone gets the last 500 lines, each at most 500 characters, and how many were left out. The web shows more and can download it.

Anyone who may view can read both. They come from the job's systemd journal, through the same helper verbs as the web's Runs tab; nothing new is stored. In the app, the notification of a failed run (7.9.29) now opens the job's own screen.

### Under the hood
- `mobilecontainers.py`: `job_runs()` and `job_runlog()`. `mobileapi.py`: the feature `container_runs`. The contract (`docs/mobile-api-v1.md`, section 35) describes both.
- New test: `tests/test_mobile_job_runs.py`. It also records the answers the app's tests read (`*_7930`).
