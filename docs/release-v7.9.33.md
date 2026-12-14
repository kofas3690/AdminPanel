**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.33_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Update all from the phone
The phone app (0.61.0) has **Update all** on its Containers screen, for administrators on a full phone (capability `container_update_all`). It updates every container and stack with a newer image, one after another, in the same safe way as the daily automatic update (6.88.0).

**How each one is updated:**
- It gets the newest image.
- The new one is watched for a while (the web's Automatic updates setting, 90 seconds unless changed).
- If it stops, restarts or turns unhealthy, the old one is put back as it was. That update is then held, and is an alert until the registry has yet another version.

**What is skipped**, each with the reason:
- a stopped container;
- a scheduled job in the middle of its run (a job waiting for its next run is made again without being started, 7.9.26);
- an update that was rolled back before.

**Rules:**
- It shares the lock with the daily run, so the two never overlap.
- It does not count as the day's run.
- It uses the last check for newer images. With no recent check it says to check first.

**The phone endpoints:** `POST /api/mobile/v1/containers/update-all` starts it, with an Idempotency-Key. `GET /api/mobile/v1/containers/update-all` gives its progress, readable by anyone who may view: what is being updated now, of how many, each result with why, and what was skipped. The daily run shows there too.

**Records:** the audit log has `phone_container_update_all` (with the phone) for the start, and `container_update_all` for each update. Each success is the `container_auto_updated` event ("NAME was updated").

### Under the hood
- `autoupdate.py`: `run_once(all_now=True)`, `everything()` and `progress()`.
- `mobilecontainers.py`: `update_all()` and `update_all_progress()`. `mobileapi.py`: the feature and capability. The contract, section 35.
- New test: `tests/test_mobile_update_all.py`. It runs the real automatic-update loop with stand-ins for the helpers, and records the app's fixtures (`*_7933`).
