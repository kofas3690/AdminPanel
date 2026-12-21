**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.66_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### The setup checklist on the phone (app 0.72.0)
The phone app 0.72.0 helps new users too:
- three welcome slides the first time it opens;
- a short tip the first time you open its main screens;
- **Set up this server** on its home screen.

This version gives the app the list: `GET /api/mobile/v1/setup`, the same items as the web panel's Overview (7.9.65), each with the app's own screen for it (backups, updates, Hang guard, Uptime, VPN) or the web panel's page. Asked from a phone, "Pair the phone app" is done. Anyone who may view can read it.

`features.setup`, contract section 49. Older apps simply do not show it.
