**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.52.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Servers page shows which servers are behind
Each server's AdminPanel version is compared with the newest one known here: the highest version any listed server runs, or a newer one this server's own update check found (6.51.0).
- A line above the list says how many are behind, for example *2 of 4 servers run an older AdminPanel than 6.52.0*, or that all run the newest.
- An older server gets a **Behind** mark and a **How to update** link. The link opens that server's own **Software updates, AdminPanel itself** section, which shows the exact command for it.

A server that is down, has a changed certificate, or answers with something that is not a version is never marked. Versions compare as numbers, so 6.10.0 is newer than 6.9.9. Nothing is updated from this page: each server keeps its own administrators.

### Under the hood
- `fleet.py`: `behind_marks()`; `GET /api/fleet/hosts` adds `newest`, `behind` (a count), and `behind` on each row.
- `static/fleet.html`, `static/page/fleet.js`.
- Tests: `tests/test_fleet_versions.py`.
