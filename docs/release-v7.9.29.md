**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.29_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a Runs tab for containers on a schedule
A container that runs on a schedule (7.9.24) now has a **Runs** tab on its page, listing its runs of the last 31 days (the newest 50):
- **Each row is one run:** when it started, how long it took, how it ended (ended well, failed with its exit code or the signal that stopped it, running now, or not known), and how many lines it wrote.
- **View** shows what that run wrote, with systemd's own lines about starting and ending it marked `[systemd]`. **Download** saves it as a text file.

The runs come from the job's systemd journal, where each start is its own invocation. They work the same for Docker and Podman, and with older systemd versions (such as RHEL 8's) that describe a run only in words. Nothing new is stored.

### Better: one clear alert when a run fails
Before, a failed run showed up wrongly: as "stopped with an error", as "is down: its service failed" (Podman), and on the Alerts page as a failed systemd unit (`ap-NAME.service has failed`).

Now it is **one** alert: **The job NAME failed its last run (code N)**, with when it runs next, linked straight to its Runs tab.
- It stays until a run ends well, and it is not raised while a run is going on.
- A job stopped between runs is normal, and no longer raises anything.
- It can be muted like any container alert.
- Email, chat and the phone hear it as `container_job_failed` (warning, Containers screen). The phone app shows it with its title; no app update is needed.

### Under the hood
- `adminpanel-docker`: the read-only verbs `runs ID` and `runlog ID RUN` (added to its sudo rule), and `health` now lists the jobs with how their last run ended.
- `containers.py`: `GET /api/containers/runs` and `/api/containers/runlog`, for anyone who may look.
- `containerhealth.py`: the job alert, and `job_units()`, which `alerts.py` uses to leave out the failed-unit alert. `mobileevents.py`: `container_job_failed`.
- `static/page/container.js`: the Runs tab.
- New test: `tests/test_job_runs.py`.
