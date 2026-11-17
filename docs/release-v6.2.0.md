**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.2.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. The new list starts **off**, so nothing changes until you turn it on. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: sign-in address allow-list (Accounts, Panel access)
Limit the panel to chosen addresses or networks, for example only the school network or your VPN. Anyone else gets a plain `403` before they even see the sign-in page, so a stolen password (or a stolen session cookie) used from elsewhere is useless.
- **One address or network per line**, IPv4 or IPv6, for example `203.0.113.7`, `198.51.100.0/24`, `2001:db8::/32`. Up to 50 entries.
- **Covers everything**: pages, the API, the Terminal and live-log connections, in front of the login and the roles check.
- **It will not lock you out by mistake.** The panel refuses to save a list that does not include the address you are using right now (there is an **Add my address** button), and refuses an empty list.
- **This machine is always allowed.** Connections from `127.0.0.1` and `::1` (an SSH tunnel, or a person at the console) always pass, so the server's own administrator can never be shut out.
- **Recovery from the server:** `sudo adminpanel-setup ipallow show` prints the list, and `sudo adminpanel-setup ipallow off` switches it off at once (no restart needed).
- **Safe changes.** Saving needs your password and a current code, only administrators can see or change the list, and each change is written to the audit log as `ipallow_changed`. Blocked requests are logged as `ip_denied`, at most one line per address every five minutes so a scanner cannot fill the log.
- A damaged settings file never takes the panel down: it is treated as off.

### Good to know
- The address used is the real client address as nginx sees it. If you put another proxy or a load balancer in front of the panel, every request will look like it comes from that proxy, so list its address instead (or leave the list off).
- No new package and no root helper.
