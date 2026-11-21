**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.25.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Security scan clean-up (no change in what the panel does)
- The bandit scan now reports **no medium or high findings**. Each of the 15 was read, and none was a real hole:
  - 10 SQL notices (approvals, maintenance windows, alert centre, performance history) build their text only from fixed module constants or a number checked to a range; every value from a request is bound as a parameter. Each is marked `# nosec B608` with that reason.
  - 2 SSH command notices (file manager and remote servers): one runs only shell-quoted, base64-wrapped arguments, the other a fixed command with the request sent as JSON on stdin. Marked `# nosec B601`.
  - 1 temp-folder notice (the Terminal's key goes to the RAM folder `/dev/shm` so it never reaches a disk). Marked `# nosec B108`.
  - 1 weak-hash notice: the audit record id is a short SHA-1 of the record. It is not a security hash, so it is now marked `usedforsecurity=False` (the ids do not change).
  - 1 URL notice: alerts now refuse any address that is not `http://` or `https://` before opening it (a small hardening; the built-in services already use https).
- `tools/release-check.sh` now treats a new medium or high bandit finding as a failure.
- New test `tests/test_bandit_fixes.py`.
