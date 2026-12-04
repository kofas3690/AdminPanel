**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.96.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: change a container's limits and restart policy
A container's **Settings** tab starts with **Limits and restart** (administrators). It changes these at once, while the container runs. Nothing is recreated or restarted.

- **Memory (MB):** the most it may use. One app that leaks memory can then no longer take the whole server's.
- **CPUs:** such as 0.5, 1 or 2: the share of the processors it may use.
- **Restart:** never, after an error (with at most N tries if you like), always unless stopped by hand, or always.

Leave a box empty to keep it as it is.

**Good to know:**
- **A limit can be raised or lowered, not removed.** Docker cannot take a limit away from a container (setting 0 changes nothing), so the page says so instead of pretending.
- **A memory limit below what it uses now is refused.** The kernel would stop it for running out of memory. Choose more, or stop it first.
- **The swap limit is set with it, to twice the memory,** as `docker run --memory` does. Docker needs both changed together.
- **A container of a Compose project is left alone.** Its file would put the old values back at the next deploy. The page says to set `mem_limit`, `cpus` and `restart` in the file.
- **A container started with `--rm`** cannot get a restart policy, and the page says so.
- **Recreate and automatic updates keep the new values.**
- **Each change is in the audit log** (`container_limits`), with what was asked, and why when it was refused.

This was checked against a real Docker Engine 29.9: what `docker update` accepts, refuses and ignores.

### Under the hood
- **The Docker helper has a new command,** `limits ID MB|- CPUS|- RESTART|-`. It checks the server's memory and processors, reads what the container uses now (`docker stats`), and then runs `docker update`. A sudo rule is added for it.
- **New route `POST /api/containers/limits`** `{id, memory_mb?, cpus?, restart?, restart_max?}`, for administrators only (`roles.ADMIN_WRITE`, so never from a phone).
- **New `tests/test_container_limits.py`.** It covers the helper with Docker stood in for, that Recreate carries the values over, the route, roles and the page.
- No new packages.
