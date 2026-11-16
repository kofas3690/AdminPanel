**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.16.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed
- **Firewall and Blocked addresses with ufw removed.** When the `ufw` program was not installed, these pages showed a raw Python error. They now say plainly: "The firewall program (ufw) is not installed. Install it with: sudo apt install ufw". Adding, removing and enabling rules, and blocking or unblocking an address, give the same message. A `ufw` command that takes too long now reports that instead of hanging.
- **False FAIL in the self-check.** `sudo adminpanel-selfcheck` could print "FAIL programs the panel needs are missing. Run: sudo apt install" with an empty list even though nothing was missing. It now reports the programs as installed, and names only real missing ones.
- The fail2ban helper also says "fail2ban is not installed" if the program disappears between two calls.

### Notes
- No new package is needed. `ufw` and `fail2ban` stay in Depends, so a normal install always has them; this only matters if someone removes them later.
