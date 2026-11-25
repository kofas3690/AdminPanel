**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.49.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the apt instructions on a minimal server
A minimal Debian or Ubuntu has no `gpg`, so the first step of *Install from the APT repository* stopped with `sudo: gpg: command not found`. The step now installs `gnupg`, `curl` and `ca-certificates` first.

### Under the hood
- `docs/INSTALL.md` only; the test checks the order. No change to the panel itself.
