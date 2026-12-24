**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.100_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The panel's own journal lines are for administrators

The panel keeps a copy of its audit log in the system journal (as adminpanel-audit), and its own service's lines (adminpanel.service) name the address of every request. Together they say who signed in to the panel and from where. Since 7.9.97 that is each account's own, but the Logs page, its chart and the phone's journal still showed these lines to viewers and operators. 7.9.98's new check found it on a real server.

- **Logs page and the phone:** viewers and operators see every other entry, but not the panel's own. Their list reads three times as many entries, so hiding these still leaves about as many as asked for. An opened entry, the count chart and the Source list leave them out too.
- **Services page:** the log of adminpanel.service is for administrators.
- **Administrators** see everything, as before.
- **The check:** tests/test_role_reach.py now uses a stand-in journal holding these lines, so it finds this on any machine, not only on one whose journal already has them. New test: tests/test_journal_private.py.

No phone app update is needed.
