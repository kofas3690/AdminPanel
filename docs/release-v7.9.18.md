**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.18_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a health check of the container's own
Until now a container had a health check only if its image came with one. The Run form on the Containers page now has a **Health check** section:
- **It answers on http://localhost:PORT**: the web app inside the container answers (needs curl or wget in the image).
- **It listens on a port**: something listens on that port inside the container (needs nc or bash).
- **A command of my own**: any shell command, such as `pg_isready -U postgres`. Exit code 0 means healthy.

You also choose how often it runs, after how many failures in a row the container is unhealthy, and how long to wait after a start. The port is filled in from the first published port. It works with Docker and Podman, and for containers that run as services (7.9.17). The list then shows **Up** or **Unhealthy**, the details page shows the check, and the Alerts page tells you when the container turns unhealthy (by email, chat or phone, as set there).

**Recreate and automatic updates** now carry a health check over, whether it came from the Run form or from `docker run --health-cmd`. Before, a container with a health check of its own could not be recreated from the panel.

### New: alerts for container services
- **Restarts:** systemd restarts a service (7.9.17) by making a new container, so the container's own restart count stays 0. The container alerts now add up systemd's restarts, so a service that keeps restarting is reported as **keeps restarting**, even between two containers.
- **Failed services:** a service that systemd gave up on has no container left. It is now reported as **NAME is down: its service failed**, with its exit code and the command that shows its log. The phone hears of it as a stopped container. Muting works for these, as for other containers.

### Fixed: Recreate and automatic updates with Podman
Podman fills in several settings by itself on every container, and Recreate took them for settings that it could not carry over. So it refused every Podman container ("a process limit; the runtime oci; its own working folder; its own stop signal; its own stop timeout; more than one network"), and automatic updates never ran. These settings are now told apart from real ones:
- the process limit (2048) and `/dev/shm` size;
- the runtime `oci`, the working folder `/`, the stop signal 15 and the stop timeout of 10 seconds;
- the variables `container`, `HOSTNAME`, `HOME` and the default `PATH`;
- the network mode `bridge`, which Podman reports for each of its own networks.

A real process limit or a second network still counts.

### Under the hood
- `adminpanel-docker`:
  - `health_args()` checks a description's `health` and gives Docker's flags.
  - `health_spec()` turns a `CMD-SHELL` health check back into a description.
  - `health_view()` is for the details page.
  - `svc_health()` gives each service's ActiveState, SubState, NRestarts and exit code, in `health`.
  - `PODMAN_DEFAULTS` is used in `spec_from()`.
- `containerhealth.py`: services are merged into the restart history, and failed services are reported on their own.
- `containers.py`: `RunSpec.health`.
- New test: `tests/test_container_healthchecks.py`. It uses Podman 4.9.3's own inspect output. The health check, and Recreate of a Podman container with its health check, port, volume and network, were also run against real Podman.
