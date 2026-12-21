**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.56_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: updating from the panel's Terminal page cut the update off
The Terminal page reaches the server over SSH from inside the panel's own service. Near the end of an update, the package restarted the panel. That ended the Terminal's connection, and the server hung up the shell that was running `apt` or `dnf`, so the update could stop halfway with the panel down.

Now the install script does not restart the panel itself. It starts a small job of its own (`restart-after-install.py`, in a separate systemd unit) and returns. The job waits until apt, dpkg or rpm has let go of its lock, so the install is complete, and then restarts the panel. It gives up waiting after 30 minutes and restarts anyway.

The install prints: `the panel restarts once this install has finished. An open Terminal page closes then; open it again.` If systemd-run is not available, the panel restarts directly, as before.

The **Software updates** page already ran updates outside the panel and is unchanged.

`tests/test_restart_after_install.py` holds a real package-manager lock from another process and checks the wait.

**This update itself:** the fix is in the new version's install script, but this update is run by the old one. So install 7.9.56 from **Software updates** or plain SSH, or from the Terminal inside `tmux`. Updates after that are safe from the Terminal.
