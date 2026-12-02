**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.69.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Containers page grows (Portainer-style, step 1)
The first step of a container manager in the style of Portainer, built into the panel. This step only reads; the actions are still start, stop and restart.

- **A dashboard at the top.** It has cards for:
  - **Containers:** running, stopped and paused.
  - **Images, Volumes and Networks:** how many of each, with how much disk they use and how much could be freed, and links to their tabs.
  - **Docker itself:** version, storage driver, data folder, CPUs and memory.
- **Live CPU and memory** for each running container in the list, with a bar for memory against its limit. It updates every 5 seconds while the page is open and pauses while the tab is hidden.
- **A filter** by name, image or port, and **All / Running / Not running**.
- **Click a container's name for its details:**
  - **Status:** state and health, the last health check, when it started or ended, and the exit code in words (ended normally, killed, out of memory).
  - **Settings:** restarts and restart policy, its Compose project, the command, which user it runs as, its limits and its disk use.
  - **Warnings:** a container that runs privileged, and any extra powers (capabilities) it was given.
  - **Ports:** what is published, and on which addresses.
  - **Networks:** with its addresses.
  - **Storage:** volumes and folders, read-only or read-write. A container with nothing mounted is flagged: its files are lost when it is removed.
  - **Environment, labels and the log.**
- **Secrets stay on the server.** The helper never sends the value of an environment variable whose name looks like a secret (`PASSWORD`, `TOKEN`, `KEY`, `SECRET` and the like), or the password inside an address such as `postgres://user:password@db`. Besides that, only administrators see any values; operators and viewers see the names.

Coming next: running a new container from an image, pulling images, a console into a container, creating volumes and networks, and a stack editor.

### Under the hood
- **`adminpanel-docker` has three new commands, `overview`, `inspect ID` and `stats`.** All three only read. `inspect` takes only a full container id that Docker itself lists, and prints only the fields the page shows, with control characters and colour codes removed. The sudo rule allows exactly these three.
- **New routes:** `GET /api/containers/overview`, `/inspect?id=` and `/stats`.
- **New `tests/test_containers_dash.py`** runs the helper on made-up Docker answers. It checks that no secret value leaves the helper, the masked address, the ports, networks, mounts and health, and that a bad or unknown id is refused. It also covers the routes (administrators see values, others only names), the sudo rule and the page.
- **No new packages:** Docker is suggested already (`docker.io`).
