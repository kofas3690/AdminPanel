**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.12.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Housekeeping
- Removed five unused imports and one unused variable in the phone-app modules (`mobile.py`, `mobiletemp.py`, `mobileapprovals.py`, `chatalerts.py`). Nothing changes for you; the code is just tidier and a source check (`pyflakes`) is now clean for them.
- No new package, no setting changes, and the phone app needs no update.
