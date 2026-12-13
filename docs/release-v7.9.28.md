**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.28_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Recreate from the phone
The phone app (0.59.0) can now **Recreate** a container with the newest version of its image, as the web panel's Recreate does. Before, it could only show that a newer image was waiting.

- **Who:** administrators on a full phone (capability `container_recreate`), as on the web, where Recreate is for administrators only.
- **Starting it:** `POST /api/mobile/v1/containers/{id}/recreate` starts the web's own Recreate job. It needs an Idempotency-Key, so a retry after a dropped connection does not start a second one.
- **Following it:** the phone follows the job at `GET /api/mobile/v1/containers/jobs/{job}`: its last 40 lines, then the new container's id, or `unchanged` when there was no newer image.
- **Stack containers:** a container of a Compose stack gets a 409 that names its stack, since the stack's Update is how it gets a new image. Nothing is started.
- **Audit:** the audit log records `phone_container_recreate` with the phone, as well as the job's own `container_recreate` entry.

Everything 7.9.26 added for containers on a schedule applies here too: a waiting job is made again without being started, and one in the middle of its run is refused.

### Under the hood
- `mobilecontainers.py`: `recreate()` and `recreate_job()`. `mobileapi.py`: the feature and capability `container_recreate`. The contract (`docs/mobile-api-v1.md`, section 35) describes both.
- New test: `tests/test_mobile_container_recreate.py`. It runs the real Recreate worker with a stand-in for the helper, and records the answers the app's tests read (`*_7928`).
