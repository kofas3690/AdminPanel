**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.79.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Docker containers for the phone app (server side)
The server now offers the phone app a **Containers** screen, through the phone API (`features.containers`). It needs the matching AdminPanel Mobile release.

- **The list:**
  - every container with its app logo, state, health, image and ports, running ones first;
  - how many are running, stopped and unhealthy;
  - live CPU and memory when the screen asks for them.
- **One container:**
  - its state (started, ended, exit code, health), restarts, ports, networks, folders and volumes;
  - **only the names of its variables**, never their values, even for administrators, because a value can be a password whose name does not give it away.
- **Its log:** the last 100, 300 or 1000 lines, and the new lines after a time, so the app can follow it.
- **Start, stop and restart:**
  - for operators and administrators on a full phone (`container_actions`), the same as the Containers page;
  - not for viewers or read-only phones;
  - each one needs an Idempotency-Key, so a retry never acts twice, and goes in the audit log with the phone.
- **Not on the phone:** making, removing or recreating containers, and the console.

### Under the hood
- **New module `mobilecontainers.py`**, contract section 35 in `docs/mobile-api-v1.md`:
  - `GET /api/mobile/v1/containers?stats=0|1`;
  - `GET /api/mobile/v1/containers/{id}`;
  - `GET /api/mobile/v1/containers/{id}/logs?tail=&since=`;
  - `POST /api/mobile/v1/containers/{id}/action`;
  - `GET /api/mobile/v1/containers/logo/{icon}`: the app logo as base64 inside the envelope, like the distribution logo, so it comes over the phone's pinned connection. Only PNG, at most 200 KB; otherwise null.
- **Capabilities:** the new `container_actions` is worked out by `roles.decide()`, like the others. `features.containers` is on.
- **`roles.PHONE_POST`** now includes `/api/containers/action` (start, stop, restart only), like `/api/units/action`.
- **New `tests/test_containers_v1.py`:**
  - it covers roles and capabilities, the list with and without stats, logos (and null for anything that is not a small PNG), Docker stopped or missing, the details with names only, the log and its limits, actions with Idempotency-Key and replay, the audit log with the phone, and the web routes that stay closed to phones;
  - it records 8 fixtures for the app's tests (named `*_679`).
- **No new packages.**
