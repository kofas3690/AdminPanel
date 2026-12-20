**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.50_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: maintenance windows on the phone (with app 0.68.0)
The Uptime maintenance windows of 7.9.49 come to the phone's **More, Uptime**:
- A monitor in a window shows **Maintenance**, with the window's name and when it ends.
- The windows that are on now or planned are listed above the monitors.
- Administrators on a full phone can **start maintenance now**, for 15 minutes to a day, for all monitors or chosen ones (also from a monitor's own screen), and **end** a window early.

Planned and weekly windows are made on the web. Older apps keep seeing such a monitor as Paused, with the reason in its message.

### Under the hood
- `mobileuptime.py`: every monitor carries `maintenance` (`{id, title, until}` or null). `GET /api/mobile/v1/uptime/maintenance` lists the windows. `POST /api/mobile/v1/uptime/maintenance` starts one now, and `POST /api/mobile/v1/uptime/maintenance/{id}/end` ends one early; both need `uptime_manage` and an Idempotency-Key, and are audited with the phone.
- `features.uptime_maintenance`; contract section 45.
- New test: `tests/test_mobile_uptime_maint.py`, which also records the app's fixtures.
