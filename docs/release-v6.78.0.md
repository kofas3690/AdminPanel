**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.78.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a stack's containers, its log, and Update
On the **Compose** page, each stack made in the panel now does more:

- **Its containers** are listed on its card, each with a dot for its state (green running, red stopped). Click one to open that container's own page: log, live use, console and settings.
- **Log (📄)** shows the log of every service of the stack together, in time order, each line marked with its service:
  - choose the last 100, 300, 1000 or 5000 lines, or all of it;
  - **Follow** shows new lines every 2 seconds;
  - **Times** shows when each line was written;
  - the search shows only the lines with your text, marked.
- **Update (⬇)** downloads the newest version of each service's image, then makes again only the containers whose image changed (`docker compose pull`, then `up -d`). Its progress shows as it goes.
  - Volumes and the stack's folders stay.
  - If a download fails, nothing is changed.
  - The compose file is checked again first, as before every deploy.

Like the rest of stacks, these are for administrators only, and every update goes in the audit log.

### Under the hood
- **`adminpanel-stacks`:**
  - the list gives each stack's containers (id, name, service, state, image), from one `docker ps -a`;
  - new `logs NAME [LINES [SINCE]]` (`docker compose logs --no-color --timestamps`);
  - new `update NAME`. It checks the file, runs `docker compose pull`, then `up -d --remove-orphans`, and stops before `up` when a download fails.
- **The sudo rule** adds `logs *` and `update *`.
- **New routes:** `GET /api/compose/stacks/logs` (with `tail` and `since`, returning `now`) and `POST /api/compose/stacks/update`, a job followed at `/api/containers/jobs/ID`. Both are covered by the administrators-only `/api/compose/stacks` rule.
- **New `tests/test_stack_logs.py`** covers:
  - the containers of each stack;
  - the log command and its refusals;
  - update: pull then up, a failed download changing nothing, and the file checked first;
  - the routes and roles, the audit log, the sudo rule and the page.
- **No new packages.**
