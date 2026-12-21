**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.67_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The new look on the web panel
The web panel now looks like the phone app's new look (app 0.73.0), in both the dark and the light theme:

- **Colours:** purple is the main colour, with teal and an ember orange beside it. The dark theme is near-black charcoal, and the light theme a soft off-white.
- **Glass:** cards, tables, graphs and forms are see-through with a light edge, over three soft coloured lights behind every page.
- **Bars and menus:** the top bar, the menu at the side, the Session menu, the page tours and the sign-in box are frosted glass. They are the only parts that blur what is behind them, so scrolling stays smooth on slower machines. On a phone the side menu is solid, so the page under it does not show through.
- **Buttons:** rounder; the main button on each page is purple with a soft glow, and so is the open page in the menu and the chosen time range on the Dashboard.
- **Dials and bars:** teal to purple, with a purple glow in the dark theme.
- The server's logo in the top bar sits on a small glass tile.

All 63 pages were checked in Chrome at desktop and phone width, in both themes: no errors, and nothing wider than a phone screen.

## Under the hood
- `static/app.css`: one new block at the end, "7.9.67: the new look". It sets the colours for both themes (`--panel` is see-through, `--panel2` stays solid for menus, tips and sticky headers), adds `--panel-solid`, `--btn-bg`, `--bar-bg`, `--primary`, the three lights (`body::before`), and the glass rules.
- Test `tests/test_web_look.py`.
