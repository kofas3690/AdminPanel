**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.13_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: starting containers with Podman
On RHEL 10, starting a container from the Containers page failed with "creating network namespace ... unshare network namespace: operation not permitted".

The panel's service runs with extra hardening (`RestrictNamespaces`, `ProtectHostname`, `ProtectControlGroups` and more), and every program it starts inherits it, sudo and root included. Docker never ran into this, because its own service creates containers. Podman has no service of its own: the command itself makes the container's namespaces and cgroups, and the hardening forbids exactly that.

Now, on Podman, every command that changes a container runs as a short service of its own through `systemd-run`, outside the panel's sandbox, as Docker's service does: run, start, stop, restart, remove, update, the console and pulling images. The panel's hardening stays as it is, and the commands that only read (the list, details, logs, stats) still run directly. A container's own monitor process (conmon) is never stopped with that short service. With Docker, nothing changes.

### Under the hood
- `adminpanel-docker`: `engine_cmd()` builds the command line. On Podman, anything that is not a read goes through `systemd-run --quiet --wait --collect --pipe --service-type=exec -p KillMode=process` (`--pty` for the console), with the helper's PATH.
- `tests/test_podman.py` checks which commands go through `systemd-run` and which do not, with a stand-in that records how it was called.
