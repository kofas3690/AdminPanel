**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.22_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Approvals in the web panel
Some actions asked for from the phone app run only when a second administrator agrees: a reboot or shutdown, and, if an administrator chooses, installing updates or running a backup. Until now that second administrator could approve only in their own phone app, so a request could wait unseen until it expired. Accounts now has an **Approvals** tab, also linked from Panel access under Phones. It has the same rules as the phone app.

- **Waiting:** each request shows what it is, who asked, their note and the time left.
  - A second administrator can **Approve** it, which runs it at once under their name, or **Reject** it.
  - The person who asked can **Cancel** it. Nobody can approve their own request, and the page says so.
  - The page refreshes every few seconds while something is waiting.
- **Policy:** whether installing updates and running a backup from a phone need an approval. Only administrators can change it.
- **Recent:** the last requests and how each ended.

**An alert too:** a waiting request is now also an alert, "Reboot NAME waits for a second administrator", with a link to the page. If email or chat alerts are set up, the second administrator hears of it while the request is still valid.

Actions done in the web panel itself still never need an approval.

### Fixed: Open buttons for container ports on the Quick VPN
A container whose port is on the VPN only, such as code-server on RHEL, had no Open button. Its port is published on 127.0.0.1, and the panel's VPN forwarder passes it on, but the Open buttons (7.9.15) skipped every 127.0.0.1 port, because the browser cannot reach it there.
- **The VPN address:** the Containers page now knows which ports the Quick VPN passes on, so such a port gets **Open PORT (VPN)**, which opens at the VPN address.
- **http for code-server:** code-server's port 8443 is plain http, so its button uses http. Port 8443 of other images stays https.
- **Everyone:** these buttons now show for operators and viewers too, not only administrators.

### Under the hood
- The page uses the phone app's own API (`/api/mobile/v1/approvals`) from the browser, with an Idempotency-Key per action, so a double click runs an action once. The audit log records `via: browser`.
- `mobileapprovals.alerts()` feeds the new `approval_alerts()` in `alerts.py`.
- New page `static/approvals.html` with `static/page/approvals.js`. An Approvals tab is added to every Accounts page.
- `theme.js`: `apOpenLinks(ports, {vpn, image})`. The Containers page reads the VPN ports for everyone and draws again when they arrive.
- New test: `tests/test_web_approvals.py`. `tests/test_open_ports.py` covers ports on the VPN.
