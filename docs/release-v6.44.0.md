**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.44.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Panel access on the phone, and an alert when the panel opens up again
- **On the phone (app 0.36.0):** the VPN screen shows **Panel access**: *Only through the VPN*, *Open to everyone* (with the port), or a change waiting to be kept. It is read only, like the rest of the screen. The firewall rules themselves never leave the server.
- **A new alert, "The panel is open to everyone again":** once **Allow only the VPN** was kept on a server, the panel remembers that this is what you want. If the panel's port is then open outside the VPN for 3 minutes, a warning is raised on the Alerts page, by email, chat and push, and in the phone's alert list. That happens, for example, after `sudo adminpanel-setup vpnonly off` on the console, or a rule added by hand or by another program. Tapping it opens the VPN screen. When the port is closed again, a calm "The panel is reachable only through the VPN again" follows.
- **Opened on purpose:** **Open to everyone again** on the web page makes the open port the wanted state, so it raises no alert. If the port was reopened some other way, the web page says so, and offers **Open to everyone** to make it official.

### Under the hood
- `network.py` remembers the choice (`vpn_only` in the panel database). It is set when the change is kept and cleared when the panel is opened from the page. The VPN status reports it as `vpn_only.wanted`.
- `vpnhealth.py` adds the alert `vpn-panel-open`. `mobileevents.py` maps it to `vpn_panel_open`.
- `mobilevpn.py` adds `panel_access` to `GET /api/mobile/v1/vpn` (contract section 25).
- Tests cover the alert and when it must not appear, the remembered choice, and the phone's answer, which never includes the rule text. The app's fixtures were regenerated.
