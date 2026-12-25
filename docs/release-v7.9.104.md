**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.104_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The server's logo and name on a fresh Fedora or RHEL install

A fresh Fedora server showed an empty space where the logo goes, and the name localhost.localdomain.

- **No logo, no empty space:** when the system has no logo file, the header shows the panel's own mark. It leads to the Date & time page.
- **Install the logo:** Date & time has a **Server name and logo** card. On Fedora, AlmaLinux, Rocky Linux, RHEL and CentOS Stream it says which package has the logo (fedora-logos and so on) with an **Install** button for an administrator; the logo shows as soon as it is installed. (A minimal or cloud install, or a dnf set not to install recommended packages, often leaves it out.) On Ubuntu and Debian the logo comes with desktop packages, so you can put your own .svg or .png in /etc/adminpanel/logos instead.
- **Name this server:** a server still called localhost or localhost.localdomain shows a **Name this server** reminder in the header for administrators, leading to the same card, where **Change hostname** renames it (and updates /etc/hosts, as it always did). The header shows the new name at once.
- **Self-check:** on the Fedora and RHEL family it notes a missing logo package, with the command to install it.
- New test: tests/test_server_identity.py.
