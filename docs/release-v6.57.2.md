**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.57.2_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: building never waits for a password
`packaging/build.sh` checks the sudo rules with `visudo`. That program lives in `/usr/sbin`, which is not on a normal user's PATH on Debian. The build then fell back to `sudo visudo`, which waited for your password with nothing on the screen. That is why applying 6.56.0 seemed stuck. Now:
- **visudo is found** in `/usr/sbin` even when it is not on the PATH. Any user may run it on a file, so no sudo is needed.
- **sudo is never asked for a password.** It is used only with `-n`, and only when it needs no password. Otherwise the build says the check was left to `tools/release-check.sh`, which checks the same rules.
- **A real mistake in a rule still stops the build,** with visudo's message.
- **The release check finds visudo in `/usr/sbin` too.**

The update kits now show the whole build as it runs, instead of only its last line.

### Fixed: publishing with a path like dist/adminpanel_X_all.deb
6.57.1 changed into the APT repository before copying the package, so `tools/apt-publish.sh --push dist/adminpanel_6.57.1_all.deb` said *cannot stat* and undid itself. The path is now made full first, so the release steps work as written.

The panel itself is unchanged.

### Under the hood
- `packaging/build.sh`, `tools/release-check.sh`, `tools/apt-publish.sh`.
- Tests: `tests/test_build_noprompt.py` runs the real build:
  - with a PATH without `/usr/sbin`;
  - with a visudo that cannot run;
  - with a mistake in a rule;
  - with a sudo that would wait for a password unless `-n` is given.
- `tests/test_apt_publish.py` also publishes with a relative path.
