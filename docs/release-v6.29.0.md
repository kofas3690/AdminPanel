**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.29.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: what a backup leaves out and how its size changes, for the phone app
For the phone app 0.27.0 (Backups screen).
- `GET /api/mobile/v1/backups` now also says which folders backups leave out (the standard tool and cache folders, and the ones you chose in the web panel) and gives the sizes of the last ten successful copies.
- It says when the newest copy is much bigger than usual (at least twice the median of the earlier ones and at least 50 MB more), the kind of jump that a hidden editor folder caused on the test server.
- Read only. Older phone apps ignore the new fields; an older panel simply lacks them.
- The root helper's `status` now reports its built-in skip list, so the phone and the panel never disagree about it. New test `tests/test_mobile_backup_trend.py`; contract section 12 updated.
