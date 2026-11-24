**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.43.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: see and end connections the firewall no longer allows
A firewall only judges **new** connections. ufw lets the packets of a connection that is already open through. So after you remove a rule, or block an address, anything that connected before keeps working until it closes. A browser tab that stays open on the panel, for example, refreshes every few seconds and never closes. (This is why the panel still answered on a server's public address after its port had been closed.)

The **Firewall** page now has a **Still open, though no longer allowed** box. It lists such connections by address and port, and **End them** closes them. It appears when the page loads and again after you remove a rule. The **Blocked addresses** page points to it.

**Safe by design:**
- **Your own connection is never ended.** The box marks it "this browser (kept open)" and warns that this address cannot connect again while the rules stay as they are.
- **SSH (port 22) is never listed or ended.**
- **Judged the way ufw judges.** The first matching rule decides, so a block at the top wins over an allow below it, and a deny below an allow does not. Port ranges, application profiles such as `Nginx Full` and IPv4-in-IPv6 addresses are understood. An IPv4 rule does not let an IPv6 address in.
- **Any doubt counts as allowed.** For a rule that only applies to one network card, an application profile ufw cannot describe, or a source port, a connection it might allow is never listed or ended, and the box says some rules could not be read with certainty.
- **Only when the firewall is on.** Nothing is listed when ufw is off or lets everything in by default.
- **Administrators only.** Ending connections needs an administrator, never a phone, and is written to the audit log (`firewall_end_stale`). Everyone can see the list.

### Under the hood
- `adminpanel-ufw` gets `stale` and `end-stale KEEP`.
  - **Finding them:** it reads the listening ports and the established connections with `ss`, leaves out loopback and this machine's own addresses, and checks each against the rules from `ufw show added` and the default incoming policy.
  - **Ending them:** `ss -K`, one address and port at a time, skipping KEEP (the address of the browser asking) and port 22.
- `firewall.py`: `GET /api/firewall/stale` and `POST /api/firewall/stale/end`.
- `static/page/firewall.js` and `static/firewall.html` hold the box; `static/blocked.html` has the pointer.
- New `tests/test_stale_conns.py`. It runs the helper against stand-ins for ufw and ss and covers the cases above, ending and the routes. Breaking the "doubt counts as allowed" rule, the first-match order or the SSH exclusion makes it fail. The connection reading was also checked against the real `ss` output.
