**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.49.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: install and update AdminPanel with apt
AdminPanel can now be published as a signed APT repository on GitHub Pages, so others install it with `sudo apt install adminpanel` and get new versions with `sudo apt upgrade`. How to add it, limited to AdminPanel only: *Install from the APT repository* in [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md). Downloading the .deb from this page works as before.

### For maintainers: `tools/apt-publish.sh`
Adds a release to the repository, rebuilds the index for every architecture and signs it. It refuses to publish:
- anything that looks like a private key, in the APT repository folder or the source folder;
- any package other than AdminPanel, so the repository can never offer a replacement for a system package;
- a version that is already published with different contents.

It warns when the signing key expires within 90 days, and when the README does not show the key's fingerprint yet. `--valid-days N` makes the signed index expire (run `--resign` and push before then), so nobody can keep serving an old index to hide a fix. `--check` only runs the checks. Nothing is pushed for you. One-time setup: *Publishing to the APT repository* in docs/INSTALL.md. The release check now prints the publish command too, once `~/apt` exists.

### Under the hood
- New: `tools/apt-publish.sh`, `tests/test_apt_publish.py` (a throw-away key and repository; a real `apt` client must accept it, pick the newest AdminPanel through the pin, and refuse a changed index). The test is skipped where `apt-utils` is not installed.
- No change to the panel itself.
