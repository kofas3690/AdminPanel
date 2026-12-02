**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.81.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: containers on the VPN only
**The problem:** a container's port timed out over Quick VPN. Quick VPN lets its devices reach this server only. A port Docker publishes is not answered by this server: Docker forwards it into the container's own network, which that isolation refuses, so the browser waits until it gives up.

**What 6.81.0 does:**
- **New container**, under *Published ports*, now asks who can reach each port:
  - **all addresses**, as before;
  - **this machine only** (127.0.0.1);
  - **VPN only**, shown when Quick VPN is set up, for TCP ports. The container publishes the port on 127.0.0.1, and the panel then listens on this server's VPN address with the same port and passes each connection on. For example, Blender becomes `https://10.77.0.130:3001`. For the VPN this is traffic to the server itself, so its isolation stays as it is. The port cannot be reached from the internet or the local network at all, whatever the cloud firewall says.
- **A new *Ports on the VPN* section** on the Containers page (administrators) lists these ports, shows whether something answers behind each, and adds or removes one. Use it for a container you started another way, such as a stack with `ports: ["127.0.0.1:3001:3001"]`.
- **Under the hood:** a small systemd socket per port (`adminpanel-vpnport-PORT.socket`, listening on the VPN address only) and `systemd-socket-proxyd`, part of systemd, running locked down. A ufw rule lets the VPN network in to that address and port. Removing the port removes all three. Uninstalling the panel removes them too.

### Fixed
- **A missing folder** given under *Volumes and folders* is now made before the container starts, as `docker run -v` would, after the usual checks. Before, Docker refused with "bind source path does not exist". The job says "Made the folder …".
- **Docker's real error** is shown: New container, Recreate and Remove used to show only Docker's last line ("See 'docker run --help'."), which hid the reason on the line before it. Now you see, for example, "port is already allocated" or "bind source path does not exist".
- **A start that fails** (a port in use, say) no longer leaves a half-made container behind that blocks the name for the next try.
- **A missing Docker Compose** is said plainly in the stack editor and on the Compose page, with the package to install. Before, the editor only showed "Run 'docker --help' for more information".

### Also new
- **Shared memory (MB)** in New container (`--shm-size`). Desktops in a browser, such as linuxserver.io's Blender, want 1024. **Recreate** now carries a container's shared memory over (it used to refuse such a container).
- **The Firewall page** says when containers publish ports on all addresses: ufw's rules do not apply to those, because Docker lets them in first. New container's help says the same.

### Under the hood
- **New root helper `adminpanel-vpnports`,** with the commands `list`, `add PORT BY`, `remove PORT` and `check`:
  - its sudo rule, self-check entry, postrm cleanup and build entry;
  - it refuses: no Quick VPN, the system's own ports (22, 80, 443, 8443), a port already on the VPN, and a port something already serves on all addresses (that would not be VPN only).
- **New routes:** `GET /api/containers/vpnports`, and `POST /api/containers/vpnports/add` and `/remove`, for administrators only (`roles.ADMIN_WRITE`), audited as `vpn_port_add` and `vpn_port_remove`.
- **`POST /api/containers/run`** takes `ip: "vpn"` per port and `shm_mb`. It refuses VPN only for UDP, without Quick VPN, or for a port already on the VPN, before anything starts.
- **`adminpanel-docker`:** new `docker_error()`, `make_missing()`, and `shm_mb` in `build_run`. `spec_from` carries `ShmSize`.
- **`adminpanel-stacks`:** `last_error()` picks the real line and recognises a missing Compose, and the list gives `compose`.
- **New `tests/test_vpn_ports.py`** covers:
  - the helper: the units it writes, ufw, refusals, list, remove, no VPN, no `systemd-socket-proxyd`;
  - Docker's error lines, missing folders, shared memory, the removed leftover container, Recreate's shared memory;
  - a missing Compose;
  - the routes and roles, New container's VPN only from start to finish, the audit log, and the pages.
- **No new packages:** `systemd-socket-proxyd` comes with systemd, `ss` with iproute2.
