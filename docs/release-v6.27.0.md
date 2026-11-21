**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.27.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: free-space overview for the phone app
For the phone app 0.26.0, which shows a "Free up space" screen. It opens from a disk alert and from More.
- New read-only call `GET /api/mobile/v1/freespace` (contract section 21): how full the root disk is, and what could give space back (package cache, unused packages and old kernels, the system journal, growing the root volume), the largest first.
- Any role can read it. Nothing can be changed from the phone; cleaning up stays on the web panel (Storage, Free up space), where only administrators can do it.
- The answer holds sizes and at most eight package names, never paths or commands, and is kept for 30 seconds.
- New `features.freespace` flag in the phone capabilities; new test `tests/test_freespace_v1.py`.
