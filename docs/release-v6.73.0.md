**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.73.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: make volumes and networks, in the same Portainer-style pages
The **Volumes** and **Docker networks** tabs now look like the Containers page: a count strip that filters, sort chips, a search and one card per item.

**Volumes**
- **The count strip:** Total, In use, Unused.
- **Each card shows:**
  - its size;
  - **which containers use it**, by name;
  - when it was made;
  - its Compose project, and who made it in the panel;
  - whether it is an anonymous volume, the kind Docker makes by itself.
- **Sort by** Name, Size (largest first) or Age.
- **New volume:** an empty local volume. Choose it under *Volumes and folders* when you start a new container.
- **Removing** is as before: only an unused volume can be removed, after you type its name.

**Docker networks**
- **The count strip:** Total, In use, Unused, Built in.
- **Each card shows:**
  - its address range;
  - the containers attached;
  - whether it is **internal**, with no way out to the internet;
  - its Compose project, and who made it in the panel.
- **New network:** a bridge network on which containers reach each other by name. Choose it under *More, Network* when you start a new container.
  - **Address range:** optional. It must be private (10.x, 172.16–31.x or 192.168.x), from /16 to /29, and not overlap another network's.
  - **Internal:** optional, for something like a database that must never reach the internet.
- **Removing** is as before: never a built-in network or one in use.

Making a volume or network is open to administrators and operators, like removing one. Each one is in the audit log.

### Under the hood
- **`adminpanel-volumes`:**
  - new command `create NAME BY`;
  - its list also gives each volume's containers (from `docker ps -a`), when it was made, its Compose project, and who made it.
- **`adminpanel-dnetworks`:** new command `create NAME BY RANGE|- yes|no`, for a bridge network only, with no other drivers or options. Its list also says who made each network and when.
- **The sudo rules** allow exactly these.
- **New routes:** `POST /api/volumes/create` and `POST /api/dnetworks/create`.
- **Shared styles and pieces:** the Portainer-style parts are now shared by the three pages, in `static/dockercards.css` and `static/dockercards.js`.
- **New `tests/test_docker_create.py`** covers:
  - the volume list's containers;
  - both `create` commands;
  - nine kinds of refusal for networks, among them an overlapping range, a public range, `/8` and a built-in name;
  - five bad volume names;
  - the routes (viewers refused), the audit log, the sudo rules and the pages.
- **The console test is steadier:** `tests/test_containers_console.py` now waits for the console to close by itself before the test connection goes. On a slow machine, for example right after a package build, it could fail with `CancelledError` under Python 3.14. That stopped the 6.72.0 release check. Nothing in the panel itself changed.
- **No new packages.**
