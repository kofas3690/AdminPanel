**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.76_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Change the panel's port from the web

**Panel access** has a new part, **The panel's port** (administrators, with your password and code). Type the new port and press **Move the panel**.

- **The old port keeps working for 14 days.** Nobody is locked out if the new port cannot be reached from outside: a cloud provider's firewall, or a router that forwards only the old port. You can check the new address while the old one still works.
- **Browsers follow.** A page opened on the old address says "This panel moved to port N", with a button to open the new address.
- **Phones follow by themselves** (AdminPanel Mobile 0.75.4). A phone on the old port is told the new one, checks that the same panel answers there with the certificate it trusts, and switches. No new pairing code is needed.
- **Close the old port** when you are done, from the new address, or leave it: the panel closes it once the 14 days are over.
- **Who may reach the panel stays the same.** The firewall's rules are made again for the new port, and the old port's rules go when it closes. A panel open only to the Quick VPN stays that way.
- **The same checks as the terminal.** The move runs `adminpanel-setup`, the same code as `sudo adminpanel-setup tls --port N`. The port must be free, also of other websites in nginx, and nginx must accept the new site, or nothing changes. Ports 22, 80 and 8000 are refused. The certificate is kept.
- **In a terminal too:** `sudo adminpanel-setup tls --port N` now also keeps the old port for 14 days. `--close-old` closes it at once, and `sudo adminpanel-setup tls-close-old` closes it later.

## Under the hood
- New root helper `adminpanel-panelport` (`status`, `move N`, `close-old`) with its sudo rule. It is in the self-check, and removing the package removes the rule.
- `adminpanel-setup`: the old port is kept in `/var/lib/adminpanel/port-old` (port and end time) and in the site (a second `listen`). New commands: `panel-port N` and `tls-close-old`; new options: `--keep-cert` and `--close-old`. It also refuses a port that another website in nginx uses.
- The panel's nginx site passes the port a request came in on to the panel (`X-Panel-Port`).
- New `panelport.py`: `GET /api/panelport` (anyone signed in), `POST /api/panelport/move` and `/close-old` (administrators, password and code, recorded in the audit log). It also takes an hourly look that closes an old port whose time is over.
- The phone summary has `moved` (contract section 50); feature `panel_moved`.
- New test `tests/test_panel_port.py`. It runs adminpanel-setup for real, in a sandbox.
