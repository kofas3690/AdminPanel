**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.21_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### File manager: faster downloads, and a test against a real SSH server
7.9.20 fixed folder listing with Kali's OpenSSH 10. This release goes over the File manager's other ways of talking to the SSH server.

- **Downloads are about six times faster.** Each SFTP session now has a 16 MB window instead of paramiko's 2 MB, so a download no longer stops to wait for window updates. Downloads now read the file plainly, one request after another, instead of sending 32 requests at once. The SSH server is this machine, so a request costs no network round trip, and nothing is left unanswered if a download stops early. Measured here: about 4 MB/s before, about 27 MB/s now.
- **A new test runs the whole File manager against a real SSH server** before each release, with OpenSSH's own `sftp-server` and with `internal-sftp`. It starts its own `sshd` on a free local port, for the account that runs the test. Every step has a time limit, so a hang fails the test instead of stalling it. The steps:
  - listing a folder of 700 files;
  - a new folder and a new file;
  - opening and saving text;
  - a 6 MB upload, and the download compared byte for byte;
  - a download link, rename, permissions, copy and move;
  - a link to a folder, a folder's size, and delete;
  - a missing folder;
  - using the connection again afterwards.
  
  Where `sshd` is not installed, the test says so and passes.

### Under the hood
- `fs.py`: `SFTP_WINDOW` (16 MB) is passed to `open_channel()` by `new_sftp()`; `_stream()` no longer uses `prefetch()`.
- New test: `tests/test_fs_real_sshd.py`. `tests/test_fs_sessions.py` follows the new `open_session` argument.
