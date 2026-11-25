**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.45.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: block an address straight from the left-over connections
In the Firewall page's **Still open, though no longer allowed** box, each row now has a **Block** button. It does two things in one go:
1. **Blocks the address,** exactly like the **Blocked addresses** page. The same safety checks apply: your own address, this server's addresses and loopback are refused.
2. **Ends that address's open connections,** and only those. Other rows are left as they are.

Use it for an address you don't recognise. To let it in again, unblock it on the Blocked addresses page. The row for your own browser has no Block button.

### Under the hood
- `adminpanel-ufw end-stale KEEP [ONLY]` can end the connections of one address only. It still never ends the asking browser's connections or port 22, even when that address is named.
- `POST /api/firewall/stale/end` takes an optional `{"address": ...}`. Bad addresses are refused before the helper runs, and the audit log records which address was ended.
- `static/page/firewall.js` adds the button.
- `tests/test_stale_conns.py` covers ending one address, refusing to end this browser by name, and the route's checks. A browser test checked that the button blocks first and then ends only that address.
