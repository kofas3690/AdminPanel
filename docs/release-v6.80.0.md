**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.80.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: update alerts for containers
Once a day the panel asks each image's registry (Docker Hub, GitHub's ghcr.io, lscr.io and others) whether there is a newer version of the image every container runs, like Watchtower or Diun, but without changing anything. You choose when to update.

- **How it checks:** only the image's *digest* is asked for (a small HEAD request), so nothing is downloaded and Docker Hub's download limit is not touched. Docker kept the digest each image had when it was downloaded, and the panel compares the two.
- **On the Containers page:**
  - a line says how many containers have a newer image, and when the last check ran;
  - **Check now** asks again (operators and administrators, at most once every two minutes);
  - **Check every day** switches the daily check off and on (administrators);
  - a new **Updates** count in the strip shows only those containers;
  - each such card says **Update available** (the registry has a newer version) or **Newer image here** (it is downloaded already, but the container still runs the old one).
- **On a container's page:** a note above the tabs says so, and tells you what to do:
  - most containers: press **Recreate**;
  - a Compose container: use **Update** on its stack, or *Pull images* then *Apply*.
- **On the Compose page:** a stack's card shows **1 update** (or more), and its containers with a newer image get ⬆. **Update** (⬇) brings them up to date.
- **On the Images page:** **Newer version** or **Newer one here** on the images such containers use.
- **Alerts:** each container with a newer image is an alert on the Alerts page and in email or chat, once per container. It also goes to the phone (`image_update`, which opens its Containers screen). After a Recreate or a stack Update, the alert and the tags go away at once.
- **What it cannot check:** some containers show no tag, and the line counts those it could not check (hover over it to see why):
  - images that need a password (private registries);
  - images that were built on this machine;
  - containers pinned to one version (`name@sha256:...`, which never changes);
  - checks while there is no internet.

### Under the hood
- **New module `imageupdates.py`:**
  - it does the registry conversation (an anonymous token when asked, one https redirect such as lscr.io to ghcr.io, and the digest from the HEAD answer or, failing that, worked out from the manifest);
  - it compares digests and keeps the results in `data/image-updates.json`. Results older than 8 days are not shown;
  - the daily check starts a few minutes after the panel does;
  - it adds `alerts.image_update_alerts` and `mobileevents.classify` → `image_update`.
- **`adminpanel-images`:** the list now gives each image's registry digests (`docker images --digests`).
- **Routes:**
  - `GET /api/containers/updates`, for everyone signed in;
  - `POST /api/containers/updates/check`, for operators and administrators;
  - `POST /api/containers/updates/settings`, for administrators only (`roles.ADMIN_WRITE`);
  - checks and the switch are audited (`image_updates_check`, `image_updates_checked` with how many it found, `image_updates_settings`).
- **The lists carry an `update` field:** containers, a container's details, a stack's containers (and `updates` per stack), images, and the phone's container rows (`update`: `update`, `downloaded`, `current`, `unknown`, `pinned`, `local` or empty).
- **New `tests/test_image_updates.py`** covers:
  - image names;
  - the registry conversation, with the network stood in for: Docker Hub's token, a redirect, a registry without HEAD digests, a missing name, a private registry, no network;
  - all six statuses;
  - alerts and phone events, switching off, results that are too old, forgetting after Recreate or Update;
  - the routes and roles, the audit log, the lists and the pages.
- **No new packages.**
