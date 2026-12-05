**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel` (with the dnf repository), or `sudo dnf upgrade ./adminpanel-7.9.0-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: change network interfaces
The Network page now changes Ethernet, VLANs, bridges and bonds on these systems too, through NetworkManager. Until now it only showed them there.

**How it works**
- Each interface you manage becomes a NetworkManager connection of the panel's own, named `adminpanel-NAME`. NetworkManager prefers it over the machine's own connections for that interface.
- The machine's own connections are never edited or deleted. Stop managing an interface here, and NetworkManager uses them again.
- Static addresses, gateways, DNS, routes with metrics, DHCP, MTU, VLANs on an interface, bonds (mode, link check, MAC) and bridges (STP, MAC, bonds as members) work as on Debian.

**The same safety net as on Debian**
- Before a change, the panel saves its connections and which connections are active.
- If a connection will not come up, or you do not press **Keep changes** in time, the files go back and each interface returns to the connection it had.

**When NetworkManager is not running**, the page still only shows the interfaces, and says how to start it. The self-check says so too.

On Debian and Ubuntu nothing changes: systemd-networkd, as before.

### Under the hood
- `adminpanel-net` writes keyfiles to `/etc/NetworkManager/system-connections/adminpanel-NAME.nmconnection`, mode 0600, with a fixed connection id per interface name. It brings them up physical interfaces first, then bonds, bridges and VLANs, and waits for each.
- VPNs still use systemd-networkd beside NetworkManager.
- The .rpm recommends NetworkManager.
- New test: `tests/test_fedora_nm.py`, with a stand-in nmcli.
