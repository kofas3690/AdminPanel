**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.68.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: fix another server's clock from the Servers page
Since 6.67.0 the Servers page shows when a server's clock is off. A server whose clock is off cannot be signed in to (its sign-in codes fail), but the bridge still reaches it over SSH. So a server that is also on the remote list now has a **Restart network time** button next to its red **Clock** label.

- **What it does:** the same as the button on that server's own Date & time page (6.65.0). Its time service restarts, and with chrony its clock is corrected as soon as a time server answers. It takes up to about 20 seconds, then the page shows the server again with the new difference.
- **Allow it once on that server:** `sudo adminpanel-setup remote-clock on`. This adds a sudo rule for exactly that one helper command, and nothing else. `remote-clock off` removes it, `remote-clock show` says which it is, and `remote-disable` removes it too.
- **Who can use it:** administrators only, like everything else that changes another server. Every try is in the audit log (`remote_clock_resync`).
- **Setting the clock from the hardware clock is never offered from here.** That needs someone at that server to compare its hardware clock with a clock they trust, so use its own Date & time page for it.

Both servers need 6.68.0. An older server answers that it must be updated first.

### Under the hood
- **`actions.py`:** `clock_info()` (what that server's own `clockhealth.py` says, plus `allowed`, which is asked with `sudo -n -l` and runs nothing) and `clock_resync()`.
- **`bridge.py`:** the operations `clock.info` and `clock.resync`. Neither takes arguments. `clockhealth.py` is now installed next to the bridge.
- **`remote.py`:**
  - `GET /api/remote/clock?host=` and `POST /api/remote/clock/resync`.
  - `call()` can wait longer for an answer: 60 seconds for this operation.
- **`fleet.forget_remote()`:** after a fix, that server is looked at afresh instead of from the 15-second cache.
- **New `tests/test_remote_clock.py`:** covers the bridge on the managed server (not allowed yet, then allowed, no arguments) and the routes (operators look, administrators fix, a refused fix, an older server, an unknown server). It also covers the audit log, the setup command and its sudo rule, the package and the page.
- **No new packages.**
