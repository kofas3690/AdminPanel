**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.17_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Podman containers as systemd services
On a server with Podman 4.5 or newer (RHEL, AlmaLinux and Rocky Linux 9 and 10, Fedora), the Run form on the Containers page has a new box, **Run it as a system service**, ticked by default. Such a container is run by systemd through Podman's Quadlet, the way Red Hat recommends:
- **At boot:** systemd starts it at boot (unless its restart policy is Never), and restarts it as its restart policy says. Before, a restart policy under Podman depended on `podman-restart.service`.
- **Its own service:** it is called `ap-NAME.service`, from the file `/etc/containers/systemd/ap-NAME.container`. The `ap-` keeps it apart from the system's own services. The file is readable by root only, because it holds the container's variables.
- **Outside the panel:** the container is started by systemd, not by the panel, so the panel's own sandbox never gets in its way.

**On the Containers page** such a container has a **Service** tag, and everything works as before, through systemd:
- **Start, Stop and Restart** start, stop and restart the service.
- **A stopped service** is still listed: Podman removes the container when its service stops, so the panel lists the service itself. Its details come from the service's file, and its log from the journal.
- **Remove** stops the service and deletes its file. Volumes and folders are kept, as with any container.
- **Limits and restart policy** are written into the service, so they stay after a restart or a reboot. Memory and CPUs also change at once on the running container.
- **Recreate and automatic updates** download the newer image and restart the service with it. If an automatic update's new container does not stay up, the old image is put back under its name and the service is restarted with it.

**If a service does not start**, the message gives the last lines of its journal, and nothing is left behind.

**The self-check** says whether containers can run as services, and names any of the panel's container services that failed.

Untick the box for a container that should be an ordinary one, as before. Docker servers are unchanged.

### Under the hood
- `adminpanel-docker`: `quadlet_text()` writes the `.container` file from the same checked arguments as `docker run` (`build_run()`). Values go into `PodmanArgs=` and `Exec=` with `$` and `%` doubled, because systemd would otherwise expand them; every value reads back exactly. The description is kept on a `# adminpanel-spec:` line, so changes rewrite the file. A stopped service is listed with the id `sha256("adminpanel-service:" + unit)`, which `known()` accepts, so the panel's routes need no new kind of id. `run` takes `"service": true`.
- `containers.py`: `RunSpec.service`. The Run form, the list and the details page show it.
- `adminpanel-selfcheck`: Quadlet and failed container services.
- New test: `tests/test_podman_services.py`. It checks the file, systemd's reading of every value, and the helper's start, stop, remove, limits and listing with stand-ins. The same code was also run against real Podman 4.9.3 with Quadlet's own generated units.
