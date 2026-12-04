**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.2.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf install ./adminpanel-7.2.1-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: releases from any machine
GitHub now builds every release. On any machine, you apply the update kit and run `tools/release.sh`, which checks it there, then tags and pushes. GitHub then runs the release check, builds the `.deb` and the `.rpm`, and makes the GitHub release. Then it waits for you to approve publishing the APT repository (in the GitHub app or on the website), and signs it with a **signing subkey**. Your main key never goes to GitHub. The setup, done once: [docs/RELEASING.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/RELEASING.md).

**For servers:** installing 7.2.1 adds the signing subkey to the APT repository's key on servers that use the repository. It does this only when the server's key has the same main fingerprint, so a package can never swap your key for another. Releases signed by GitHub from 7.2.2 on are then accepted. A server that misses 7.2.1 needs its key fetched once again; the command is in RELEASING.md.

**`tools/sync.sh`**, for moving between machines, shows where a copy stands against GitHub:
- commits behind or ahead;
- changes not committed;
- tags made but never pushed;
- your APT repository folder, if this machine has one.

`tools/sync.sh --pull` brings the copy up to date, by fast-forward only. It never pushes, and when two machines applied the same kit it says how to choose.

### Fixed (from the first test of the .rpm on Fedora)
- The panel's service now describes itself as "Admin panel for Linux servers", not "for Ubuntu and Debian servers".
- Removing the .rpm (`sudo dnf remove adminpanel`) now also names the command presets it keeps in `/etc/adminpanel`, and how to remove them.

### Under the hood
- **New `.github/workflows/release.yml`:** started by a tag `vX.Y.Z` that is on main.
  - The build job runs `tools/ci-build.sh`: the full release check, then the `.deb` and the `.rpm`.
  - The publish job runs `tools/ci-publish.sh` only after approval of the `apt-publish` environment, the only place the secrets live. It refuses the main key's secret part, and reaches the APT repository with a deploy key over SSH, with GitHub's published host key pinned.
  - No third-party actions run, only `git`, `gh` and this repository's scripts. The release check now refuses a workflow that uses one.
- **`tools/apt-publish.sh`:** signs with exactly one key, the main key unless `APT_SIGNER` names a subkey. It can read the passphrase from a file (`APT_PASSPHRASE_FILE`).
- **`tools/release.sh`:** with the workflow, stops after the push and says how to follow and approve the run. `--local` does everything here as before.
- **New `tools/ci-setup.sh`:** the one-time setup. It makes the subkey, puts the public key into the package and commits it, then makes the environment that only you can approve, its secrets and the deploy key. It asks before each step; `--check` only shows what is set up.
- **New `tools/check-apt-keyring.sh`:** the key the package carries must be public only, with a valid signing subkey. The release check runs it when the workflow is there.
- **The .deb's postinst** updates `/usr/share/keyrings/adminpanel.gpg` as described above (step 4c).
- **New:** `docs/RELEASING.md`, and the test `tests/test_ci_release.py`.
