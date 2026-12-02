**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.83.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: start an app from a template
**Containers → From a template** lists 15 well-known apps, most of them from linuxserver.io:

- **Desktop apps:** Blender, Firefox, LibreOffice
- **Development:** code-server
- **Media:** Jellyfin, qBittorrent
- **Files:** Nextcloud, Syncthing
- **Tools:** Heimdall, Uptime Kuma, Vaultwarden, Grafana
- **Web:** nginx
- **Databases:** PostgreSQL, MariaDB

Choosing one fills in the New container form. You read it, change what you like, and press Start as usual. Nothing is downloaded until then.

- **Folders** go under `/srv/apps/NAME` (missing ones are made, as in 6.81.0), and they follow the name while you change it. A folder you edited by hand is left alone.
- **PUID and PGID** come from your own account (or the first ordinary account), so the app's files belong to you. **TZ** is this server's time zone.
- **Passwords** that an app wants, such as code-server's `PASSWORD` or the database root password, are made at random in your browser. The server never makes or sends one. Copy them before you start: afterwards only their names are shown.
- **Ports** keep their usual number when it is free. One that is taken here (listening, published by another container, or on the VPN) moves to the next free number, and the form says so. 22, 80, 443 and 8443 are never suggested.
- **Who can reach it:** a database is on *this machine only*. An app's own page is on *VPN only* when Quick VPN is set up; otherwise it is on all addresses, with a warning saying what that means.
- **Shared memory** is 1024 MB for the desktop apps (Blender, Firefox, LibreOffice), which need it.
- A template already running here says so, and the second copy gets its own name, ports and folders.

The templates are built into the panel and do nothing beyond what the New container form can do. No privileged mode, devices or system folders are used, and the Docker helper checks them exactly like a container you fill in yourself.

### Under the hood
- New `apptemplates.py` holds the catalog. `GET /api/containers/templates` returns each template with this server's PUID, PGID and time zone, its ports moved off numbers in use, its listen choice, and which containers use its image. It is for administrators only (`roles.ADMIN_ONLY`).
- `static/containers.html` and `static/page/containers.js` add the picker (search, grouped by kind, app logos when they are on) and fill the form; `addPort`, `addVol` and `addEnv` take starting values.
- New `tests/test_app_templates.py`: every template passes the route's and the Docker helper's checks, plus ports, listen choices, passwords and roles.
- No new packages.
