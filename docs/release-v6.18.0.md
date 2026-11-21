**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.18.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Distribution logo in the top bar
- The logo of the Linux distribution (the same one the sign-in page shows since 6.17.0) now also sits at the left of the top bar, next to your user name and the server name, on every page.
- If the system has no logo, the top bar looks exactly as before. Put `<id>.svg` or `<id>.png` in `/etc/adminpanel/logos/` to choose the image yourself.
- Long server names are now shortened with an ellipsis instead of pushing the layout. No new package, no setting changes, no API changes.
