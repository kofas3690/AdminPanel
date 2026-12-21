**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.60_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: Ubuntu's needrestart still closed the Terminal page during an update
7.9.56 made the package restart the panel only after apt has finished. But on Ubuntu, apt then runs **needrestart** ("Scanning processes..."). needrestart saw the panel's new Python files and restarted the panel at once, which closed the Terminal page while apt was still running.

The update itself had finished by then, so nothing was left half-installed. Only needrestart's own run was cut off.

The package now carries `/etc/needrestart/conf.d/adminpanel.conf`, which tells needrestart not to restart the panel. needrestart still restarts everything else it finds. The panel restarts once, after apt has finished, as 7.9.56 meant.

It is a conffile, so a change you make to it is kept. It is not in the RPM, because Fedora has no needrestart.

`tests/test_needrestart.py` reads the rule with perl, the way needrestart does.

**This update itself** comes with the old rules, so its own install can still close the Terminal page at "Scanning processes". Install it from **Software updates**, plain SSH or `tmux`. After that, updates from the Terminal page are safe.
