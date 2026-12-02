**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.75.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Images page in the style of Portainer
The **Images** tab now looks like the Containers, Volumes and Docker networks pages.

- **The disk line** says how much space images use, and how much removing the unused ones would free.
- **The count strip:** Total, In use, Unused, Dangling. Click one to show only those.
- **Sort by** Name, Size (largest first) or Age, and **search** by name, id or container.
- **One card per image**, with each image shown once even when it has several names (for example `nginx:1.27` and `nginx:latest`):
  - its size, when it was made, and all its names;
  - **which containers use it**, by name. A stopped container counts, because Docker keeps its image.
- **Details (ⓘ)** opens the image's facts:
  - the system it is built for and its number of layers;
  - what it runs, the ports it offers and its data folders;
  - its variables, with secret-looking values hidden;
  - its labels and digests.
- **Start a container (▶)** opens *New container* on the Containers page with that image already filled in. For administrators.
- **Download an image** (administrators): type a name such as `nginx:1.27`. The download's progress shows by parts, as on the Containers page, and carries on if you leave the page.
- **Removing:**
  - **Remove (🗑)** works on an image no container uses. An image with several names loses all of them, never forced.
  - **Prune dangling images** removes nameless leftovers of updates, as before.
  - **Remove all unused images** (administrators) removes every image no container uses. They are downloaded again when needed.
- **On the Containers page,** the image list in *New container* now offers every name of every image.

Every removal and prune goes in the audit log.

### Under the hood
- **`adminpanel-images`:**
  - its list groups the names of each image (`tags`) and adds `used_by`, `created_at`, and the disk use from `docker system df`. The fields other pages already read stay as they were.
  - new command `inspect ID`;
  - new command `prune-unused` (`docker image prune -a`);
  - `remove` refuses an image a container uses before asking Docker, then takes off each name. It never uses `--force`.
- **The sudo rule** allows exactly these.
- **New routes:**
  - `GET /api/images/inspect`, for every role;
  - `POST /api/images/prune-unused`, for administrators only (`roles.ADMIN_WRITE`).
- **Unchanged:** removing one unused image and pruning dangling ones stay open to operators.
- **Downloads** use the Containers page's job (`/api/containers/pull`).
- **New `tests/test_images_page.py`** covers:
  - names grouped, containers per image, times and disk use;
  - hidden secrets in inspect;
  - remove: refused while in use, every name taken off, never forced;
  - prune-unused;
  - the routes and roles, the audit log, the sudo rule and the pages.
- **No new packages.**
