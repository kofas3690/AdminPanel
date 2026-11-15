**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.7.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed
- **Kernel settings page layout.** The table was wider than the window on normal screens, so the *Change* column (the Set and Forget buttons) was cut off and needed sideways scrolling. The setting names now wrap only when they have to, the description column gets more room, and the table fits a normal window.
