**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.107_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Newer versions of a container's image

Since 6.80.0 the panel says when a container's own tag has a newer build (Update available, then Recreate). It could not see newer *versions*: a container on nginx:1.29.3 was never told that 1.29.4 was out. Now it is.

- **Containers page:** a container whose image has a newer version shows **New version 1.29.4**. Clicking it lists the newest **fix** (1.29.4, the same version), **newer minor version** (1.30.0) and **new major version** (2.0.1), each with its date and a **Change to** button.
- **Change version** makes the container again on that version with the same settings (ports, folders, variables, limits...), watches it for a minute and puts the old one back if it stops, restarts or fails its health check. Its volumes and folders are kept. A major version asks you to read its release notes and have a backup first.
- **Which images:** Docker Hub's and LinuxServer.io's (lscr.io/linuxserver), with a version tag such as 1.29.3, 1.29, v2.1.0 or 1.29.3-alpine. Newer versions keep the same shape and ending: 1.29.3-alpine only moves to -alpine tags, and a release candidate (-rc1) is never offered for a plain version. LinuxServer.io build numbers (-ls123) count. Only versions built for this server's processor are offered. A container on latest is covered by Update available, as before.
- **Not changed here:** a container of a stack (change its version in the stack's file), a container service (Podman), or an image pinned to one build.
- **Who:** administrators, on the web and on a full phone (app 0.76.23). Docker Hub is asked at most once in six hours per image; Check now asks again.
- New helper command: `adminpanel-docker version ID BY TAG` (sudo rule added). New module: containerversions.py. Contract section 57. New test: tests/test_container_versions.py.
