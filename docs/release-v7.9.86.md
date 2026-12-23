**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.86_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Fix: the release check's temporary folders

7.9.85 gave each test its own temporary folder, but the tests that run side by side were not told where the release check keeps its files. Run as a normal user, every one of them printed `mktemp: Permission denied ... "/run.XXXXXX"` and fell back to /tmp. `test_release_parallel.py` caught it as a failure.

- The folder is now made inside the release check's own test folder, which every test run is given. If it cannot be made, the test runs as before, without a message.
- `tests/test_release_parallel.py` checks where the folder is, and that mktemp says nothing. It passes as a normal user as well as root.
