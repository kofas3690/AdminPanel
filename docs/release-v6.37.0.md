**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.37.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Quick VPN, a WireGuard VPN you set up with one button
At the top of **Networking → Configuration → VPN** there is now a **Quick VPN** card. It is the simple way to reach this server (and its panel) from your phone or laptop without leaving the panel open to the whole internet.

1. **Turn on the VPN.** The panel makes a private network that only your own devices can join (it picks a free `10.x.0.0/24`, starting at `10.77.0.0/24`, and never one that overlaps a network the server already uses), creates the server's key, starts the tunnel and opens its UDP port in the firewall. You never type a `wg` command.
2. **Add a device.** Give it a name and confirm the server's public address. The panel makes the device's keys and shows a **QR code** for the free WireGuard app on a phone, and a `.conf` file to import on a computer. The device's private key is shown once and is **never stored** on the server; closing the window wipes it from the page.
3. **See who is connected.** The list shows each device's address, whether it is connected right now, when it was last seen and its traffic. **Remove** takes a device off the VPN at once.
4. **Turn it off** again whenever you like. Doing so also removes the firewall rules it added.

Things it does for you, so you don't get caught out:

- It refuses to remove the device you are using, or to turn the VPN off, while you are connected through it. Both would cut you off.
- Every change goes through the same checks and the same automatic rollback as the advanced network editor.
- It tells you when the firewall is missing a rule, and when **Where people may sign in from** is on and does not include the VPN network (the panel would refuse VPN devices until you add it).
- It reminds you that cloud servers (AWS, Lightsail, Azure, DigitalOcean…) have a second firewall in the provider's own website, and the VPN's UDP port must be opened there too.
- Operators can look at the card. Only administrators can change anything. Every change is in the audit log (never the keys or configs).

**What it does not do yet:** it is a hub for your devices to reach **this** server. It does not yet let devices reach each other or other servers through it (that needs forwarding, planned for a later version), and it does not close the panel to the public for you. Once the VPN works, restrict the public port yourself.

### Fixed: "Generate a peer config" did nothing
The advanced editor's **Generate a peer config…** button asked the server's network helper for a command (`wg-peer`) that the helper never had, so it always failed. The command now exists. It makes the device's key pair and, optionally, a preshared key, builds the config file, and stores only the preshared key. The device's own private key is printed once and not kept.

### Fixed: options that looked available but did nothing
The advanced editor offers **Gateway** (forwarding and NAT) and **full tunnel**, and the peer generator offered "Everything". None of them was connected to anything in the helper, so ticking them silently changed nothing. They now say **not available yet** and are refused with a clear message instead of being ignored, and the generator no longer offers "Everything". The README no longer lists them as features.

### Under the hood
- `packaging/live/sbin/adminpanel-net`: new `wg-peer` command; key storing moved into one function shared by `wg-key` and `wg-peer`; clear errors for the gateway and full-tunnel options.
- `network.py`: new routes under `/api/network/vpn/easy` (`GET`, and `POST` for `enable`, `device`, `revoke`, `disable`).
- New `static/page/vpneasy.js`; `static/vpn.html` carries the card and the device window.
- `tests/test_vpn_easy.py` covers the helper (against a fake `wg`), the routes (against a stand-in helper) and the page wiring.
- No new package is needed: `wireguard-tools` is already recommended by the `.deb` and checked by `adminpanel-selfcheck`, and the QR code is drawn by the `qrcode` library the panel already ships.
