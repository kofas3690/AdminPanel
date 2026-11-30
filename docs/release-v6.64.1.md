**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.64.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: setting up two-step verification
`sudo adminpanel-setup` and `sudo adminpanel-setup 2fa` showed a **new** QR code after every wrong code. The authenticator app then held several *AdminPanel (kofi)* entries, and only the newest one worked, so the next code was easily taken from the wrong one. Now:
- **One QR code for all three tries,** so the entry you scanned stays the right one.
- **A wrong code comes with the reason when it can be told:**
  - *That code is from your OLD AdminPanel entry*;
  - *this server's clock is behind (or ahead of) your phone's*, with the number of minutes, and how to fix it: `sudo timedatectl set-ntp true`.
- **The set-up warns before the QR code** when this server's clock is not synchronized.
- **Nothing is saved until a code from the new entry is right.** Your old entry keeps working until then. After it works, you can delete the older entries from your app.

### Fixed: "apt is busy" for automatic updates that are only waiting
The self-check reported *apt is busy: unattended-upgrade … for 27 h* for `unattended-upgrade-shutdown --wait-for-signal`. That program runs all the time and only waits for the machine to shut down. It is no longer reported unless it holds one of apt's locks; it does when it installs updates at shutdown.

### Under the hood
- `enroll_2fa.py`, `adminpanel-setup` (`step_2fa`) and `aptbusy.py`.
- Tests: new `tests/test_enroll_2fa.py` (the right code, an old-entry code, a clock 5 minutes off, three wrong codes) and `tests/test_aptbusy.py`.
