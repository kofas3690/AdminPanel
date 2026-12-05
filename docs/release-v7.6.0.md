**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.6.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf upgrade ./adminpanel-7.6.0-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: VPN, Proxy, and the network the safe way
Fifth step of Fedora support.

**Interfaces**
- On these systems NetworkManager owns Ethernet, VLANs, bridges and bonds.
- The page shows them, but no longer offers to change them there: before this version its changes went to systemd-networkd files that NetworkManager ignores.
- It says to use `nmcli`, or Cockpit on port 9090. The helper refuses such a change too.

**VPN** works and is no longer hidden.
- It still uses systemd-networkd, which runs beside NetworkManager and touches only the VPN's own interfaces.
- When networkd is not running, the page says how to start it: `sudo dnf install systemd-networkd && sudo systemctl enable --now systemd-networkd`. The self-check says so too.
- The .rpm now recommends systemd-networkd, as it does wireguard-tools.
- **VPN-only ports** open as firewalld rich rules: from the VPN network, to the VPN address, saved and running.
- **Relays:** traffic between VPN devices through this server needs forwarding in firewalld's zone. The panel does not widen the zone by itself, because that applies to every interface in it. Instead it warns, with the command.

**Proxy** works and is no longer hidden.
- Its package-tool switch sets dnf's proxy: a drop-in file with dnf 5 (Fedora 41 and later), or one marked line in `/etc/dnf/dnf.conf` with dnf 4 (AlmaLinux, Rocky Linux).
- A proxy line set there by hand is left alone, and the change is refused rather than making two.

**"Only through the VPN"** in setup works with firewalld.

Still to come on Fedora: Websites (7.7.0), then a dnf repository (7.8.0).

On Debian and Ubuntu nothing changes.

### Under the hood
- `adminpanel-net` reads `/etc/os-release` itself. Its state tells the pages `vpn_only` and whether `networkd` runs.
- New test: `tests/test_fedora_network.py`.
