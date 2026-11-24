**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.41.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: alerts when the VPN has a problem
The Quick VPN now raises alerts. They appear on the **Alerts** page, in email, Telegram, WhatsApp and ntfy push when those are on, and in the phone app's alert list, where tapping one opens the VPN screen (app 0.35.0).

| Alert | Severity | When |
|---|---|---|
| The VPN is not running | critical | The tunnel is set up but not running, for 2 minutes |
| The VPN's protection rules are not active | critical | Devices might reach each other or what lies beyond the VPN, for 2 minutes |
| Server *name* lost its VPN link | warning | On the hub: a joined server has not been in contact for 10 minutes |
| This server lost its link to the VPN | warning | On a joined server: no contact with the hub for 10 minutes |
| This server has never reached the VPN | warning | On a joined server: joined but not connected, for 5 minutes |
| VPN forwarding is off / the firewall rule for the VPN's servers is missing | warning | Devices cannot reach the servers, for 3 minutes |
| The firewall blocks the VPN's port | warning | ufw does not allow the VPN's UDP port, for 3 minutes |

When a problem clears, the phone gets a calm "ok" entry: "Server debian is back on the VPN", "The VPN is running again". Email and chat list it under "No longer a problem", as for other alerts.

**No false alarms:**
- Phones and laptops going offline is normal, so it never raises an alert.
- A server that has a join code but never joined isn't reported.
- A problem has to last 2 to 5 minutes, so applying a change (which briefly removes the tunnel's rules) never sends one.
- Nothing is reported while a network change waits to be kept.
- If the status cannot be read, no alert is invented, and the other alerts carry on.

### Under the hood
- New `vpnhealth.py`. It reads the VPN page's own status (`network.easy_view`) at most once a minute, applies the waiting times and returns alerts of kind `vpn`.
- `alerts.py` adds them to `scan()`, so every channel gets them.
- `mobileevents.py` turns them into the event types `vpn_down`, `vpn_unprotected`, `vpn_server_lost`, `vpn_link_lost`, `vpn_relay_broken`, `vpn_port_closed` and `vpn_recovered`, with the deep link `vpn` (contract section 7).
- New `tests/test_vpn_alerts.py`: every alert and non-alert, the waiting times, pending changes, an unreadable status, the phone's events and recoveries. `tests/test_vpn_easy.py` checks the alerts against the real status code. Removing the waiting time, the pending check or the "devices are not alerts" rule makes a test fail.
