**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.2.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

**Fedora, AlmaLinux and Rocky Linux (preview):** `sudo dnf install ./adminpanel-7.2.0-1.noarch.rpm`, then `sudo adminpanel-setup`.

### New: Fedora and the RHEL family, step 1 of 7
AdminPanel now installs and runs on Fedora 43 and newer, and on AlmaLinux and Rocky Linux 10. Each release now comes as an `.rpm` too, built from exactly the same files as the .deb, with Fedora's package names.

On Ubuntu and Debian nothing changes. The .deb is made the same way as before, with the same contents and the same dependencies.

**What setup does on Fedora:**
- puts the panel's site in `/etc/nginx/conf.d`;
- with SELinux on, allows only what the panel needs: the web server may reach the panel (`httpd_can_network_connect`), and the panel's port becomes a web port;
- if firewalld is running, opens the panel's port there, and says how to close it again;
- works without the `hostname` program, which minimal Fedora images lack.

**What works:** sign-in, the Overview, services, processes, logs, storage, hardware, date and time, certificates, accounts, containers and stacks, backups and the copy to another server, the file manager, the terminal and the phone app.

**What is hidden for now:** pages that need Debian's tools say which version brings them to Fedora:

| Page | Comes in |
|---|---|
| Software updates, Packages, Scheduled reboot, Free space | 7.3.0 |
| Firewall, Blocked, Listening ports, VPN | 7.4.0 |
| Automatic updates, Security check | 7.5.0 |
| Changing network settings, Proxy | 7.6.0 |
| Websites | 7.7.0 |

The **self-check** knows Fedora's package names, and checks SELinux and firewalld there.

### Under the hood
- **New `osfamily.py`:** reads `/etc/os-release` once and answers `debian`, `fedora` (with RHEL, CentOS Stream, AlmaLinux and Rocky) or `other` (treated as Debian, as before). `/api/system` now also answers `os_family`, and `not_here`, the hidden pages with the version that brings each.
- **New `packaging/rpm/build-rpm.sh`:** builds the .deb with `packaging/build.sh`, unchanged except one more module in its list. It then unpacks it and packs the same files as `adminpanel-7.2.0-1.noarch.rpm`, leaving out Debian's login message.
  - The install scripts `packaging/rpm/post.sh`, `preun.sh` and `postun.sh` take the same steps as the .deb's, with `useradd` and Fedora's names.
  - An .rpm has no purge: removing it keeps the data, the certificate and the account, and says how to remove them.
- **Release:** the release check writes its logs to a folder of its own (a fixed name in /tmp, made by another user, stopped a build). It builds and checks the .rpm when `rpmbuild` is installed (`sudo apt install rpm`; otherwise it only warns). It fails if the .rpm asks for a Debian package name. `tools/release.sh` attaches the .rpm to the GitHub release.
- **`adminpanel-setup`:** chooses its paths and install hints by family. Running another panel's updates and "only through the VPN" say which version brings them to Fedora.
- **New test:** `tests/test_osfamily.py`.
- **`tools/screenshots.py`:** a section that appears only once the page has its data, such as Copy to another server on the Backups page, is now waited for (up to `--wait` plus 10 seconds) instead of being checked once.
