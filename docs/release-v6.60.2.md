**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.60.2_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: apply an update kit in one command
`tools/apply-kit.sh` applies an update kit in one command. Give it the kit and the sha256 from the message the kit came with:

```bash
tools/apply-kit.sh ~/adminpanel-6.61.0-only.tar.gz SHA256
tools/release.sh
```

**Before anything changes, it checks:**
- **The file:** its sha256 must be the one given. A different file is refused, with what to do.
- **The archive:** only plain files and folders inside `adminpanel-X-only/`, with no absolute paths, no `..` and no links, and it must have its apply script, finish script and patch.
- **The repo:** it must be at the version the kit needs. A kit already applied is passed over, so running it again after a failure is safe. One out of order is refused, with which to apply first.

**Then it applies the kit:** it unpacks the kit into a fresh folder of its own (`~/.cache/adminpanel-kits`) and runs its apply script. If the patch does not apply, it says how to put the repo back (`git am --abort`).

**Options:**
- Several kits at once, oldest first: `tools/apply-kit.sh KIT1 SHA1 KIT2 SHA2`. It stops at the first that fails.
- `--release` runs `tools/release.sh` after each kit.

It never pushes, tags or releases unless asked. The panel itself is unchanged.

### Under the hood
- New `tools/apply-kit.sh`.
- Tests: `tests/test_apply_kit.py`. It works on throw-away repositories with kits made the same way as real ones, and covers:
  - a wrong sha256 or name;
  - archives with `..`, absolute paths, links or files outside the kit's folder;
  - the wrong order, and uncommitted changes;
  - two kits in a row, and running them again;
  - a patch that does not apply;
  - `--release`.
