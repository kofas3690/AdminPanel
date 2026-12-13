**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.26_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: updates for containers on a schedule
Containers that run on a schedule (7.9.24) now work with **Recreate** and **automatic updates**.

**Before:** Recreate made a waiting job again with `docker run`, then stopped it, so the job ran for a moment outside its schedule. Recreate during a job's run cut the run off. Automatic updates skipped every job each day as "not running".

**Now:**
- **A job waiting for its next run** is made again from the newer image without being started. Its schedule stays as it was, and the next run uses the new image. Automatic updates do not watch it, as there is nothing running to watch.
- **A job in the middle of its run** is left alone. Recreate says so, and nothing is downloaded or changed. An automatic update skips it that day, with the reason in its history.
- **Podman:** a job on a schedule is a service, and it is never restarted for an update. The new image is downloaded, and its next run uses it.
- **Any stopped container** (not only a job) is made again with `docker create`, so Recreate no longer starts its command for a moment.

On the Containers page, the automatic-updates form marks jobs "(on a schedule: updated between its runs)". The Recreate prompt on a job's page says what happens to it.

### Under the hood
- `adminpanel-docker`: `recreate` and `autoupdate` know containers on a schedule; a stopped container is made with `create`; new `sched_name()` (also used by `schedule`).
- `autoupdate.py`: `plan()` takes a job between runs and skips one during a run.
- `static/page/container.js` and `static/page/containers.js`: the prompt and the form label.
- New test: `tests/test_schedule_updates.py`. `tests/test_container_page.py` now expects `create` for a stopped container.
