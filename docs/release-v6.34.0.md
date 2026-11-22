**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.34.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: check a backup copy from the phone
Since 6.33.0 the panel tests one copy a day. Now the phone app (0.29.0) can test a copy on demand and shows what the checks found.
- New call `POST /api/mobile/v1/backups/{name}/check`: reads one copy right through (nothing is extracted or sent to the phone) and answers `{ok, entries}` or, for a damaged copy, `{ok: false, error}`. It needs the same right as starting a backup (operators and administrators on a full phone), an Idempotency-Key, and only one check runs at a time. It is recorded the same way as the web page's Check button, so a good result clears the "backup copy is damaged" alert.
- Every copy in the phone API now says when it was last checked and whether it was fine (`checked`: `{t, ok}`, or none).
- Audit: **Backup copy checked** (`backup_check`), with the phone and request ID. Feature flag `backup_check`; see section 23 of the phone API contract.
- New test `tests/test_backup_check_v1.py`.
