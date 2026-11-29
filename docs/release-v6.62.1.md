**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.62.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: update all behind, on the Servers page
When two or more servers are behind and can be updated from here, the Servers page shows **Update all behind (N)**. These are servers on the remote list with `remote-updates on`. Type *update all* to confirm, and they are updated one after another, each the same way as Update now.
- **While it runs:** the page says *Updating 2 of 3: hub*, each row shows its own progress, and the single Update now buttons are hidden.
- **It stops at the first server that fails,** says why, and does not start the rest.
- **Stop after this server** ends it once the current one is done.
- **It runs on this server,** so you can close the page. Opening it again shows where it is.
- **Who:** only administrators can start or stop it. The audit log has the start, each server, and the end.

The phone app (0.45.1) has the same in Fleet overview, through each server itself.

### Under the hood
- `remote.py`: `POST /api/remote/updates/all` (administrators, typed *update all*), `POST /api/remote/updates/all/stop` and `GET /api/remote/updates/all`.
- `fleet.js`, `fleet.html`, `docs/REMOTE.md`.
- Tests: `tests/test_remote_updates.py`. It covers all three done, a failure in the middle, stop after the current one, and a server already being updated.
