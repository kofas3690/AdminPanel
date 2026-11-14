**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.2.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Images** (a tab in the *Services* group, after *Compose*). Lists the Docker images on this machine with their size, age and whether a container uses them. Old images pile up and use a lot of disk space, so you can **Remove** an image that no container uses, or **Prune dangling images** (untagged leftovers, usually from updates) in one step; the page shows how much space was freed. An image a container still uses cannot be removed here, and nothing is ever forced.

### Security note
- Access to Docker is the same as root, so the new root helper, `adminpanel-images`, is narrow. It accepts only `list`, `remove`, `prune` and `check`, with exact sudo rules. An image is named by its 64-letter id, which must be one Docker itself lists. Removal never uses `--force`, so Docker itself refuses an image a container still uses, and `prune` removes only dangling images, never tagged images, containers or volumes. Removals and prunes are recorded in the audit log. The remote-management account (Servers page) does **not** get these rules.
