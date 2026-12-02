**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.76.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: app logos on the Docker pages
Cards on the **Containers** and **Images** pages, and the **Stacks** on the Compose page, now show the logo of the app when it is a known one: Jellyfin, nginx, PostgreSQL, Portainer, Pi-hole, Home Assistant, Nextcloud, Vaultwarden, Gitea, Sonarr and thousands more. Other cards keep the drawn icon.

- **Where the logos come from.** The panel ships no logos. They come from the open [dashboard-icons](https://github.com/homarr-labs/dashboard-icons) catalog (Apache License 2.0; each logo belongs to its project). Each logo is downloaded from GitHub the first time a page needs it, then kept on this machine.
- **How a logo is picked.** From the image's name: `lscr.io/linuxserver/jellyfin:latest`, `jellyfin/jellyfin` and `ghcr.io/…/jellyfin` all get Jellyfin's. Common renames are known too, such as `pihole/pihole` → Pi-hole, `vaultwarden/server` → Vaultwarden, `postgres` → PostgreSQL and `node` → Node.js.
- **Choosing a logo by hand.** Give a container the label `adminpanel.icon=NAME`, using a name from the catalog. In a stack:
  ```yaml
  labels:
    adminpanel.icon: jellyfin
  ```
- **Your own logo.** Put a PNG in `/etc/adminpanel/container-logos/NAME.png`. It is used before the catalog, and also when logos are switched off.
- **On or off.** Administrators have a **Show app logos** switch next to *New container*. When it is off, nothing is downloaded and the drawn icons show.
- **With no internet,** the cards show the drawn icons, as before.

### Under the hood
- **New module `containericons.py`:**
  - **The catalog's list of names** (`tree.json`) is kept in `data/icons`. It is fetched again in the background once a week.
  - **The logos:** only PNG files are fetched and served, never SVG, which could carry scripts. Each must start like a real PNG and be at most 512 KB, and its name must be in the catalog. A failed one is tried again after an hour.
  - **Each logo is served** with `nosniff` and a `sandbox` content policy.
- **New routes:**
  - `GET /api/containers/logo/NAME.png` and `GET /api/containers/logos`, for everyone signed in;
  - `POST /api/containers/logos`, for administrators only (`roles.ADMIN_WRITE`), and audited.
- **The container, image and stack lists** now carry an `icon` field. The Docker helper passes the `adminpanel.icon` label on.
- **New `tests/test_container_logos.py`** covers:
  - 13 image names and their logos;
  - the catalog and PNG downloads, with the network stood in for;
  - a non-PNG refused, and names outside the catalog never fetched;
  - the local folder, and the switch;
  - the routes and roles, the audit log, the lists and the pages.
- **No new packages.**
