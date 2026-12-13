**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.24_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: containers that run on a schedule
The Run form on the Containers page has a new **When** choice, for jobs such as a backup, a cleanup or a report. It can stay **Start now, and keep it running** (as before), or run on a schedule:
- every hour;
- every day at a time;
- every week on a day, at a time;
- any systemd calendar time, such as `Mon..Fri *-*-* 18:00:00`.

**How a scheduled container runs:**
- **Not started now:** the container is made, but not started. A systemd timer, `ap-NAME.timer`, starts it at those times, and it runs until it finishes.
- **Missed runs:** a run missed while the server was off happens when it is back.
- **Never restarted:** its restart policy is Never, because a job that finished should not start again.
- **One unit per engine:**
  - With **Docker**, the timer starts a small unit (`ap-NAME.service`) that runs `docker start -a NAME`, so the run's exit code is the unit's.
  - With **Podman**, the timer starts the container's own Quadlet service (7.9.17), which is not started at boot.

**In the list** such a container is **Waiting** between runs, with a **Scheduled** tag, the time of the next run, and how the last one ended (ok, or failed with its exit code). **Start** runs it once at once.

**On its details page** the schedule is shown. Administrators can **Change schedule**, or type `off` to end it; the container stays, and Start still runs it.

**Remove** also removes its timer and unit.

**Checks:** systemd checks every schedule (`systemd-analyze calendar`), and it is saved in systemd's own words. A time systemd does not understand is refused before anything is made.

### Under the hood
- `adminpanel-docker`: `run` takes `"schedule"`. The new command `schedule ID TIME|off` changes or ends one. `list` and `inspect` give each container's `schedule` (calendar, next, last, last_ok, exit code).
- `containers.py`: `RunSpec.schedule` and `POST /api/containers/schedule` (administrators only, audited). The sudo rule allows it.
- New test: `tests/test_container_schedule.py`. The Podman path also ran against real Podman 4.9.3 with Quadlet's own generated unit: made, not started, run once by Start, changed, refused, removed.
