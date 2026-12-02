**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.77.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a page for each container, and Recreate
Clicking a container on the **Containers** page now opens its own page, like Portainer's. It has a header with the app's logo, its state and image, and the buttons **Stop/Start**, **Restart**, **Recreate** and **Remove**. The page has five tabs:

- **Overview:** when it started or ended and how (exit code, out of memory), restarts and their policy, health, command, user, host name, network, published ports, limits, the disk it uses, and its id.
- **Log:**
  - choose the last 100, 300, 1000 or 5000 lines, or all of it;
  - **Follow** shows new lines as they come, every 2 seconds;
  - **Times** shows when each line was written, in your local time;
  - **Wrap** wraps long lines;
  - the search shows only the lines with your text, marked;
  - **Download** saves what is shown as a `.log` file.
- **Live use:**
  - CPU, memory, network in/out, disk read/write and processes;
  - two graphs of the last 10 minutes, sampled every 5 seconds, only while the tab is open.
- **Console** (administrators): the shell inside the container, as before, now with more room.
- **Settings:** ports, storage (folders and volumes), networks with addresses and MAC, variables (values for administrators only, and secrets always hidden) and labels.

The tab you are on is kept in the address, such as `#log`, so a link or a reload opens the same tab.

**Recreate** (administrators) is Portainer's *Recreate* with *Pull the latest image*:
- The newest version of the container's image is downloaded, with its progress shown. If it is the same as the one the container already has, nothing is changed.
- If there is a newer one:
  1. the container is stopped and set aside;
  2. a new one is made from the new image, with the same name, ports, folders, volumes (anonymous ones too, so no data is lost), variables, restart policy, limits, network, user, command and labels;
  3. the old container is removed. Its volumes stay.
- A container that was stopped stays stopped.
- **If the new container does not start** (for example, a port is taken), it is removed and the old one is put back as it was.
- **Only settings the panel can carry over exactly** are recreated. A container with anything else is left alone, and the page says why: privileged mode, devices, extra capabilities, a fixed address, several networks, an entry point of its own, `-it`, log options and the like. A Compose container is recreated by its project, with *Pull images* then *Apply* on the Compose page.
- A container started from New container can always be recreated, unless it mounts a system folder that New container refuses, such as `/etc/localtime`.
- The old image is kept. Remove it on the Images page when nothing needs it.

Every recreate goes in the audit log.

### Under the hood
- **`adminpanel-docker`:**
  - `logs ID [LINES [SINCE]]`: the line count is 100, 300, 1000, 5000 or all, and SINCE is in whole seconds. A long log is still cut to its last part.
  - new `recreate ID BY`. It reads the container and its image (`spec_from`), refuses anything it cannot carry over, and passes the rest through the same checks as New container (`build_run`, which now also takes the container's own labels). Then it pulls, stops, renames, runs, and removes the old container, or puts it back if the run fails.
- **The sudo rule** adds `recreate *`.
- **Routes:**
  - `GET /api/containers/logs` takes `tail` and `since` and returns `now`;
  - new `POST /api/containers/recreate`, a job for administrators only (`roles.ADMIN_WRITE`);
  - `GET /api/containers/inspect` also gives the logo.
- **Pages:** the new page is `static/container.html` and `page/container.js`. The details, console and log moved there from the Containers page. A job that already ended no longer opens anything when you come back to the Containers page.
- **New `tests/test_container_page.py`** covers:
  - what is carried over (only the container's own variables and labels, ports, folders, volumes and limits);
  - 17 kinds of refusal;
  - the recreate steps with Docker stood in for: no newer image, a recreate, a failed start that puts the old container back, a stopped container, and a refused one;
  - the log arguments, the routes and roles, the audit log, the sudo rule and the page.
- **No new packages.**
