**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.51_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### The two maintenances, joined
The panel had two kinds of maintenance window:
- **Whole-server maintenance** (6.8.0, started from the phone's Maintenance screen) holds every alert. They are still recorded, but nobody is notified.
- **Uptime maintenance** (7.9.49) stops chosen monitors from being checked.

They did not know about each other: during a whole-server maintenance, for a reboot say, the uptime monitors kept checking from a server that was restarting, and filled their history with false failures.

Now a whole-server window that holds alerts **puts every uptime monitor in maintenance** while it is on:
- the monitors are not checked;
- they show Maintenance;
- they raise no down alert;
- the time does not count against their uptime, and their history shows it as a blue band.

On the **Uptime** page (and in the phone app's Uptime list) the window is listed as **Whole server**, with its reason. Administrators can **End now**, or **Cancel** a planned one, from there too. It is still made, and changed, on the phone. A whole-server window that does not hold alerts leaves the monitors alone.

### Under the hood
- `uptimemaint.py`: `server_active()`, `_server_rows()`, `server_view()` and `end_server()` read and end `mobilemaint`'s windows. `active_for()` and `periods()` count them. They are listed with the id `fffff` and the window's number in 7 hex digits, so that app 0.68.0 can show and end them. New uptime windows never get such an id (`new_id()`).
- `mobileuptime.py`: the phone's list marks them (`server: true`). Ending one from the phone also needs the `maintenance` capability.
- Contract section 45 has a note; new test `tests/test_uptime_server_maint.py`.
