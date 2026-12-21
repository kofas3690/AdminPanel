**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.59_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Maintenance during updates, on the phone (app 0.71.0)
The phone app's **Maintenance** screen gains **During updates**: the same three switches as the Alerts page's (7.9.58). Each says when a window is on for it now. A window started by an update says so.

Anyone who may view can read them. Administrators on a full phone change them, and every change is in the audit log with the phone's name.

For the app: `GET` and `POST /api/mobile/v1/maintenance/auto` (Idempotency-Key, capability `maintenance`), `features.maintenance_auto`, contract section 48. Older apps simply do not show it.
