**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.31.2_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: the release check finds bandit in the panel's virtualenv
- `tools/release-check.sh` only looked for `bandit` on the PATH, so it said "bandit is not installed" even when it was installed in the panel's virtualenv (`./.venv`). It now tries the virtualenv's Python first (`python -m bandit`), then the PATH, and skips the `.venv` folder when scanning.
- Nothing in the panel itself changes. A scan of the current source reports no medium or high findings.
