**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.8.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

**Fedora, AlmaLinux and Rocky Linux (new: with dnf):**

```bash
sudo curl -fsSL -o /etc/yum.repos.d/adminpanel.repo https://kofas3690.github.io/apt/rpm/adminpanel.repo
sudo dnf install adminpanel      # or, on a server that has it: sudo dnf upgrade --refresh adminpanel
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a dnf repository for Fedora, AlmaLinux and Rocky Linux
The last step of Fedora support. AdminPanel now has a signed dnf repository beside the APT one, so these servers install and update it with dnf.

**The repository**
- The .rpm is signed with the same signing subkey as the APT repository, and its index (`repomd.xml`) is signed too. The `.repo` file turns both checks on (`gpgcheck`, `repo_gpgcheck`) and offers AdminPanel only (`includepkgs=adminpanel`).
- The first time, dnf shows the key's fingerprint and asks to import it. It must be the one in the README.

**Updating**
- On a server with the repository set up, the panel finds new versions through dnf. **Is a newer AdminPanel out?** then says `sudo dnf upgrade --refresh adminpanel`.
- **Upgrade all** on the Software updates page brings AdminPanel too.
- A phone's **Update this server** works there, as on Debian.
- Without the repository, a release's .rpm still works as before.

**Releasing**
- GitHub's release workflow publishes the .rpm to the dnf repository in the same approved step as the APT repository.
- `tools/release.sh --local` does it too when `rpm` and `createrepo-c` are installed here (`sudo apt install rpm createrepo-c`).
- A published version is never replaced: another build of the same version is refused.
- A failed run leaves the repository as it was.

Fedora support is complete. Every page works there. One thing differs: Ethernet, VLANs, bridges and bonds are changed with NetworkManager.

On Debian and Ubuntu nothing changes.

### Under the hood
- `tools/apt-publish.sh` takes .rpm files too: rpmsign with the subkey, createrepo_c, a detached signature on repomd.xml, and `rpm/adminpanel.repo`. "The same release" is judged by the payload's digest, which signing leaves alone.
- `dnfquery.py self` asks dnf's cache for the newest AdminPanel in its repository.
- `updatecheck.py` uses it when `/etc/yum.repos.d` has an `[adminpanel]` section. The phone contract (section 41) says so.
- New test: `tests/test_dnf_repo.py`. It publishes for real with a throwaway key, and has rpm itself check the signature.
