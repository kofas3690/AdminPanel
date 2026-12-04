**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.2.2_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf install ./adminpanel-7.2.2-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

This is the first release built and published by GitHub: the tag started the release workflow, which built the `.deb` and the `.rpm`. The APT repository was signed with the signing subkey after approval.

### Fixed
- **Setting up two-step verification** (`sudo adminpanel-setup`, `sudo adminpanel-setup 2fa`) offers the panel user who does not have it yet; press Enter to take it. A name that is not a panel user is asked again, with the panel's users listed. Before, one typo (a user made as `fedore`, then typed as `fedora`) ended the step with only "No such user". Three wrong names still end it.
- **A stopped SSH server:** setup and the self-check now say how to start it, by its name on that system: `sudo systemctl enable --now sshd` on Fedora, `... ssh` on Debian and Ubuntu. Fedora installs it stopped. When it is not installed at all, they say how to install it, as before.

### Under the hood
- `enroll_2fa.py`, `adminpanel-setup` and `adminpanel-selfcheck` are changed.
- New test: `tests/test_setup_names.py`.
- **GitHub's build** now installs the exact package versions servers get (`packaging/live/requirements.lock`), plus the pinned test tools in the new `tools/test-requirements.txt`. Among them is the web test client that the tests need and the panel does not. A fresh environment without it failed 77 tests. The build also sets git's name and email to Kofi's, for the tests' throw-away commits; GitHub's machine has none.
