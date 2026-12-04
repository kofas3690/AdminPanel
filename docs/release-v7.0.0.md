**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.0.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the copy to another server on the phone
The copy of the backups to another server (6.99.0) can now be watched and started from the phone app (0.55.0), by administrators on a full phone. In the app, **Backups** has a new row, **Copy to another server**. It shows:
- where the backups go (user, server, port and folder), whether the daily copy is on and at what hour, and the other server's key fingerprint;
- the last ten copies: when, who started them, what was sent and removed there, how long it took, and why one failed;
- a warning when the last copy failed, or when there has been no good copy for two days.

**Copy now** starts a copy at once, after a confirmation, and the phone follows it line by line until it ends.

Setting it up stays in the web panel: the server, trusting its key after comparing the fingerprint, the key line for the other server, the hour, on and off. The phone never receives the key or the key line.

The `backup_offsite_failed` alert on the phone opens the Backups screen.

The version is now **7.0.0**. Nothing was removed and nothing changes for an existing install; phone API version 1 keeps working as before.

### Under the hood
- **New `mobileoffsite.py`:** `GET /api/mobile/v1/offsite`, `POST /offsite/run` (Idempotency-Key) and `GET /offsite/jobs/{id}`. The capability and feature `offsite` are true only for an administrator on a full phone. Audited as `phone_offsite_copy`, besides the web's own `offsite_copy`.
- **Phone API contract:** new section 40. Section 7's event list now gives `backup_offsite_failed` its own target (`backup`) and screen (`backups`), as the panel always sent it.
- **New `tests/test_offsite_v1.py`**, which also records the app's test fixtures.
- `mobileoffsite.py` is added to the package's module list. No new programs are needed; `rsync` is already installed with the package since 6.99.0.
