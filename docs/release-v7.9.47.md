**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.47_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: changing the panel's port left the VPN behind
`sudo adminpanel-setup tls --port N` moved the panel to the new port, but the firewall's rules stayed on the old one. With Quick VPN, the rule that lets the VPN reach the panel was still for the old port, so the VPN could not reach the new one, and the only hint was to open the new port to everyone (`sudo ufw allow N/tcp`). A panel that was **only through the VPN** was no longer only through the VPN once you followed it.

Now the rules follow the panel. Every rule that let something reach the old port is made again for the new one (open to everyone, the Quick VPN's network, or one address, with its comment and `limit`), then the old one is removed, and each is listed:

    moved the firewall's rule for 10.77.0.0/24 from port 8443 to port 9443

So who may reach the panel stays the same: only through the VPN stays only through the VPN.
- If another program still listens on the old port (a website on 443, say), its rule is kept and the new port is opened too.
- If a change to "Only through the VPN" is still waiting to be kept or undone, nothing is moved, and it says so.
- Only when nothing lets anyone reach the new port does it say how to allow it, now with the Quick VPN's own rule to copy, such as `sudo ufw allow proto tcp from 10.77.0.0/24 to any port 9443`.
- The same on Fedora and the RHEL family (firewalld): the open port and the VPN's rich rule move. When its rules were moved, the new port is not also opened to everyone there.
- Running `sudo adminpanel-setup tls` again on the same port changes nothing, and says who may reach it.

### Under the hood
- `adminpanel-ufw panel-port-move OLD NEW`: root only, called by `adminpanel-setup tls`; not in the panel's sudo rules. Port 22 is refused.
- New test: `tests/test_panel_port_move.py`; `tests/test_firewalld.py` checks the move with firewalld.
