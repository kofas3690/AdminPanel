**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.38.2_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: VPNs could not start ("these interfaces were not created")
Turning on Quick VPN, or applying any WireGuard interface, failed with "these interfaces were not created: adminvpn (is the WireGuard kernel module available?)", and the change was rolled back. The real cause was in the system log: `Failed to read private key from '/var/lib/adminpanel/wg/…key' … Permission denied`.

The panel's service runs with `UMask=0077`. That made the stored WireGuard keys `0600` instead of `0640`, so systemd-networkd, which reads them through the `systemd-network` group, could not open them. Keys are now always stored as `0640`. Every network change also repairs keys stored with the wrong mode by older versions before networkd reads them, so nothing needs to be done by hand. The bug dates from the first WireGuard version and also affected interfaces made in the advanced editor.
