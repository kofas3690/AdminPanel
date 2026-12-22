**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.72_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The firewall never locks you out
A test server's firewall (ufw) was on with only port 9090 allowed, so the browser could not reach the panel: it only said "took too long to respond", which does not point at the firewall. Now:

- **Turning the firewall on** (Firewall page) first allows SSH and this panel's own port when no rule lets them in yet, then turns it on, and says what it allowed. SSH means every port the SSH server listens on (22 when that cannot be told). Before, it refused to turn on without an SSH rule, and never looked at the panel's port. A rule that only lets the panel in from the VPN (Only through the VPN) counts, so nothing is opened wider than you chose.
- **The last rule that lets the panel in** cannot be removed while the firewall is on. To reach the panel only through the VPN, use Only through the VPN.
- **If the firewall was turned on elsewhere** (in a terminal) without the panel's port, the message shown when you sign in to the server says so, with the command that fixes it (`sudo ufw allow PORT/tcp`, or the firewalld one). `sudo adminpanel-selfcheck` says it too.

## Under the hood
- `packaging/live/sbin/adminpanel-ufw`: `enable` allows SSH (`ssh_ports()`, from `ss`) and the panel's port (`rules_for_port()`) first and prints each one added; `delete` refuses the last rule for the panel's port while the firewall is on. On Fedora the same commands go to firewalld, as before.
- `firewall.py`: `POST /api/firewall/enable` returns `added`, and writes it to the audit log; `static/page/firewall.js` shows it.
- `packaging/files/etc/update-motd.d/90-adminpanel`: the warning; `packaging/files/usr/sbin/adminpanel-selfcheck`: the ufw check (firewalld was checked already).
- Test `tests/test_firewall_guard.py`; `tests/test_firewalld.py`: no SSH rule now means SSH is allowed first, not a refusal.
