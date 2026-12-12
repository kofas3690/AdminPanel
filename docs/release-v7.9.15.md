**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.15_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the File manager stuck on "Connect again"
On Kali, a folder first waited until nginx gave up ("Request failed (504)"). After that, every folder said "Not connected as that account. Connect again.", and connecting again did not help. Only restarting the panel did.

The panel keeps one SSH connection per account, and each listing, download or command opens a session on it. OpenSSH allows only so many sessions on one connection (`MaxSessions`, 10 by default). A request that hung kept its session, and once the limit was reached sshd refused every new one ("Secsh channel open FAILED: open failed: Connect failed" in the panel's log). The panel said "Connect again", but kept that full connection, so Connect handed the same one back.

- **A connection that refuses a session, has dropped, or stops answering** is now closed and forgotten, so Connect makes a fresh one. The message says which: "The SSH server refused another session on this connection, so it was closed. Connect again." or "The SSH connection stopped answering. Connect again."
- **No more waits until a 504:** file transfers and commands over that connection give up after 60 seconds, so a hung request no longer holds a session.
- **Commands** (free space, folder sizes and the rest) always close their session, including when they fail or time out.

### Under the hood
- `fs.py`: `drop()` and `BROKEN`; `sftp_for()`, `run()` and downloads close and forget a connection on a refused channel, a dropped connection or a timeout; `IO_TIMEOUT = 60` on every SFTP channel; `run()` closes its channel in `finally`.
- New test: `tests/test_fs_sessions.py`. It was also run here against a real OpenSSH server with `MaxSessions 3` and three sessions left open. The old code gave the log line from Kali and kept the full connection; the new code closed it.
