**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.38.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: your other servers join the VPN with a code
Quick VPN now connects servers as well as phones and laptops, in the style of Tailscale. One server runs the VPN (the hub: the one your devices can reach from the internet), and your other servers join it with a one-time code. A server that joins needs no open port and no public address. It connects out to the hub, so it works behind a home or office router too. Your devices can then open its panel at its VPN address.

1. **On the hub**, in **Networking, Configuration, VPN**, choose **Add a server**. Give it a name, enter your password and 2FA code, and copy the join code. Like a device's QR code, the join code is shown once and is not kept: it holds the new server's keys.
2. **On the other server**, same page, under **Or join another server's VPN**: paste the code, enter that server's password and 2FA code, and press **Join**.
3. It shows as connected on the hub within a few seconds. From your phone or laptop on the VPN, its panel is at an address such as `https://10.77.0.129:8443/` (the Servers list links to it).

**What can reach what:**
- Devices reach the hub and every joined server.
- Servers reach the whole VPN.
- **Devices never reach each other**, so one lost phone cannot attack another person's laptop.
- **Nothing in the VPN reaches anything beyond it**: not the hub's local network, not the internet through the hub.
- **Nothing outside reaches into the VPN.** A machine on the hub's local network cannot push packets into it, even by faking a VPN address.

These rules hold whatever the server's IP forwarding switch and firewall say. They were checked with real tunnels: a hub, two devices, a joined server, and a private network behind the hub.

**How it works.** The hub passes traffic on for its VPN interface only. IP forwarding is switched on for `adminvpn` and not for the server's other network cards. That is set at boot too, through `/etc/sysctl.d/60-adminpanel-vpn.conf`. A ufw rule (`ufw route allow in on adminvpn out on adminvpn`, marked "adminpanel vpn relay") lets the relayed traffic through ufw's default "drop forwarded traffic". Four routing rules (priorities 74, 76, 77 and 78) decide what may go where. When the last server is removed, forwarding and the firewall rule go away again.

**Also:**
- Room for **120 devices and 120 servers**. Devices get addresses .2 to .127, servers .129 to .254.
- The card **warns and offers Repair** when something switched forwarding off for the whole server, when the firewall rule is missing, or when the routing rules are not active.
- **Upgrading from 6.37:** the VPN's files get the two new rules (74 and 78) with your next change. Until then the card shows **Repair**; press it once.
- **A server without AdminPanel** can join too. The join window offers **Download as a WireGuard config** for `wg-quick`.
- **Joining is fully undoable.** Press **Leave the VPN** on the server, or **Remove** it on the hub. To come back it needs a new join code.
- **Containers on the hub** (for example Docker) cannot reach the VPN. That is part of "nothing from outside the VPN gets into it".
- **Only paste join codes you made on your own hub.** A join code links your server into that VPN.

### Fixed
- If the VPN card ever failed to draw, the page hid the error and stayed on "Loading…". Errors now show (the panel's own tests found this).

### Under the hood
- `packaging/live/sbin/adminpanel-net`:
  - A VPN interface can have a Quick VPN role (`hub` or `member`) and a `relay` (the servers' /25).
  - The routing rules are written by `render_isolation`.
  - `sync_relay` sets per-interface forwarding, the sysctl file and the ufw rule after every change and every rollback.
  - Up to 250 peers per interface.
- `network.py`: new routes `POST /api/network/vpn/easy/server` (makes a join code) and `POST /api/network/vpn/easy/join` (uses one). Both ask for the password and 2FA code again, and the browser keeps each change. The status separates devices and servers and reports the role, the link to the hub, forwarding, the firewall rule and the routing rules.
- `static/page/vpneasy.js`, `static/vpn.html`: the join form, the Servers list, the **Add a server** window, the joined-server view and the Repair warnings.
- `tests/test_vpn_easy.py` covers the new rules, the join code from both ends, the joined-server role and its limits, the relay switching on and off, and Repair. Undoing any of these safety pieces makes a test fail.

**After upgrading, on the hub, once a server has joined:**
- `ip rule show` lists priorities 74, 76, 77 and 78.
- `sysctl net.ipv4.conf.adminvpn.forwarding` prints `1`.
- `ufw status` shows an `ALLOW FWD` line on `adminvpn`.
