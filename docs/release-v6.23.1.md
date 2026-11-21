**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.23.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: the release checklist on a normal server
- The commit-author check compares the e-mail address only, so `kofi` and `Kofi` both pass.
- The panel tests run with the panel's own virtualenv when one is found (`$VIRTUAL_ENV`, `./.venv`, `~/.venv`), so they no longer skip for a missing `pyotp` or `fastapi`.
- `tests/test_presets_save.py` needs root; run as a normal user it now reports "skipped" instead of failing. Run it with `sudo` to include it.
