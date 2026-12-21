**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.63_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: needrestart still asked about the panel, and apt waited
7.9.60 told needrestart not to restart the panel. That works where needrestart decides by itself. Where it asks, with its blue box "Daemons using outdated libraries: Which services should be restarted?", it still listed `adminpanel.service`, unticked. apt waited for an answer, and every other apt waited behind it ("Could not get lock /var/lib/dpkg/lock-frontend").

The update itself had finished by then. Pressing Tab, then Enter on <Ok>, or stopping needrestart, let apt end.

Now the panel is on needrestart's ignore list (`blacklist_rc`) in `/etc/needrestart/conf.d/adminpanel.conf`. needrestart never restarts, lists or asks about it, in any mode. Other services are listed as before. The panel restarts once, after apt has finished (7.9.56).

`tests/test_needrestart.py` reads the rule with perl, as needrestart does.

**This update itself** still comes with the 7.9.60 rule. If its install shows that box, leave adminpanel unticked and press Tab, then Enter on <Ok>. From then on it does not appear.
