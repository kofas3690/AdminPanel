**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.20.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Distribution logo for the phone app
- New read-only phone call `GET /api/mobile/v1/distro` (contract section 19, `features.distro`). It returns the short distribution name and, when the system has a logo, the image as base64 over the same pinned connection (SVG or PNG, at most 120 KB). With no logo it returns `null` and the app shows its own icon.
- It uses the same logo as the sign-in page and top bar (`distrologo.py`), including a file you put in `/etc/adminpanel/logos/`.
- The panel ships no distribution artwork. Needs phone app 0.23.0 to be displayed; older apps ignore it. No new package, no setting changes.
