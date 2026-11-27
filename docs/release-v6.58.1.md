**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.58.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: release in one command
`tools/release.sh` releases the version in `packaging/VERSION` in one go. It runs these steps in order:
1. The release check, which also builds the .deb.
2. It asks once (type `yes`).
3. It tags and pushes `main` and the tag.
4. It makes the GitHub release, with the .deb and `docs/release-vX.md`.
5. It publishes to the APT repository. gpg asks for the key's passphrase here, on its own line.

**It stops at the first failure,** says what to do, and the release check prints it as the first way to release. Run it again after fixing the problem. Steps that are already done are recognised and passed over: a tag on this commit, a pushed tag, an existing release, a version already in the APT repository. Nothing is done twice.

**Before anything, it checks** that:
- you are on `main` with nothing uncommitted;
- the release notes are there;
- `gh` is signed in.

**It never moves, deletes or replaces a tag or a release.** A tag on another commit, here or on GitHub, stops it.

**Options:**
- `--yes` does not ask.
- `--no-apt` leaves out the APT repository. Without `~/apt` that step is left out anyway.

The panel itself is unchanged.

### Under the hood
- New `tools/release.sh`.
- `tools/release-check.sh` names it.
- Tests: `tests/test_release.py`. It works in throw-away repositories with a stand-in `gh`, release check and apt-publish. It covers:
  - a failed check;
  - no yes;
  - gh not signed in;
  - a failed release, then running it again;
  - a failed publish, then running it again;
  - a tag on another commit, here or on GitHub;
  - changes that are not committed, and not being on `main`.
