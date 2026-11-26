**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.50.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### For maintainers: publishing to apt is one command
After `gh release create`, this publishes the release to the APT repository, commits, pushes, and waits until GitHub Pages serves it:

```bash
tools/apt-publish.sh --push dist/adminpanel_6.50.0_all.deb
```

- **Safe start.** It refuses to begin if `~/apt` has changes of its own, so a push holds only this release, and it first takes what the remote has (`git pull --ff-only`).
- **Your name on it.** It commits as the git user of the AdminPanel folder.
- **It checks the result.** It works out the address from the GitHub remote (`--url` to give another) and waits until that address serves exactly the new signed index, up to 5 minutes (`--wait`). If Pages is slower it warns; the push is done either way.
- `--resign --push` signs the index again and pushes it, for `--valid-days`.
- Without `--push` it works as before and prints the commands.

The release check's last lines now show this one command once `~/apt` exists.

### Under the hood
- `tools/apt-publish.sh`, `tools/release-check.sh`, `docs/INSTALL.md`. No change to the panel itself.
- `tests/test_apt_publish.py`: a throw-away remote: refused with its own changes, pushed and live, catching up with the remote first, nothing to push, and not live in time.
