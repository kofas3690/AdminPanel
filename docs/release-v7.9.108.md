**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.108_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Installed apps in the app store

The app store showed what you could install but not what you already had. It now has an **Installed** tab.

- **Every container, as the store shows it:** each one is matched to the store by its image, so apps installed before this version are shown too. A panel template or a LinuxServer.io app shows its title and what it is; any other Docker Hub image shows its name; an image from another registry shows as it is.
- **On each card:** Running, Stopped or Unhealthy; **Open** buttons for its web ports; **New version** when a newer version is known, or a note when its tag has a newer build; and **Manage**, which opens the container's page (logs, settings, Recreate, Change version, Remove).
- **Grouped:** apps first, then each stack's containers. The sidebar filters by Running, Stopped, With an update, and where each came from (panel templates, LinuxServer.io, Docker Hub, other images). The search box searches what is installed.
- **Nothing is downloaded and Docker Hub is not asked:** newer versions show here once the Containers page has looked for them (kept for six hours).
- **Who:** administrators on the web; on the phone, a full phone of an account allowed templates (app 0.76.24, its App store's new **Installed** tab).
- New module: storeinstalled.py. New phone route: `GET /api/mobile/v1/templates/installed` (feature `store_installed`, contract section 58). New test: tests/test_store_installed.py.
