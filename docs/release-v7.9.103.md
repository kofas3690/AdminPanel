**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.103_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Docker Hub shows images from every publisher

The Docker Hub tab of the app store (7.9.102) opened with Docker's own images only. Now it opens like Docker Hub's front page, with images from every publisher.

- **Three sections:** Most pulled images (every publisher), Docker Official Images, and Popular apps from other publishers (Bitnami, LinuxServer.io, Grafana, Portainer, Nginx Proxy Manager, Uptime Kuma, Vaultwarden, n8n, Ollama and more). Each shows 9, with **View all** for the rest (48 at a time, Show more).
- **Sidebar:** Trusted content (all images or only Docker Official Images), Categories, and a new **Publishers** list, each with how many images it has.
- **Where they come from:** Docker Hub has no public list of its most pulled images across publishers, so the panel asks Docker and 36 well-known publishers for their most pulled images (Docker's 100, 25 of each other), all at once, and puts them together. Private, inactive and never-downloaded images are left out. Answers are kept 10 minutes; a publisher that does not answer is left out for two minutes and the page says so.
- **Search** still finds any public image on Docker Hub.
- Other publishers' cards say who made them; check before you run one.
