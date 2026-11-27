**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.57.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: a failed signature no longer leaves the APT repository half-published
`tools/apt-publish.sh` is the tool you use to publish a release. When gpg could not sign the index (for example *gpg: signing failed: Timeout*, because no one typed the key's passphrase in time), the new package had already been copied in. `~/apt` was then left with changes, so the next `--push` refused to run. Now:
- **The key is tried first.** Before anything is changed, it signs a small test text, so gpg asks for the passphrase at the start. If that fails, it stops and says nothing was changed, and how to run it again.
- **Failures part-way are undone.** If anything fails after that, the run puts back what it changed. That means the copied packages, the index, the signatures, `key.asc`, `fingerprint.txt` and `README.md`. Pressing Ctrl+C does the same. Once the index is complete and signed, nothing is undone. A failed push keeps its commit, as before.

The panel itself is unchanged.

### Under the hood
- `tools/apt-publish.sh`: the packages are checked first and copied only after the key has signed. An `EXIT` trap puts the APT repository back from a copy taken before the first change.
- Tests: `tests/test_apt_publish.py`, with a gpg that fails on purpose at the test signature, the index signature, the second signature, and on a first publish into an empty folder.
