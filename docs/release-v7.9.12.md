**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.12_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Images, Volumes and Networks pages work with Podman
The second step after 7.9.11's Containers page. On a server with Podman and no Docker (RHEL, AlmaLinux and Rocky Linux, usually):

- **Images:** the list with sizes, digests and the containers that use each image; details; remove (still refused while any container, even a stopped one, uses the image); and both kinds of prune.
- **Volumes:** the list with sizes, links, who made each one and the containers that use it; create; remove. Podman refuses JSON for its disk use per volume, so the panel reads its table. Its container list shows where volumes are mounted rather than their names, so the names come from each container's own mounts.
- **Networks:** the list with address ranges, gateways and the containers on each one; create (with an address range and "internal"); remove. Podman's network details have their own layout and do not list containers, so the panel builds both. Podman's default network, `podman`, counts as built in like Docker's `bridge` and can never be removed. A network that any container names, even a stopped one, is never removed.

The Stacks and Docker cleanup pages still need Docker. On a Podman server they say so, and the self-check says which pages Podman runs.

### Under the hood
- `adminpanel-images`, `adminpanel-volumes`, `adminpanel-dnetworks`: choose the engine as `adminpanel-docker` does (7.9.11), and give Podman `/usr/sbin`. Each has small translations that only run with Podman.
- Two messages no longer say Docker where either engine is meant.
- New test: `tests/test_podman_pages.py`, with more real Podman 4.9.3 output in `tests/fixtures/podman`. The three helpers were also run here against a real Podman 4.9.3: every list, plus creating and removing volumes and networks, the refusals (in use, built in, an overlapping range, an image in use) and prune.
