**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.61.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: update a server from the Servers page
A server that is behind now has an **Update now** button when it is also on the remote list (`adminpanel-setup add-host`, same address). It does two steps on that server:
1. It refreshes the package lists.
2. It installs all the updates, AdminPanel included.

Both run as that server's own update job, through the bridge. The row shows *Refreshing the package lists…*, then *Installing the updates…*, with the last lines it printed. At the end it says *Updated to 6.61.0*, or why it failed. The work runs on this server in the background, so you can close the page.

**Off until you allow it, on each machine:**

```bash
sudo adminpanel-setup remote-updates on      # or: off, show
```

This adds one sudo rule. It lets the bridge account run only the panel's update helper, with only `update` and `upgrade`, never install or remove. `remote-disable` and removing the package delete it.

**Before you can use it:** a machine needs 6.61.0 or later for this, so update each one once on its own panel (or with apt), then run the command above there.

**Who can do what:**
- Only administrators can start it, and they must type the server's name.
- Operators can watch it.
- Each start, finish and failure is in the audit log.

**When something goes wrong:**
- A failed refresh stops before anything is installed.
- If the server stops answering for two minutes, the row says so. Its own update may still be running.

### Under the hood
- `actions.py`: `start_updates()` and `updates_job()`.
- `bridge.py`: the new operations `updates.start` and `updates.job`.
- `remote.py`: `POST /api/remote/updates` (administrators, typed name) and `GET /api/remote/updates`.
- `fleet.py`: `remote_match()`.
- `fleet.js` and `app.css`.
- `adminpanel-setup remote-updates`, `postrm`, `docs/REMOTE.md`.
- Tests: `tests/test_remote_updates.py`. `tests/test_vpn_only.py` now checks that the setup help reaches the vpnonly line, instead of a fixed line count.
