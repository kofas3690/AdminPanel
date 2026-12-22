**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.75_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## A server's panel port, on the Quick VPN and on phones

When a server that joined a Quick VPN moved its panel to another port (`sudo adminpanel-setup tls --port N`), the VPN server still linked it at the old one, in the web page and on phones, so its panel could not be reached from there.

- **Each joined server has its own panel port** on the VPN server's Quick VPN page: under Servers, each server shows its port, with a **Panel port** button to change it. Until you set one, it uses the VPN server's own port, as before. This changes only the link; the port itself is set on that server.
- **The VPN server checks that a panel answers there.** It checks over the VPN, in the background, at most once a minute per server. When nothing answers, or something else does, the row says so. The phone's VPN screen shows the same (AdminPanel Mobile 0.75.3).
- **The joined server's setup tells you.** When `adminpanel-setup tls --port N` moves the panel on a server that joined a Quick VPN, it says to set the new port on the VPN server. Its own Quick VPN page says the same when its port is not 8443.
- **Phones follow without pairing again.** In AdminPanel Mobile 0.75.3, Manage servers, Edit has an Address box: type the new port. The phone checks that the same panel answers there, with the certificate it trusts, and keeps its pairing. The setup's note for phones says so.

## Under the hood
- New `vpnpanels.py`: each server's port, by its public key, and the background check (`fleet.ask`, GET /api/health).
- `packaging/build.sh`: `vpnpanels` in the module list.
- `network.py`: `panel_port` and `panel` on each server in the Quick VPN status; `POST /api/network/vpn/easy/server-port` (administrators, recorded in the audit log as `vpn_easy_server_port`).
- `mobilevpn.py`: a server's `panel_url` uses its own port, and the new `panel` field (contract section 25).
- `static/page/vpneasy.js`, `packaging/files/usr/sbin/adminpanel-setup`.
- New test `tests/test_vpn_server_port.py`.
