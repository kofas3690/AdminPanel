**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.102_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## An app store, with Docker Hub

**Find an app** on the Containers page (it was From a template) is now an app store, laid out like Docker Hub's own Explore page. It looks in three places: the panel's own templates, the LinuxServer.io catalog, and now any public image on Docker Hub.

- **Sources as tabs:** All templates, LinuxServer.io, The panel's own, Docker Hub. A sidebar on the left lists the categories, with how many apps each has.
- **App cards:** what it is (template, LinuxServer.io, stack, image), logo and name, who made it, what it does, and a **Get** button. Get fills in the New container form, as a template always did; an app with its database says **Stack**.
- **Docker Hub, before you search:** the most pulled Docker Official Images, with Docker Hub's categories (Databases & storage, Web servers...) in the sidebar. Each card shows when it was updated, its downloads and its stars.
- **Docker Hub search:** type a name and press Enter. The sidebar's **Trusted content** shows all images or only Docker Official Images. Other publishers' images say who made them.
- **An image's page:** its stars, downloads, this server's processor and how many versions; **Get latest** and **Download only**; and its **Versions** (tags), newest first, with their size and the processors each is built for. A version not built for this server's processor cannot be chosen. Back returns to the list.
- **Get** fills in the New container form with that version (as `docker.io/...`, so it works with Docker and Podman). An image from Docker Hub brings no settings, so the form offers **Download it and fill in its ports and folders**: after the download, the ports and folders the image itself declares are filled in (folders under /srv/apps/NAME).
- **Who:** only administrators can search Docker Hub, as only they can start containers. Each search is a request from this server to hub.docker.com, without an account; answers are kept 10 minutes.
- No new programs are needed. New module: dockerhub.py. New test: tests/test_docker_hub.py.
