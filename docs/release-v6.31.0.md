**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.31.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: browse and restore backups from the phone (off by default)
- On the Backups page there is a new tick box, **Let administrators browse and restore copies from the phone app**. It is **off** until you turn it on. Only administrators on a full phone get it; phones with read-only access and operators never do.
- With it on, the phone app (0.28.0) can look inside a copy, search it, restore chosen files or a whole copy, and delete restored folders.
- A restore only copies files into the protected restored-folders area, exactly like the web page. It never touches live files, and the phone cannot download what it restored: putting a file back is still done on the server's console.
- Every restore and delete from a phone is written to the audit log with the phone and request ID; changing the tick box is audited too. The phone API contract has a new section 22.
- New phone calls: `GET /backups/{name}/files`, `POST /backups/{name}/restore`, `GET /restores`, `POST /restores/{folder}/delete`; new module `mobilerestore.py` and switch module `backupphone.py`.
- New test `tests/test_restore_v1.py`.
