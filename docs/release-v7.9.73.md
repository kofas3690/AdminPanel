**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.73_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The release check no longer asks for a password

In 7.9.72 one firewall test started the real firewalld through `systemctl`. Run as a normal user in a terminal, systemd then asked for your password ("AUTHENTICATING FOR org.freedesktop.systemd1.manage-unit-files"), and Ctrl+C could not leave the prompt.

- The test now uses a stand-in `systemctl`, and checks that it can never reach the real one.
- The release check runs every test with its input from `/dev/null`, so no test can ever stop at a password prompt again (polkit and sudo only ask on a terminal).
- A new test, `test_no_password_prompt.py`, keeps both in place.

Nothing on the server was changed by the prompt. If you typed your password at it, firewalld was started, with SSH and the panel's port allowed first.
