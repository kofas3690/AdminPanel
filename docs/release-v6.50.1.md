**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.50.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

This includes everything from 6.50.0 (`tools/apt-publish.sh --push`), which was not released on its own.

### Fixed: publishing the same version again signed the index again
Running `tools/apt-publish.sh` with a package that was already in the repository rebuilt and re-signed the index anyway. The index carries the time to the second, so a repeat a second later always had changes, and `--push` pushed a new commit for nothing. This also made the release check's `test_apt_publish.py` fail on some runs. Now, when every package given is already there, it says *Nothing new to publish* and changes nothing. To sign the index again on purpose, use `--resign`.

### Under the hood
- `tools/apt-publish.sh`, `tests/test_apt_publish.py` (now also a second later, as on a real machine). No change to the panel itself.
