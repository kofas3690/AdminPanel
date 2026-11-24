**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.40.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: join a VPN with the WireGuard config file
**Add a server** on the hub has always offered **Download as a WireGuard config** next to the join code. A server can now join with that file too. Under **Or join another server's VPN**, either paste the config's text into the box or press **Choose a .conf file…**, then enter that server's password and 2FA code and press **Join**. The result is exactly the same as with the join code.

The file is checked by the same rules as a join code, plus a few of its own. It is refused, with the reason, when it:
- runs commands (`PreUp`, `PostUp`, `PreDown`, `PostDown`). The panel never runs anything from it, and a config made by Add a server has none.
- has more or fewer than one `[Peer]`, or a section other than `[Interface]` and `[Peer]`.
- is missing the private key, the hub's public key, the preshared key or the Endpoint.
- sends all traffic through the VPN (`AllowedIPs = 0.0.0.0/0`), or its AllowedIPs leave out the VPN's /24.
- has no IPv4 Address, or an address that is the hub's, the network's or the broadcast address.

Lines such as `DNS`, `MTU` and `PersistentKeepalive` are ignored; a joined server always keeps the link open every 25 seconds. The page reads a chosen file in the browser and refuses anything without an `[Interface]` section or larger than 4,000 characters. Like the join code, the config holds the new server's private key: it goes only to this server's join call, and the audit log notes only that a config was used (`source: config`), never its contents.

### Also
- A join code or config whose hub address is inside the VPN itself (such as `10.77.0.1`) is now refused with a clear reason. The joining server could never reach it. This matches the 6.38.3 rule for devices.

### Under the hood
- `network.py`: `read_conf` turns a config into the same fields as a join code and passes them through `read_join`, so both paths share every check. The `join` field now takes up to 4,000 characters.
- `static/page/vpneasy.js`, `static/vpn.html`: the file chooser and the wording.
- `tests/test_vpn_easy.py`: joining with a config gives the same server as joining with the code; 14 kinds of bad config are refused before any key is stored. Removing the command check or the VPN-address check makes a test fail.
