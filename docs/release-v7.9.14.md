**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.14_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: starting containers with Podman (7.9.13's fix did not work)
7.9.13 ran Podman's container commands through `systemd-run --pipe`, to get them out of the panel's sandbox. On RHEL 10 that failed with "Failed to start transient service unit: Connection reset by peer". It could not be tested before release, because the test machine runs without systemd.

They now go to **Podman's own API service** instead (`podman --url unix:///run/podman/podman.sock`, the service `podman.socket` starts on demand). That is Podman's equivalent of Docker's daemon: a service of its own, outside the panel's sandbox, and the same route Stacks use below. Run, start, stop, restart, remove, limits, the console and pulling all go there; reads still run directly. The panel turns `podman.socket` on the first time it needs it. Tested here against a real Podman API service: run (a port, a volume, a variable, a memory limit, a restart policy), stop, start, restart, exec, update, logs and remove.

### New: Stacks and the Compose page work with Podman
The third step of Podman support. On a server with Podman and no Docker, Stacks use **Docker Compose's own program**, talking to Podman's Docker-compatible socket. That is the combination Red Hat supports, and it keeps everything Stacks rely on: the JSON check of each compose file before it is saved and deployed, `compose ls`, and the containers' usual Compose labels. Podman's own service creates the containers, outside the panel's sandbox.

- **Getting Docker Compose:** it is not in RHEL's or EPEL's repositories. On RHEL, AlmaLinux and Rocky Linux, the page shows the two commands that add Docker's repository and install only `docker-compose-plugin`, not Docker itself. On Fedora it is a button (`docker-compose`).
- **Podman's socket** (`podman.socket`) is turned on the first time a stack needs it.
- **The safety check** refuses `podman.sock` and `/run/podman` the way it refuses `docker.sock`: whoever holds that socket controls every container. It also refuses Podman's storage, `/var/lib/containers`, as it refuses `/var/lib/docker`.
- **The Compose page** shows published ports on Podman too. Podman's API leaves the address out, so the panel takes them from Compose's own list of published ports.

Every Stacks and Compose page action works: save, check, deploy, the list, logs, start, stop, restart, down and delete.

### Smaller changes
- **The Run form** names the engine's own default network ("Podman's default (podman)" on Podman), and no longer calls every volume a Docker volume.
- **Messages:** on a Podman server, the Docker cleanup page is now the only one that says it still needs Docker.

### Under the hood
- `adminpanel-docker`: `engine_cmd()` sends Podman's changing commands to its API service with `--url`, and turns on `podman.socket` when needed; `systemd-run` is gone. `tests/test_podman.py` checks which commands go there.
- `adminpanel-stacks`, `adminpanel-compose`: choose the engine as `adminpanel-docker` does. With Podman, `compose ...` runs Docker Compose's program with `DOCKER_HOST=unix:///run/podman/podman.sock`, and `ps` asks for its fields by name. Labels are read as text or as a map.
- New test: `tests/test_podman_stacks.py`, with real Docker Compose 5.7.1 and Podman 4.9.3 output. The two helpers also ran here against both programs: a stack was saved, deployed, listed, restarted, taken down and deleted, and the refusals were checked.
