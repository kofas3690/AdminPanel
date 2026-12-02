**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.82.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: VPN addresses and updates for the phone
This version is for AdminPanel Mobile 0.50.0. The phone's Containers screen can now show two more things:

- **Where to open a container over Quick VPN:** each container row lists its ports that are on the VPN only (6.81.0), such as `10.77.0.130:3001`, and each port in a container's details says its VPN address.
- **Whether its image has a newer version,** from the daily check (6.80.0). The row has carried `update` since 6.80.0; the details now carry `update` (`{status, ref, error}`) too.

Nothing changes on the web pages.

### Under the hood
- `GET /api/mobile/v1/containers`: each row gets `vpn`, the list of VPN addresses of its ports published on 127.0.0.1 that Quick VPN passes on, or empty. A missing or broken VPN helper gives empty lists, never an error.
- `GET /api/mobile/v1/containers/{id}`: each port gets `vpn` (the address, or null), and the details get `update`. Contract section 35 in `docs/mobile-api-v1.md`.
- New `tests/test_containers_v1_vpn.py`, which records 2 fixtures for the app (`*_682`).
- No new packages.
