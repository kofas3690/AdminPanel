**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.27_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: history and schedules on the phone
The phone app (0.58.0) shows a container's **History** and its **schedule**. This release gives it what it needs.

**History:** `GET /api/mobile/v1/containers/{id}/history?rng=1h|6h|24h|7d` answers with what the web's History tab draws (7.9.23):
- CPU (a share of the whole server), memory and network in and out, one reading a minute, averaged for the longer ranges;
- the memory limit, and the highest CPU and memory in that time;
- gaps as nulls, so the app draws a break and never makes up a value.

Anyone who may view can read it.

**Schedules:** the container list and a container's details give `schedule` for a container that runs on a schedule (7.9.24): when it runs, its next run, its last run and how it ended, and whether it is running now. The phone shows such a container as **Waiting** between runs, not as stopped.

**Change or end a schedule from the phone:** `POST /api/mobile/v1/containers/{id}/schedule`, the web's **Change schedule**. It is for administrators on a full phone (capability `container_schedule`), needs an Idempotency-Key, and is recorded in the audit log with the phone. systemd checks the time; a time it does not understand comes back in its own words.

The contract (`docs/mobile-api-v1.md`, section 35) describes all three, and the 7.9.25 `open` field too.

### Under the hood
- `mobilecontainers.py`: `_sched()`, `history()` and `set_schedule()`. `mobileapi.py`: the features `container_history` and `container_schedule`, and the capability `container_schedule`.
- New test: `tests/test_mobile_container_history.py`, with real phone tokens. It also records the answers the app's tests read (`*_7927`).
