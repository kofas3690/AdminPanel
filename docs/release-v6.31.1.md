**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.31.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Tidy: unused imports removed
- Removed the 16 imports that nothing used (in `aging.py`, `audit.py`, `auth.py`, `autoupdates.py`, `create_user.py`, `diskusage.py`, `enroll_2fa.py`, `fs.py`, `images.py`, `ipallow.py`, `logins.py`, `packages.py`, `paneladmin.py`, `storage.py`, `volumes.py` and the `adminpanel-aging` helper). Nothing changes for users.
- `tools/release-check.sh` now reports no unused-import warning. The imports in `app.py` stay on purpose: each one registers a router.
