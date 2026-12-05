**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.3.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf upgrade ./adminpanel-7.3.1-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: Free space, and the panel's own update
- **Free space** works there and is no longer hidden:
  - **Clean the package cache** runs `dnf clean packages`. It deletes the downloaded .rpm files; the package lists stay.
  - **Remove unused packages** shows dnf's own dry run first, with each package's size, then runs `dnf autoremove`.
  - The list is refused, as on Debian, when it holds something this machine needs: Fedora's names are added to the protected set (dnf, rpm, the kernel and its modules, the boot loader, SELinux's policy, NetworkManager, firewalld, the release package).
  - Growing the root volume works as before.
- **Is a newer AdminPanel out?** On Fedora this asks GitHub, and rpm says which version is installed. To update, it gives the release's `.rpm` with `sudo dnf upgrade`. A dnf repository for AdminPanel comes in 7.8.0. Until then, a phone does not offer "Update this server" on Fedora: Upgrade all could not bring AdminPanel there.
- **The phone app (0.56.0)** says dnf instead of apt on these servers: "dnf is free", the program holding the rpm database, and the install commands it suggests.

On Debian and Ubuntu nothing changes.

### Under the hood
- `adminpanel-freespace` reads `/etc/os-release` itself and runs dnf there. The page's action names are unchanged.
- `updatecheck.py` asks rpm on Fedora.
- Phone API (section 41 of `docs/mobile-api-v1.md`): `/capabilities` has `system: {family, package_tool}`; `/apt-busy` has `tool`, and passes the `rpm database` lock on.
- New test: `tests/test_fedora_freespace.py`.
