**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.25.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: first-time setup on a fresh Debian
Found while setting the panel up on a plain Debian 13 machine.
- `adminpanel-setup` and `adminpanel-selfcheck` now set their own PATH. After `su` (without the dash) root's PATH lacks `/usr/sbin`, so setup claimed "nginx is not installed" although it was.
- When nginx will not start during setup, the message now says why in plain words. The common case on Debian is another web server (Apache) already using port 80 while nginx's own `default` site wants it; setup shows the exact command that switches the default site off (it only removes a shortcut) and tells you to run setup again. Before, it stopped with only systemd's "see journalctl".
- New test `tests/test_setup_nginx_fail.py`.
