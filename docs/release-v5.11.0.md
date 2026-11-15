**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.11.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Docker networks.** A new **Docker networks** tab in the Services group, beside Compose, Images and Volumes. It lists every network Docker has, with its driver, its address range (subnet and gateway) and the containers attached to it. Networks made by Compose show their project name. A network that no container uses has a **Remove…** button that asks for confirmation first.
- **Protected against mistakes.** The built-in networks (`bridge`, `host`, `none`) and any network that still has a container attached cannot be removed, and the button is not shown for them. Nothing is forced and nothing is pruned. If two networks share a name, the panel refuses to guess which one you mean.
- If Docker is not installed or its service is not running, the page says so instead of showing an error.

### Notes
- No new package is needed: Docker stays under `Suggests` as before, and the page simply reports that Docker is missing until you install `docker.io`.
- A network made by Docker Compose is created again by `docker compose up`, so removing an unused one is safe.

### Security note
- New root helper `adminpanel-dnetworks` with three commands: `list`, `remove NAME` and `check`. The name must match a strict pattern and be one that Docker itself lists exactly once; removal is a plain `docker network rm` by full network ID. It cannot create, connect, disconnect or prune anything, and cannot touch containers, images or volumes. The sudo rules use a single trailing `*` (required by sudo-rs). Every removal, including a refused one, is recorded in the audit log.
