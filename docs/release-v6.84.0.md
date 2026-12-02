**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.84.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: alerts for containers in trouble
Once a minute the panel looks at every container. It raises an alert when a container:

- **is unhealthy:** its own health check fails. The alert includes the check's last words. *Critical.*
- **keeps restarting:** 3 restarts in 15 minutes, or Docker is restarting it right now. *Critical.*
- **ran out of memory:** Docker stopped it for using all the memory it may use. The alert stays for an hour, even after the container starts again. *Critical.*
- **stopped with an error:** its exit code isn't 0, and it stopped in the last day. A `docker stop` (codes 137 and 143) doesn't count. *Warning.*
- **uses a lot of CPU:** over 90% of the whole server (192% on 2 CPUs counts as 96%) for 10 minutes. *Warning.*
- **uses a lot of memory:** over 90% of its memory limit, or of the server's memory, for 5 minutes. *Warning.*

These alerts appear on the Alerts page and in email, Telegram or WhatsApp when those are on, once per problem, like every other alert. They also go to the phone as `container_unhealthy`, `container_restarting`, `container_oom`, `container_exited`, `container_cpu_high` and `container_memory_high`. Each one opens the Containers screen, and app 0.50.0 already handles them.

On the **Containers** page, a line says how many problems there are now and lists them, each linked to its container. Administrators get **Alert settings**:
- turn the watching on or off;
- set the CPU and memory limits and for how many minutes;
- mute containers. A muted container's problems still show on the Alerts page, under muted, but nobody is told.

### Under the hood
- **The Docker helper** has a new read-only command, `health`: one `docker inspect` for every container, returning:
  - its state, health check and failing streak;
  - its restart count;
  - whether it was stopped for running out of memory;
  - its exit code;
  - its restart policy and memory limit.

  No environment and no labels are read except the Compose project. Its sudo rule allows `health` with no arguments.
- **New `containerhealth.py`:**
  - The watcher takes one sample a minute (plus `docker stats` while something runs and the alerts are on).
  - Short histories live in memory only: restart counts over 15 minutes, since when a container is over a limit, and out-of-memory stops seen in the last hour.
  - Routes: `GET /api/containers/health` for anyone signed in, and `PUT /api/containers/health/settings` for administrators (`roles.ADMIN_WRITE`), audited as `container_alert_settings`.
- **Wiring:** `alerts.container_alerts` feeds the Alerts page, and `mobileevents.classify` maps these alerts to the 6 phone events. Contract sections 7 and 35 in `docs/mobile-api-v1.md`.
- **New `tests/test_container_health.py`.**
- No new packages.
