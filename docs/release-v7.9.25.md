**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.25_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Open buttons in the phone app
The phone app (0.57.0) gets the same **Open** buttons for containers as the web panel's Containers page. The panel works out the buttons, so the web and the phone always agree.

**What the panel sends:** the container list and a container's details now give `open` for each running container: one `{port, host, scheme, vpn}` for each published TCP port.
- **A port on all addresses:** `host` is empty, and the phone opens it at the address it reaches the panel at.
- **A port on the Quick VPN only:** it opens at the VPN address, marked (VPN).
- **A port on 127.0.0.1 only:** it has no button, because the phone cannot reach it.
- **https or http:** https for container ports 443, 8443 and 9443 (not code-server's 8443), else http.

A stopped container has no buttons. An older app ignores the new field.

### Under the hood
- `mobilecontainers.py`: `open_links()` (the same rules as `theme.js` `apOpenLinks`), in `GET /api/mobile/v1/containers` and `GET /api/mobile/v1/containers/{id}`.
- New test: `tests/test_mobile_open_links.py`. It also wrote the answer that the app's own test uses (`containers_list_7925`).
