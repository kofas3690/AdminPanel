**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.21.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Browser-tab icon is the distribution logo
- The icon on the browser tab (and in bookmarks) is now the logo of the Linux distribution the server runs, on every page including the sign-in page. It is the same logo the sign-in page and top bar show, including a file you put in `/etc/adminpanel/logos/`.
- If the system has no logo, the browser keeps its default icon. Browsers keep tab icons for a while, so after updating you may need to reload the page once or twice (or close and reopen the tab) to see the new icon.
- No new package, no setting changes, no API changes.
