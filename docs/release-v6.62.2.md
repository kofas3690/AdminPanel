**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.62.2_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the result of an update arrives as an alert
You no longer have to keep a page or the app open to learn how an update ended. Phones now get one alert when it does:
- **From the Servers page:** the server that started it records *debian1 updated to AdminPanel 6.62.2* (**ok**), or *Updating debian1 failed* with the reason (**warning**). With Update all behind, there is one alert per server.
- **From a phone:** the updated server records *testserver1 updated to AdminPanel 6.62.2*, or *Updating testserver1 failed* with the reason. Tapping it opens that server's Updates screen.

Installing AdminPanel restarts the panel. The update still ends after the restart, and the panel's regular event check (every 30 to 60 seconds) reads the result and records the alert, even if no phone is watching. Each result is told once.

Every app version shows these in Alerts, with the general icon.

### Under the hood
- `remote.py`: `_tell()` records `fleet_update_done` and `fleet_update_failed`.
- `mobileselfupdate.py`: `_tell()` records `self_update_done` and `self_update_failed`.
- `mobileevents.py`: `_sweep_selfupdate()`.
- The contract lists the new types (section 7).
- Tests: `tests/test_remote_updates.py` and `tests/test_selfupdate_phone.py`.
