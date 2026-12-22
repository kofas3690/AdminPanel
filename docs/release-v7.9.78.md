**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.78_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Fixes for the release check

- **`test_panel_port.py` failed when run as a normal user.** It runs `adminpanel-setup` in a temporary folder, but one step that may make a new certificate still pointed at `/etc/ssl`, which only root may write. Now every path it uses is inside the temporary folder. The panel itself was not affected.
- **A failing test now shows its FAIL lines.** Before, the release check showed only a failing test's last four lines, and those were often checks that passed. Now it shows the first lines that failed, and the test's last line.

Nothing changes on a server: this release touches only the tests and the release check.
