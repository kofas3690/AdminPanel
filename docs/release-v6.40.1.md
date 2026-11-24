**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.40.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: a VPN change from a page left open could fail with a misleading message
While a window such as **Add a server** or **Add a device** is open, the VPN card stops refreshing so it does not redraw under your typing. Left open for a long time, the browser could end up holding a dead connection to the panel, for example after the panel was upgraded or the laptop's VPN went quiet. Pressing **Create join code** then failed with "The connection dropped. If the change went through, it undoes itself in two minutes unless you press Keep changes". The request had never left the browser, so that message was wrong.

Now every Quick VPN change first checks, within 8 seconds, that the panel can be reached from the page; the check also opens a fresh connection. When it cannot reach the panel, nothing is sent and the page says so: "The panel can't be reached from this page right now (is your VPN connected?). Nothing was changed. Reload the page and try again." If you were signed out in the meantime, it takes you to the sign-in page. The old message about Keep changes now appears only when the change was really sent and the connection broke afterwards.

This covers turning the VPN on or off, adding a device or a server, joining, removing and Repair.

### Under the hood
- `static/page/vpneasy.js`: `reachable()` is called at the start of `change()`.
- `tests/test_vpn_easy.py` checks that every change asks first. A browser test with a dead connection showed nothing is sent and the right message appears; one with a change cut off after sending still gets the Keep-changes message. Removing the check makes both fail.
