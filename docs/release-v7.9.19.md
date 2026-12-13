**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.19_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Make it a service
On a server with Podman 4.5 or newer, a container's details page has a new button, **Make it a service** (for administrators). It turns a container you already have, such as one made before 7.9.17, into the systemd service `ap-NAME.service`, the same as ticking **Run it as a system service** in the Run form. You don't have to remove the container and run it again.

**What it keeps:** the same name, image, ports, folders, volumes, variables, limits, network and health check. It uses Recreate's checks, so it refuses what Recreate would refuse (a container from Compose, too, because Compose runs it).

**Restart policy:** if it was **Never**, it becomes "restart unless stopped", so the service starts it at boot and restarts it. You can change that in its Settings.

**How it goes:**
1. The container is stopped and set aside.
2. The service is made and started.
3. Only when the service runs is the old container removed. Its volumes are kept.

**If the service does not start**, its file is removed, and the container gets its name back and is started again, as it was. The message gives the last lines of the service's journal.

**A stopped container** becomes a stopped service. Start it when you want it.

The panel's audit log records who made a container a service.

### Under the hood
- `adminpanel-docker make-service ID BY` (`cmd_make_service()`): uses `spec_from()` and `quadlet_text()`, with the same put-back as Recreate. `inspect` gives `can_service`.
- `containers.py`: `POST /api/containers/make-service` runs it as a job (administrators only), with the audit entry `container_make_service`. The sudo rule allows it.
- `static/page/container.js`: the button. Recreate and Make it a service share one job view.
- New test: `tests/test_make_service.py`. The same code also ran against real Podman 4.9.3 with Quadlet's own generated unit. The new container had the same settings, health check, volume and network, and a variable with `$` and `%` arrived exactly. The put-back gave the same container, running, with the same id.
