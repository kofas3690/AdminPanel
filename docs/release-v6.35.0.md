**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.35.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: delete a backup copy from the phone
The phone app (0.31.0) can delete one backup copy, for example a damaged one. Because a deleted copy is gone for good, this is **off by default**.
- New switch in the web panel (Backups, Phone): **Let administrators delete backup copies from the phone app**. It is separate from the restore switch. Only an administrator on a full phone gets the new capability `backup_delete`; an unreadable switch means off.
- New call `POST /api/mobile/v1/backups/{name}/delete`: the body repeats the copy's name, it needs an Idempotency-Key, and the panel refuses (409) when it is the only copy, when a backup or a check is running, or when the destination is not connected.
- Audit: **Backup copy deleted** (`backup_delete`) with the phone and request ID, and **Phone backup deletion switched** (`backup_phone_delete`). Feature flag `backup_delete`; see section 24 of the phone API contract.
- New test `tests/test_backup_delete_v1.py`.
