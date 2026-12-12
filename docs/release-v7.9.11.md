**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.11_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Containers page works with Podman
RHEL, AlmaLinux and Rocky Linux ship Podman, not Docker. Until now the Containers page needed Docker from Docker's own repository. Now it works with Podman too: the list with ports, networks and Compose projects, the overview (it says "Podman" and its version), details, health, live CPU and memory use, logs, start, stop and restart, the console, starting a new container, memory and CPU limits, and removing.

- **Which one:** the panel uses Docker when it is installed, and Podman otherwise. It also uses Podman when `/usr/bin/docker` is only the wrapper script from Podman's `podman-docker` package.
- **Short image names** like `nginx` become `docker.io/library/nginx`. Without a registry, Podman would ask which one to use, and a web page cannot answer.
- **After a reboot:** Podman has no service that brings containers back. When a container gets a restart policy, the panel turns on `podman-restart.service`, which does.
- **Changing the restart policy of an existing container** needs Podman 5 (RHEL 9.5 and newer, RHEL 10, Fedora). With Podman 4, the panel says so; memory and CPU limits can still be changed.
- **Installing it:** on RHEL, AlmaLinux and Rocky Linux, the Containers page now offers an Install Podman button (it is in the system's own repositories), with Docker's steps as the other way.
- **Still Docker only, for now:** the Images, Volumes, Networks, Stacks and Docker cleanup pages, and image update checks. On a server with Podman they say so instead of saying Docker is missing. They follow in later versions.

The self-check reports Podman and its version instead of warning that Docker is missing. Both packages now suggest `podman` as well as Docker.

### Fixed along the way
Podman's network program (netavark) runs `iptables` or `nft` from `/usr/sbin`. With the short command path the panel's helper used, every container start after the first failed with "netavark: No such file or directory". With Podman, the helper now includes `/usr/sbin`.

### Under the hood
- `adminpanel-docker`: chooses the engine, asks Podman for `ps` and `stats` fields by name, turns `podman info` into what the overview reads, drops the `/` Docker puts before names in filters, accepts labels as text or as a map, qualifies short image names, and turns on `podman-restart.service`.
- `app.py`: `AP_PKG.podman`. `theme.js`: what the Docker-only pages say on a Podman server, and the Install Podman button.
- New test: `tests/test_podman.py`, with real Podman 4.9.3 output in `tests/fixtures/podman`. The helper was also run here against a real Podman 4.9.3, with real containers: list, overview, stats, health, details, logs, start, stop, restart, run (a port, a volume, a folder, a variable, a memory limit, a restart policy), limits and remove.
