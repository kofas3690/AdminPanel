**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.84_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Who still uses the old port

After the panel moves to another port, the old port keeps answering for 14 days. Now the panel notes what still comes in on it, so you can see what would be cut off before you close it.

- **Panel access, The panel's port** has a new list, **Still using the old port**. It shows each phone (by its name), each browser (such as "Firefox on Windows") with whose it is, and each other AdminPanel server whose Fleet entry or Quick VPN link still has the old port. For each one it shows the address it came from (marked VPN for the Quick VPN's networks), when it was last seen and how many times.
- **Close the old port now** says how many of them used it in the last 24 hours before it asks.
- AdminPanel Mobile 0.76.3 shows the same list in **More, Connection**.
- Only administrators see the list, because it shows addresses and other people's names.
- The list is forgotten when the old port closes (by hand or after the 14 days) or when the panel moves again. At most 50 entries are kept, in `data/panelport-old-users.json`, readable by the panel only.

## Under the hood
- `panelport.note()` is called by the roles middleware for every `/api/` request. It does nothing unless the request came in on the old port (nginx's X-Panel-Port header). The old port is looked up at most every 10 seconds, and the file is written at most every 30 seconds.
- `GET /api/panelport` and `GET /api/mobile/v1/panelport` gain `old_users` for administrators (contract section 53).
- New test `tests/test_panel_port_users.py`.
