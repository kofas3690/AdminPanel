**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.98.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: container log size limits
Docker keeps everything a container writes to its log until it is told otherwise, so one chatty app can fill the disk. The **Docker disk** page has a new section, **Container logs** (administrators):

- **Each container's log size,** its rotated files included, and its limit. "None: it grows forever" is marked.
- **A default for containers made from now on:** keep 10, 20, 50, 100 or 500 MB in 1 to 10 files, or no limit (Docker's default).
  - It is written into `/etc/docker/daemon.json`, keeping everything else there.
  - It is checked with `dockerd --validate` first, and if Docker refuses it, nothing changes.
  - The old file is kept as `daemon.json.adminpanel-bak`.
- **Restart Docker** (type *restart*) makes it use the new default now.
  - The page says first what that does: every container stops for a moment unless Docker's live restore is on.
  - It names the running containers that have no restart policy and would stay stopped.
  - Or leave it: the default is used from the next restart of Docker or the server.
- **Empty** clears one container's log now. Only its own log files inside Docker's folder are emptied; never a link, never anything else.
- **A container made before keeps its old setting** until it is made again. **Recreate** on its page gives it the new default. For a stack, take it down and deploy it.

### Fixed: Recreate and automatic updates with log limits
Docker writes the daemon's default log limits into every new container's settings. Recreate (and so automatic updates) refused any container with log options, so once a server had a default limit, every new container could no longer be recreated or updated by itself.

Now `max-size`, `max-file` and `compress` are carried over to the new container. Other log options (such as `mode`) are still refused and named.

All of this was checked against a real Docker Engine 29.9:
- what a daemon default does to new containers' settings;
- `dockerd --validate`;
- a Recreate of a container with limits.

### Under the hood
- **`adminpanel-dockerclean` has new commands:** `logs`, `emptylog ID`, `setlogs SIZE|- FILES` and `restartdocker`, each with its own sudo rule.
- **`adminpanel-docker`:** a container's description for Recreate carries `log_opts`. New container accepts them too, checked the same way.
- **New routes** under `/api/docker/cleanup/logs`: `GET`, `POST /empty`, `POST /default` and `POST /restart-docker`. These are administrators only, never from a phone, and audited as `docker_log_empty`, `docker_log_default` and `docker_restart`.
- **New `tests/test_docker_logs.py`.** `tests/test_container_page.py` now checks that other log options are still refused.
- No new packages.
