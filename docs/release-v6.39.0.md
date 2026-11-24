**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.39.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Quick VPN status in the phone app
The phone app (0.34.0 and newer) can now show the server's Quick VPN: whether it is on, which devices and servers are connected right now and when each was last seen, and anything that is wrong with it (a closed UDP port, forwarding switched off, missing protection rules, a joined server that never connected), with the web page that fixes it. The device you are holding is marked **This phone** when it is connected through the VPN.

It is **read only**. Turning the VPN on, adding a device or a server and making a join code stay on the web panel, because each one asks for your password and 2FA code again and hands out keys.

Every role can see it, as on the web page. The answer never holds keys (not even public ones), the sign-in address list or firewall rule text.

### Under the hood
- New route `GET /api/mobile/v1/vpn` (`mobilevpn.py`), built from the same status code the web VPN page uses (`network.easy_view`), so the phone and the page always agree. Contract: `docs/mobile-api-v1.md`, section 25. The capabilities answer has `features.vpn`.
- `tests/test_vpn_v1.py` checks the hub, member, off and unavailable answers, every warning in the web page's order, odd values, the 250-entry limit, a failing status read, and that no key or administrator-only setting leaves the server. It also writes the answers the app's tests read.
