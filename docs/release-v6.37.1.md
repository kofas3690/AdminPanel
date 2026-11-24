**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.37.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Quick VPN: safety fixes
Quick VPN (6.37.0) was put through a safety test: real WireGuard tunnels between isolated test networks, built from the configs the panel itself produces, plus hostile input against the server's network helper and the API. The VPN itself held up. Strangers get no answer at all. Wrong keys and wrong preshared keys get nowhere. A device cannot pretend to be another device. A removed device, and a stolen copy of its config, are locked out at once. The test also found the problems below, and this release fixes all of them.

- **Devices reach this server and nothing else.** On a server where IP forwarding is switched on and the firewall does not drop forwarded traffic (LXD, libvirt, a router setup, or ufw turned off can leave it like that), a VPN device could reach your other devices and the private network behind the server. The VPN now carries a routing rule that refuses anything arriving on it that is not for this server itself, whatever the forwarding switch and the firewall say. The panel and the server's own addresses stay reachable.
- **Your password and 2FA code are asked again** to turn the VPN on and to add a device, as pairing a phone already did. A new device is a new way into the server, so a stolen session alone can no longer create one.
- **Your browser keeps each change.** Quick VPN used to confirm its own changes. Now, like every other network change in the panel, a change undoes itself after two minutes unless your browser confirms it can still reach the panel. The page confirms on its own as soon as the answer arrives, and a device's QR code is only shown once it has been kept.
- **60 devices really fit.** Every device's preshared key counted towards a limit of 40 stored keys meant for unused drafts, so only 39 devices could be added. Keys in use no longer count. When a change is kept, the keys it stopped using are deleted straight away (for example a removed device's preshared key), instead of a week later.
- **The advanced editor leaves Quick VPN alone.** The advanced editor saves the whole VPN list from its draft, so a draft opened before you removed a device in Quick VPN could bring that device back. The server now ignores what any draft says about Quick VPN's interface. The editor shows it as "Managed by Quick VPN", and the name `adminvpn` is reserved.
- **Operators and viewers** could see, through the VPN status, whether the administrator-only sign-in address list is on. Now only administrators see that.
- **The downloaded config** (it holds the device's private key) is released from the browser tab's memory right after the download.
- **A port typed with an unusual digit** (for example ²) made the network helper fail with a Python error. Ports now accept only 0 to 9 and get a clear message otherwise. This also affects the advanced editor.

**If you turned Quick VPN on with 6.37.0:** the card shows **Add the protection**. Press it once. The protection is also added with your next device change.

**After upgrading, on the server:** `ip rule show` should list `from all iif adminvpn lookup 7077`, and `ip route show table 7077` should show `unreachable default`.

### Under the hood
- `packaging/live/sbin/adminpanel-net`: an `isolate` setting for one VPN interface, written to its `.network` file as a `[RoutingPolicyRule]` (incoming interface, table 7077, priority 77) and a `[Route]` of type `unreachable` in that table. The key limit counts only keys no applied setting uses. `confirm` deletes the keys the kept change stopped using. Endpoint ports must be ASCII digits.
- `network.py`: Quick VPN changes are applied with a 120-second rollback timer and kept by the page (`POST /api/network/confirm`). Turning on and adding a device use the same password-and-code check as phone pairing. There is a new `POST /api/network/vpn/easy/protect`. `POST /api/network/apply` keeps Quick VPN's interface as it is on the server.
- `static/page/vpneasy.js`, `static/vpn.html`, `static/page/vpn.js`: password and code fields, keeping each change, the protection button, the read-only `adminvpn` row, and releasing downloaded configs.
- `tests/test_vpn_easy.py` covers every fix, and undoing any one of them makes it fail.
