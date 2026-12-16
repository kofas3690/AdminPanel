**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.37_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a job's time limit and retries on the phone (app 0.63.0)
A container on a schedule shows its **time limit and retries** (7.9.34) on the phone, in its Schedule section:
- **Time limit:** how long a run may take, or none. When the last run took too long, it says **Timed out** (stopped: it took too long), in the Schedule section and in its Runs.
- **Retries:** how many tries after a failed run, and how far apart. When a retry is booked, it says when it starts.
- **Time limit and retries** button: an administrator on a full phone can change them (the same choices as the web), or set both to none. The phone asks first.

### Fixed: Recreate refused a container with ulimits
Found from the phone on testserver1: **Recreate** (and Update all, automatic updates and Make it a service) refused code-server with "This container cannot be recreated from the panel, because it has ulimits". Ulimits (such as `--ulimit nofile=1024:524288`, open files or processes) are now carried over to the new container as they were. Podman's names (`RLIMIT_NOFILE`) and unlimited (`-1`) are understood. A ulimit the panel does not know is still refused by name, with nothing changed.

### Under the hood
- `mobilecontainers.py`: the `schedule` on list rows and details also has `timeout`, `retries`, `retry_wait`, `timed_out` and `retry_at`; `POST /api/mobile/v1/containers/{id}/joblimits` `{timeout, retries, retry_wait}` (capability `container_schedule`, Idempotency-Key, audited with the phone) answers `{schedule, container}`. A container not on a schedule is a 400.
- Feature `container_joblimits`. Contract section 35.
- `adminpanel-docker`: `ulimits_of()` and the `ulimits` setting of `build_run` (checked again there), so a service gets them too.
- New tests: `tests/test_mobile_job_limits.py`, which records the app's fixtures, and `tests/test_recreate_ulimits.py`.
