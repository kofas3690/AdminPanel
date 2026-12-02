**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.88.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: automatic updates, with rollback
**Containers → Automatic updates** (administrators): tick the containers and stacks to keep up to date, and choose a time of day and how long to watch each update (90 seconds by default).

Every day at that time, the panel asks each image's registry for a newer version, as **Check now** does. Then, for each ticked one that has a newer image:

- **A container:** the newest image, with the same settings (as Recreate). The new container is then **watched**. If it stops, restarts, or reports unhealthy in that time, or its health check never passes, it is removed, and the old container is renamed back and started, exactly as it was.
- **A stack:** pull, then `up -d`, then its containers are watched. If one breaks, every service whose image changed gets its previous image back, and the stack runs as before.

**After a rollback:** the update is **held**. It is not tried again for the same version, only when the registry has yet another one, or when you press **Try again**. While it is held it is an alert on the Alerts page, in email or chat, and on the phone (`container_update_rolled_back`). An update that worked is a phone event (`container_auto_updated`).

**Run now** does the same at once. **Last runs** lists what was updated, rolled back or skipped, and why: stopped, gone, part of a stack, or held.

**Not updated automatically:**
- Stopped containers and stacks.
- A container that belongs to a Compose project: tick its stack instead.
- An image pinned to a digest. One pinned to a version tag only gets newer builds of that tag.

### Under the hood
- **The Docker helper:** new `autoupdate ID BY SECONDS` (30 to 600) for a running container. It is Recreate plus `watch`, and exits with code 4 after a rollback. Recreate itself behaves as before.
- **The stacks helper:** new `autoupdate NAME SECONDS`. It records each service's image, runs pull and `up -d`, then `watch_stack`. On a failure it re-tags the previous images and runs `up -d` again (exit code 4).
- **The sudo rules** allow both commands.
- **New `autoupdate.py`:**
  - The daily run, checked every 5 minutes against this server's clock. When switched on after today's time, the first run is tomorrow.
  - `plan`, `run_once`, the held rollbacks, the last 50 results, and the alerts and phone events.
  - Routes `GET /api/containers/autoupdate` for anyone signed in. `PUT …/settings`, `POST …/run` and `POST …/release` (Try again) are for administrators only (`roles.ADMIN_WRITE`).
  - Audited as `container_auto_update`, `container_auto_update_settings` and `container_auto_update_release`.
- **New `tests/test_auto_update.py`.** Contract section 7 lists the two new phone events.
- No new packages.
