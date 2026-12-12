**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.10_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Red Hat Enterprise Linux
The panel was installed on RHEL 10.3 on AWS. The self-check showed 0 failures, with SELinux enforcing. This release adds what that install showed was missing:

- **The logo.** RHEL's `/etc/os-release` names Fedora's icon (`LOGO="fedora-logo-icon"`), which Red Hat's `redhat-logos` package provides with its own mark. AWS's image has only `redhat-logos-httpd`, so the sign-in page showed no logo. The .rpm now recommends `redhat-logos` on RHEL and `centos-logos` on CentOS Stream, each only on its own system. The self-check names the package when the logo is missing.
- **Docker.** RHEL, AlmaLinux, Rocky Linux and CentOS Stream have no Docker in their own repositories (Red Hat ships Podman). On those systems the Containers, Images, Volumes, Networks and Stacks pages no longer offer an Install button that would fail. They show the three commands that add Docker's own repository (`linux/rhel` on RHEL, `linux/centos` on the others), install Docker and start it. Fedora, Ubuntu and Debian keep the button. The panel never adds a third-party repository by itself.
- **The install guide** has a new section 2.4 for RHEL 9 and 10: EPEL from Fedora's site with the number that matches the system, what the "not registered with an entitlement server" message means on a cloud image, CRB, firewalld being off on AWS's images (the security group is the firewall), the logo, Docker, and how to undo a copied `http_proxy=http://hostname:port`. The requirements and the README name RHEL.

### Under the hood
- `app.py`: `AP_PKG` also carries the system's id (`rhel`, `almalinux`...), for a signed-in browser only, as before.
- `static/theme.js`: `apInstallBtn` shows Docker's steps for Docker and the Compose plugin on the RHEL family.
- `packaging/rpm/build-rpm.sh`: `(redhat-logos if redhat-release)` and `(centos-logos if centos-stream-release)`.
- New test: `tests/test_rhel.py`.
- 7.9.10 is the first release with a two-digit last number. Everything that compares versions does so number by number (`sort -V` in the kit tools, tuples in the update check and the Servers page), so 7.9.10 counts as newer than 7.9.9.
