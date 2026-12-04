**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.97.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Docker disk
Docker keeps what it no longer uses until it is told to remove it: stopped containers, old images, volumes and build cache. A new tab under Services, **Docker disk** (administrators), shows how much space each of these takes and frees exactly what you tick.

- **The totals:** free space on Docker's disk, how much could be freed, and how much of that is volumes (data).
- **Stopped containers:** removed without their volumes, which stay.
  - Containers of a Compose project are left alone, because their stack would bring them back. The page says how many and points to the Compose page.
- **Images no container uses:** a stopped container counts as using its image. The size shown is what removing the image really frees (its unique size). An image becomes removable once its stopped container is gone, so press **Look again**.
- **Volumes no container uses:** **never ticked for you**, because their data is gone for good once removed.
  - A volume kept from a stack that was taken down says so.
  - Removing any volume needs the word **delete** typed.
- **Build cache:** everything no build is using now.

Ticking shows how much will be freed. **Remove** then takes each one in turn, as a job you can watch:
- each is checked again just before it goes, and one in use by then is skipped;
- nothing is ever forced;
- running containers, images any container uses, and networks are never touched.

At the end the job says how much was freed and how much is free now. Every cleanup is in the audit log (`docker_cleanup`), with how many of each went, the volumes by name, and the space freed.

This was built and checked against a real Docker Engine 29.9. That is how it was found that plain `docker builder prune` leaves most of the cache (it frees only the dangling part), so the page uses `--all`.

### Under the hood
- **New root helper `adminpanel-dockerclean`:**
  - `preview` reads it all from `docker system df -v`;
  - `clean` takes JSON on stdin and runs `docker rm` (without `-v`), `docker image rm`, `docker volume rm` and `docker builder prune -a -f`, never with `-f` on the others;
  - it has its own sudo rule, and is in the self-check and in the package's removal.
- **New `dockerclean.py`:** `GET /api/docker/cleanup` and `POST /api/docker/cleanup/run`. These are administrators only (`roles.ADMIN_ONLY`), never from a phone, and only one cleanup runs at a time.
- **The tab is on every Services page,** and the Images page links to it.
- **The package's removal now also takes away the free-space helper's sudo rule** (`adminpanel-freespace`), which it had missed.
- **New `tests/test_docker_cleanup.py`,** with Docker stood in for by the answers a real Docker Engine gave.
- No new packages.
