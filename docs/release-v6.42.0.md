**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.42.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: make the panel reachable only through the VPN
The Quick VPN card (on the hub and on a joined server) has a new **Panel access** part. **Allow only the VPN** closes the panel's port (8443) in this server's firewall to everyone outside the VPN. From then on, its sign-in page can only be reached from your own devices and servers on the VPN.

**How it keeps you from locking yourself out:**
1. **Only through the VPN.** The button only works on a page opened through the VPN. That proves the VPN already gets you in.
2. **Password and 2FA.** It asks for your password and 2FA code again.
3. **Undo first.** Before any rule changes, a timer is set to put everything back after **2 minutes**. The page then keeps the change itself, through the VPN. If it cannot reach the panel, nothing keeps the change and the port reopens by itself.
4. **Only the panel's port.** It only removes the rules that let others reach the panel's own port. SSH, the VPN's UDP port, port 80 and every other rule are left alone. Port 22 is never touched.
5. **Refused when pointless.** It does nothing if the firewall is off or lets everything in by default (`ufw default incoming allow`), because closing one port would change nothing then.
6. **Old connections are cut.** When the change is kept, connections to the panel that were opened from outside the VPN before it closed are ended (`ss -K`). Otherwise an open browser tab would keep working.
7. **A way back from the console:** if you ever lose the VPN, sign in to the server's console (Lightsail: **Connect using SSH**) and run
   ```bash
   sudo adminpanel-setup vpnonly off
   ```
   That opens the port to everyone again. **Open to everyone again** on the page does the same, at once.

This changes this server's own firewall only. If your cloud provider has its own firewall (Lightsail: Networking, IPv4 firewall), remove the panel's port there too. The page reminds you.

Every step is in the audit log: `vpn_only_on`, `vpn_only_keep`, `vpn_only_off`.

### Under the hood
- **Helper:** `adminpanel-ufw` gets `vpnonly-status`, `vpnonly-on`, `vpnonly-keep`, `vpnonly-off`, and `vpnonly-undo` (run only by its root timer `adminpanel-vpnonly-undo`; sudo does not allow the panel to call it).
  - It reads the panel's port from `/var/lib/adminpanel/port`, never from the request.
  - What it removed is kept in `/var/lib/adminpanel/vpnonly-undo.json` (mode 600) until the change is kept or undone.
- **Routes:** `network.py` has `POST /api/network/vpn/easy/vpnonly` and `/vpnonly/keep` (administrators only, never from a phone), and the status shows `vpn_only`.
- **Console:** `adminpanel-setup vpnonly [show|off]`.
- **Tests:** `tests/test_vpn_only.py` runs the helper against a stand-in for ufw. It checks:
  - what is removed and what is left alone;
  - the undo puts back every rule, comments included;
  - a timer that cannot be set changes nothing;
  - a failed removal puts everything back;
  - the refusals and the console way back.
  `tests/test_vpn_easy.py` checks the routes: outside the VPN, wrong password, operator and phone are all refused, and only a browser on the VPN can keep the change.
