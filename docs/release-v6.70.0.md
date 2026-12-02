**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.70.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: start containers and download images from the panel (Portainer-style, step 2)
On the Containers page, administrators now have two new buttons:

- **New container** starts a container from an image, like `docker run -d`. You choose:
  - the image (with a list of the ones already here) and an optional name;
  - the **restart policy**, from *Unless stopped* (the default, which also covers a reboot) to *Never*;
  - **published ports:** the port on this machine and the port in the container, tcp or udp, optionally *this machine only* (127.0.0.1);
  - **volumes and folders:** a name is a Docker volume, made if it does not exist; a path is a folder on this machine; either can be read only;
  - **environment variables;**
  - the **network**, a **memory** and **CPU** limit, the **user**, and the **command**. Quotes keep spaces together, but no shell runs it.

  The image is downloaded first if it is not here, and the page follows the progress. When the container starts, its details open.
- **Download an image** pulls an image and shows the progress as it comes.

A stopped container also gets a **Remove** button. You have to type its name to confirm. Its named volumes are kept.

### What can never be asked for
Access to Docker is the same as root, so the root helper accepts only the settings above. There is no way to ask for:
- privileged mode, extra capabilities or devices;
- the host's processes or users;
- Docker's own socket;
- any system folder. `/`, `/etc`, `/root`, `/boot`, `/proc`, `/sys`, `/dev`, `/run`, `/usr`, `/var/lib/docker`, `/opt/adminpanel` and the like cannot be mounted. Nor can anything inside them, a folder that holds one of them (such as `/var` or `/opt`), or a link that leads to one.

Each container made this way carries the label `adminpanel.created-by` with the panel account. Each download, start and removal is in the audit log.

Starting, downloading and removing are for administrators only. Operators can still start, stop and restart existing containers.

### Under the hood
- **`adminpanel-docker`** has three new commands:
  - `pull IMAGE`;
  - `run`, which reads the description as JSON on standard input, checks every field, and builds the `docker run` words itself;
  - `remove ID`, only when the container is not running.
- **New routes:** `POST /api/containers/pull`, `/run` and `/remove`, and `GET /api/containers/jobs/ID`. Downloads and starts run as jobs, because a large image can take minutes. `/run` refuses any setting it does not know.
- **New `tests/test_containers_run.py`** checks:
  - the `docker run` words for a full description;
  - every refusal: privileged, capabilities, devices, twelve system paths, a link to `/etc`, an image name that is an option, bad ports, names, variables and networks;
  - that a running container is not removed;
  - that operators are refused;
  - the jobs, the typed name and the audit log.
- **No new packages.**

Coming next: a console into a running container, then creating volumes and networks, and a stack editor.
