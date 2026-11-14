**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.5.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Volumes** (a tab in the *Services* group, after *Images*). Lists the Docker volumes on this machine, which hold the data of containers such as a database's files, with their size and whether a container uses them. A volume that no container uses can be **removed**, but removing a volume deletes its data for good, so the page asks you to **type the volume's name** to confirm. A volume a container still uses cannot be removed here, and nothing is ever forced. Removals are recorded in the audit log.

### Security note
- Access to Docker is the same as root, so the new root helper, `adminpanel-volumes`, is narrow. It accepts only `list`, `remove` and `check`, with exact sudo rules. A volume is named by its Docker name, which must be one Docker itself lists. Removal is plain `docker volume rm`, never `--force`, so Docker itself refuses a volume a container still uses. It cannot prune, create volumes, read what is inside a volume, or touch containers or images. The panel also checks the typed name before it calls the helper. The remote-management account (Servers page) does **not** get these rules.
