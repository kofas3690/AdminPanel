**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.11.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: command presets for the phone app
You decide which quick commands the phone may run. Write them in `/etc/adminpanel/presets.json` (root-owned); the phone lists them and runs one **by name**. It can never type a command.
- A new root helper, `adminpanel-presets`, re-reads the file each time and runs the stored command directly: no shell, 25 seconds at most, output cut at 4 KB.
- A file that is not owned by root, or a program others can write to, is refused.
- Operators and admins can run presets; `"admin_only": true` limits one to admins. Read-only phones can only look.
- One preset at a time. Every run is in the audit log with the phone and request ID.
- A first preset, `check-disk`, is installed only if you have no presets file yet.

### New: temporary read-only access
An admin on a full phone can make a QR that gives another phone **read-only** access for 15 minutes, 1 hour or 24 hours. It ends by itself and can be revoked at once. The QR works once for 10 minutes; at most 3 temporary accesses exist at a time; every step is audited.

Details: [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), sections 16 and 17. The capabilities answer now has `presets` and `temp_access` features and `presets_run` and `temp_access` capabilities.

### Good to know
- No new package is needed. `adminpanel-selfcheck` now checks the presets helper and its sudo rule.
- Older app versions keep working and simply do not show the new screens.
