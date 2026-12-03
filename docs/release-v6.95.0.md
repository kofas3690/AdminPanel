**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.95.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: container and stack backups on the phone
This version is for AdminPanel Mobile 0.54.0. The app can now show the backups of a container or a stack, back one up now, and put one back. In the web panel, backups are for administrators, because a container's data can hold passwords and putting one back writes as root. So on the phone they are only for **an administrator on a full (not read-only) phone**.

What a phone gets:
- **Each container's and stack's backups,** newest first, with their sizes, and whether the backup place can be reached.
- **The schedule** set on the Backups page (6.94.0): whether this one is in it, when it runs, how many are kept, and its last results. A failed scheduled backup says why.
- **Back up now**, with or without stopping it while it is copied, followed as a job until it is done or failed.
- **Put back**, after the container's or stack's name is typed. What is there now is moved aside, not deleted, as on the web.

Deleting a backup and changing the schedule stay in the web panel.

### Under the hood
- **New `mobilecbackups.py`**, contract section 39 in `docs/mobile-api-v1.md`:
  - `GET /api/mobile/v1/container-backups`, for all of them or `?kind=...&name=...` for one;
  - `POST /container-backups/run` `{kind, name, stop}` and `POST /container-backups/restore` `{file, confirm}`, each with an Idempotency-Key;
  - `GET /container-backups/jobs/{id}` to follow one.
- **A new capability and feature, both `container_backups`.** The capability is true only for an administrator on a full phone.
- **Audit log:** `phone_container_backup` and `phone_container_restore` with the phone, besides the web's own entries. These, and `container_backup` and `container_restore`, now have names on the phone's Activity screen.
- **New `tests/test_cbackups_v1.py`**, with real sign-ins and paired phones through the whole app. It records 9 answers for the app (`*_695`).
- No new packages.
