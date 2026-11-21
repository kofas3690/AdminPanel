**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.23.2_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: two tests failed on a normal (non-root) server
- `tests/test_maint_v1.py` ended a maintenance window in the same second it began, which the panel (correctly) records as cancelled. The test now waits a second first.
- `tests/test_presets_temp_v1.py` runs the root helper, which only trusts files owned by root. As a normal user it now reports "skipped" instead of failing; run it with `sudo ./.venv/bin/python tests/test_presets_temp_v1.py` to include it.
- The release checklist's missing-module hint now says `./.venv/bin/pip install <name>`.
