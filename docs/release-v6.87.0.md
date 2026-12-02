**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.87.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: stacks on the Quick VPN, with no extra step
A stack can now say which of its ports belong on the Quick VPN, at the top of its file:

```yaml
x-adminpanel:
  vpn: [3001]
services:
  app:
    ports:
      - "127.0.0.1:3001:3001"
```

- **Check and Save** make sure each listed port is published on *this machine only* (127.0.0.1) over TCP. Check says which ports will go on the VPN.
- **After a deploy or an update that worked,** the panel passes those ports on from this server's VPN address. The job says where to open each one (for example `10.77.0.130:3001`).
  - A port the stack no longer lists is taken off the VPN.
  - If Quick VPN isn't set up, the job says so and the ports stay on this machine.
- **Deleting the stack** takes its ports off the VPN. A port the stack didn't put there, such as one you added by hand or another container's, is never touched.
- **Templates made into stacks** (6.86.0) write this setting themselves when Quick VPN is set up, so a stack from a template opens over the VPN as soon as it is deployed.
- **Stack cards** show "on the VPN: port …".

### Under the hood
- **The stacks helper:**
  - `vpn_wish` checks `x-adminpanel: vpn` against Docker's reading of the file.
  - The list is kept in the stack's `meta.json`, and `list` and `check` return it.
  - Nothing in the helper touches the VPN.
- **`compose.py`:**
  - `vpn_after` runs after a successful deploy or update, using `vpnports.add` and `vpnports.remove`.
  - It remembers which ports each stack put on the VPN (`stack_vpn_ports`), so it only ever takes off its own.
  - Delete returns `vpn_removed`.
- **`vpnports.remove`** is now shared by the route and stacks. Both are audited as before (`vpn_port_add`, `vpn_port_remove`).
- **New `tests/test_stack_vpn.py`.**
- No new packages.
