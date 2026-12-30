**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.121_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## A new server name shows at once

After **Change hostname** on the Date & time page, the server had its new name, but the panel went on showing the old one after a page reload, until the panel was restarted.

- **Why:** the panel's service had `ProtectHostname=yes`, which gives it its own copy of the server's name, taken when it starts. Every page, email and alert used that copy, and so did the sudo helpers the panel starts.
- **Fixed:** the setting is gone, so the new name shows everywhere at once. The panel's account has no right to change the name itself; only its rename helper does, through sudo. The rest of the service's hardening stays. Servers with systemd older than 254 already ran without the setting.
- **Renaming twice in a row** now keeps `/etc/hosts` right. Before, the second rename left the first new name there, and sudo could say "unable to resolve host".
- **Self-check:** says so if the panel still has its own copy of the name (for example from a change of your own to the service).
- Updating restarts the panel, which is all this needs.
- New test: tests/test_rename_shows.py.
