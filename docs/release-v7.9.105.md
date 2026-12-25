**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.105_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The app store on the phone

The phone app's templates (6.90.0) become an app store like the web's (7.9.102, 7.9.103), with Docker Hub beside the panel's templates and LinuxServer.io. Needs app 0.76.21.

- **Docker Hub on the phone:** the most pulled images of Docker and well-known publishers, Docker Hub's search, and each image's versions with the processors each is built for (one this server cannot run is not offered).
- **Get:** downloads the chosen version, then reads the ports and folders the image itself declares and offers them in a short form: the name, each port's number on this server and who can reach it (all addresses, this machine only, or VPN only), the folders to keep (under /srv/apps/NAME), and any variables. Start goes through the web's New container checks, and both steps are followed live.
- **Who:** administrators on a full phone, as for templates. Each download and start is in the audit log with the phone.
- For the app: contract section 56, `features.app_store`. New module: mobilehub.py. New test: tests/test_mobile_hub.py, which records the app's fixtures.
