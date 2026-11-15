**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.8.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **SSH server** (a tab in the *Accounts* group, after *SSH keys*). The effective settings of the SSH server, read with `sshd -T`, for the options that matter most: root login, password sign-in, key sign-in, empty passwords, X11 and TCP forwarding, user environment, sign-in attempts, login grace time, idle checks and sessions per connection. Each row shows the current value (green when it matches the recommended one, amber when it differs), the value saved by the panel and the recommended value. The port and PAM are shown for information. **Set** writes the value to the panel's own file, `/etc/ssh/sshd_config.d/00-adminpanel.conf`, which is read before the other files in that folder, and **Forget** removes it.
- **Safe by design.** Every change is checked with `sshd -t`, the effective value is read back with `sshd -T`, and only then is the service reloaded (not restarted, so open sessions stay connected). If the check fails, if another line in `sshd_config` overrides the value, or if the reload fails, the old file is put back and the message says why. The panel refuses changes that could lock everyone out: passwords off while no account has an SSH key (or key sign-in is off), key sign-in off while passwords are off, and root login off when no ordinary account exists. *Forget* is refused if it would leave no sign-in method.

### Fixed
- `adminpanel-selfcheck` now also checks that the Kernel settings helper (added in 5.7.0) is installed with the right owner and permissions.

### Security note
- A new root helper, `adminpanel-sshd`, accepts only `list`, `set`, `forget` and `check`. It can read and write only the twelve listed keys with their own allowed words or ranges, and it changes nothing outside its one drop-in file (replaced atomically). The sudo rules use a single trailing `*` per command, which both classic sudo and sudo-rs accept. Every change is recorded in the audit log. The remote-management account (Servers page) does **not** get these rules.
