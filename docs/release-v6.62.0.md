**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.62.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: update a server from the phone
With phone app **0.45.0**, **Fleet overview** has an **Update now** button on a server that runs an older AdminPanel. You type the server's name to confirm. The server then works through two steps by itself:
1. It refreshes its package lists.
2. It installs its updates, AdminPanel included.

The card shows how it is going and ends with *Updated to 6.62.0*, or why it failed. You can close the app: the server carries on.

**How it works:**
- **Each server updates itself,** through its own update job (the same one as on its Software updates page). Nothing goes through another server, so no SSH bridge or `remote-updates` is needed.
- **Who:** operators and administrators on a full phone. Viewers and read-only phones only see the state.
- **Approvals:** if a server makes installing updates approval-only for phones, the button becomes **Ask for approval** instead, as on the Updates screen.
- **When AdminPanel is installed, the panel restarts.** The install keeps running, and the result is read from the job afterwards, so the phone still learns how it ended.
- **A failed refresh installs nothing.**
- **The audit log** has each start, finish and failure, with the phone.

### Under the hood
- New `mobileselfupdate.py`: `POST` and `GET /api/mobile/v1/panel-update/run`. `GET /panel-update` gains `host`, `can_update`, `needs_approval` and `run`. The feature is `panel_update_run` (contract section 32).
- Tests: `tests/test_selfupdate_phone.py` (fixture `panel_update_run_662`); `tests/test_selfupdate.py` knows the new fields.
