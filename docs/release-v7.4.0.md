**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.4.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf upgrade ./adminpanel-7.4.0-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: the firewall
Third step of Fedora support. These pages now work there with firewalld, and are no longer hidden.

**Firewall**
- It shows the default zone's open ports, the ports of its services (ssh, cockpit, and so on), and rules that let one address or network reach one port.
- **Allow** opens a port, to everyone or to one address or network (a firewalld rich rule).
- **Delete** removes one. Deleting a port that comes from a service, such as 9090 from cockpit, removes that service from the zone.
- SSH (22) is never removed from here.
- **Enable** starts firewalld, and only once SSH is allowed.
- Every change is saved, and also made at once while firewalld runs.
- Other rich rules (forwarding, logging) are shown as they are, and left alone.
- **Connections the rules no longer allow** are found and ended as on Debian.

**Blocked addresses**
- A block puts the address or network into an ipset whose addresses firewalld drops (`adminpanel-block`, and `adminpanel-block6` for IPv6, sent to the drop zone).
- The first block makes the two sets once.
- Unblocking removes only the page's own blocks.
- fail2ban's own blocks are listed and lifted as before.

**Listening ports** is shown.

**Moved:** the VPN page now comes to Fedora in 7.6.0, with the network settings. It is built on systemd-networkd, which Fedora runs beside NetworkManager only once that step is done. "Only through the VPN" in setup moves with it.

On Debian and Ubuntu nothing changes.

### Under the hood
- `adminpanel-ufw` reads `/etc/os-release` itself. On Fedora its ufw commands are answered by firewalld in ufw's words, so the Firewall page, Blocked addresses, the stale-connection check and "Only through the VPN" read the same rules.
- With firewalld stopped, the saved setup is read and changed with `firewall-offline-cmd`.
- The self-check asks the firewall helper on Fedora too. The fail2ban helper names dnf in its install hint there.
- New test: `tests/test_firewalld.py`, with a stand-in firewall-cmd that keeps a saved and a running setup.
