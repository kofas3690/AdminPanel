**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.85.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the whole LinuxServer.io catalog as templates
**Containers → From a template** now lists every image LinuxServer.io maintains, about 200 more apps, after the panel's own 15. A **kind** menu (Games, Media Servers, Programming, Remote Desktop...) and the search help you find one.

Each app fills in the New container form with the settings from its LinuxServer.io instructions, the same way as the panel's own templates (6.83.0):

- **Ports** keep their usual number when it is free. One that is taken moves to the next free number.
- **Folders** go under `/srv/apps/NAME`, named after the folder inside the container (`/config` becomes `/srv/apps/emby/config`). A folder marked `:ro` in the instructions is filled in as read only.
- **Variables:** PUID and PGID are yours, and TZ is this server's. A password-like variable (`*_PASSWORD`, `*_KEY`, `*_TOKEN`) with a placeholder value gets a new random password made in your browser.
- **Shared memory** (`shm-size`) is filled in where the instructions ask for it, as they do for every desktop-in-a-browser app.
- **What is optional** (more ports, folders, variables, a graphics device for video) is listed under the form in words. You add what you need.

A few apps can't work without something the form deliberately doesn't offer. Examples:
- privileged mode: `kasm`
- the host's network: `plex`, `homeassistant`
- a capability: `NET_ADMIN` for `wireguard` and `swag`
- a device: `/dev/dvb`
- Docker's own socket

These apps are shown faded with what they need. Clicking one explains why and links to its instructions; set it up as a stack in the Compose tab if you trust it. Deprecated images are left out. An app that one of the panel's own templates already covers (Blender, Jellyfin, code-server...) is shown once, as the panel's own.

**Where the list comes from:** the package carries a copy of LinuxServer.io's list, so nothing is downloaded just to show the templates. **Update the list** downloads the newest one from `api.linuxserver.io`. It is kept, and used instead of the copy, until the next update. A list that can't be read, or has fewer than 20 usable images, is refused, and the one in use is kept.

### Under the hood
- **New `lsiocatalog.py`:**
  - `trim` keeps only the fields that are used.
  - `convert` turns one image into a template: its required ports, folders, variables and shm-size; its `needs`; and its optional `extras` in words.
  - `refresh` downloads the newest list: at most 8 MB, with a 25 s time limit.
- **The built-in copy** is `/usr/share/adminpanel/lsio-catalog.json`, made from each image's `readme-vars.yml` the way LinuxServer.io's own API makes it. `tools/lsio-catalog.py` refreshes it from the API before a release.
- **Routes:**
  - `GET /api/containers/templates` adds the catalog's templates (`source: "linuxserver.io"`, `needs`, `extras`) and `lsio` (`count`, `updated`, `source`).
  - New `POST /api/containers/templates/refresh`, for administrators only, audited as `lsio_catalog_refresh`.
- **Image names:** `lscr.io/linuxserver/x`, `ghcr.io/linuxserver/x` and `linuxserver/x` count as the same image for "Already here".
- **Tests:** `tests/test_app_templates.py` now checks that every catalog image either passes the route's and the Docker helper's checks unchanged, or is marked with what it needs. It also checks the refresh with good, bad, too large and unreachable answers.
- **Also fixed:** the Containers page's alert line no longer stops on an unexpected answer.
- No new packages.
