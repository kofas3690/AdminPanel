**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.34_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a time limit and retries for containers on a schedule
A container that runs on a schedule (7.9.24) can now have:
- **A time limit:** a run that takes longer is stopped and counts as failed. The Runs tab shows it as **Timed out**.
- **Retries:** a failed or stopped run is tried again 1 to 3 times, 1 to 120 minutes apart.

**Where to set them:** in the Run form's **When** section, under the schedule. On the job's page, **Time limit and retries** changes them (administrators). The Overview shows them, and says when it tries again.

**How a retry shows:**
- Each try is a run of its own in the Runs tab.
- Each run's log says what happened next: "Attempt 1 of 3 failed; trying again in 5 minutes (attempt 2)", or "Attempt 3 of 3 failed; no more tries until its next time".
- While a retry is booked, the job is not reported as failed. The alert **The job NAME failed its last run** comes after the last try, saying how many tries it had, and whether it was stopped by its time limit.

**How it works, the same for Docker and Podman and on every systemd** (including RHEL 8's 239):
- **The drop-in:** a drop-in of the job's service, `ap-NAME.service.d/50-adminpanel-job.conf`, sets the limit and runs the helper's `jobend` after every run.
  - Docker uses `TimeoutStartSec`, with `TimeoutStopSec=20s` so a container that ignores the stop signal is not left running.
  - Podman uses `RuntimeMaxSec`.
- **After a run:** `jobend` stops a Docker container whose run was cut off. After a failure with tries left, it books the next start with `systemd-run` (a timer called `ap-NAME-retry`), and counts tries in `/run/adminpanel-jobs`.
- **Why not systemd's own `Restart=`:** a oneshot unit refuses it before systemd 244, and its start limit could block the next scheduled run.
- **Removal:** ending the schedule, or removing the container, removes the drop-in, a booked retry and the count.

### Under the hood
- `adminpanel-docker`: `job_limits_set()`, `cmd_jobend()`, the verb `joblimits ID MIN RETRIES WAIT` (added to its sudo rule; `jobend` is run by systemd as root, never through sudo), and `sched_info()` gives `timeout`, `retries`, `retry_wait`, `timed_out` and `retry_at`.
- `containers.py`: `RunSpec.timeout`, `retries` and `retry_wait`, and `POST /api/containers/joblimits` (administrators, audited).
- `containerhealth.py`: the alert waits for a booked retry.
- `tools/apcheck.py`: tests both on a real server. A run of 5 minutes is stopped after 1 and tried again once. It checks there is no alert while the retry waits, and that the alert comes after the last try.
- New test: `tests/test_job_limits.py`.
