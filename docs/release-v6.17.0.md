**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.17.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Sign-in page shows the logo of the system it runs on
- The sign-in page now shows the logo of the Linux distribution installed on the server (Ubuntu, Debian, Linux Mint and so on) inside the dial mark, and says "Sign in to manage this Ubuntu server". Only the short distribution name is shown before sign-in, never the version.
- The panel ships **no** distribution artwork. It uses the logo files the system already has (icon themes, `desktop-base`, the `LOGO=` entry of `/etc/os-release`). To use a particular image, put `<id>.svg` or `<id>.png` (for example `ubuntu.svg`) in `/etc/adminpanel/logos/`; that file wins. With no logo found, the panel's own dial mark is shown, as before.
- New module `distrologo.py` with two read-only routes, `/api/distro` and `/api/distro-logo`. Only `.svg` and `.png` files up to 300 KB are served, with a sandboxing content-security policy.
- Package: `desktop-base` is now suggested (it carries the Debian logo), and `adminpanel-selfcheck` reports whether a logo was found (a note, never a failure).
