**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.38.3_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: devices made while viewing the panel through the VPN could never connect
**Add a device** and **Add a server** fill in the server address from the address the panel was opened on. When you were looking at the hub through the VPN itself (for example at `https://10.77.0.1:8443/`), that put the hub's *VPN* address into the new config (`Endpoint = 10.77.0.1:…`). A device can never reach that address to connect, so the tunnel stayed at "0 B received".

- The windows no longer fill in an address inside the VPN. They use the public address you entered last time, or leave the field empty.
- Both the panel and the network helper refuse a VPN address as the server address, with a message saying to use the public IP or a domain name. No keys are made for such a request.

**If a device was made this way:** in the WireGuard app, choose **Edit** and change its `Endpoint` line to the hub's public address and port, for example `Endpoint = 203.0.113.10:51820`.
