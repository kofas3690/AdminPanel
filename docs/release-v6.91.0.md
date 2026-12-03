**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.91.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: an SSH key check
Guides for web SSH terminals often tell you to turn old settings back on, loosen folders, or leave a key without a passphrase on the server. The panel now notices these things, says why they matter, and fixes them in one click.

**Security check** (Users → Security check) has two new items:
- **Old SHA-1 RSA signatures.** Warns when the SSH server accepts `ssh-rsa` (SHA-1) signatures, and names the file that turns them on, such as a guide's `/etc/ssh/sshd_config.d/99-allow-rsa.conf`. OpenSSH turned SHA-1 off by default in version 8.8.
- **SSH keys and home folders**, for every account that can sign in:
  - a home folder others can change (SSH then refuses that account's keys) or read;
  - `~/.ssh` or `authorized_keys` open to others;
  - weak keys (RSA under 2048 bits, DSA);
  - the private half of a login key kept in that same account's `~/.ssh` without a passphrase. Whoever can read that file can sign in.

**SSH server page:**
- **Turn SHA-1 off** writes `PubkeyAcceptedAlgorithms -ssh-rsa,ssh-rsa-cert-v01@openssh.com` into the page's own file. That file is read first, so it overrides any later file without changing it. As with every setting there, the change is checked with `sshd -t`, read back with `sshd -T`, and undone on any failure.
- **RSA keys keep working.** Current SSH programs, including the panel's own Terminal, sign with SHA-2 (`rsa-sha2-256` or `rsa-sha2-512`). This was tested with a 4096-bit PEM RSA key against OpenSSH 9.6.
- **Forget** stops overriding.

**SSH keys page:**
- **A card per account** with what it finds, and two fixes:
  - **Fix permissions:** home folder 750, `.ssh` 700, `authorized_keys` 600;
  - **Delete it from this server:** for a login key's private half. Only a file that really is the private half of a key that signs in to that account can be deleted, never a deploy key or anything else.
- **Keys with options are listed now**, including the `from="127.0.0.1,::1"` line the Terminal's **Generate a key pair for the panel** gives. Before, they were hidden as "other lines". There's a new **Works from** column, and RSA keys show their size.
- **Only from this server** limits a key to the panel's Terminal and Files: `from="127.0.0.1,::1"`, no forwarding. Then, even if the key leaks, it doesn't work from other computers.
- **Adding a key** now accepts options that only take power away (`from=`, `no-…-forwarding`, `no-pty`, `no-user-rc`, `restrict`). `command=` and `environment=` are still refused, and so are weak keys.

Nothing ever reads out a key: the checks report file names, sizes, fingerprints and yes or no.

### Under the hood
- **`adminpanel-sshkeys`:**
  - `parse_full` reads options and RSA sizes.
  - New commands: `health USER`, `restrict USER FINGERPRINT`, `fixperms USER` and `delete-private USER FILE`.
  - Each works as that user (links are never followed).
  - Private keys are recognised in OpenSSH and PEM (PKCS#1, PKCS#8) files. Their passphrase is detected, and they are matched to `authorized_keys` by fingerprint.
- **`adminpanel-sshd`:** `sha1 off`, `sha1 forget`, and `rsa_sha1` in `list`.
- **`adminpanel-audit`:** `check_ssh_sha1` and `check_ssh_keys`.
- **Sudo rules** allow exactly these commands.
- **Routes:** `GET /api/authkeys/health`; `POST /api/authkeys/restrict`, `/fixperms` and `/delete-private`; `POST /api/sshd/sha1`. Changes are for administrators only, audited as `sshkey_restrict`, `sshkey_fixperms`, `sshkey_delete_private` and `sshd_sha1`.
- **New `tests/test_ssh_keycheck.py`.** It makes its keys at run time, so none is kept in the repo.
- No new packages.
