**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.91_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The disk forecast on the phone's Home and widget

The phone's summary now also says when the main disk would be full at last week's rate (7.9.90). With it, AdminPanel Mobile 0.76.12 shows "full in ~12 days" under its Home disk gauge, and on the home-screen widget, once that is within a month.

## Under the hood
- `GET /api/mobile/summary` gains `disk_forecast: {state, days_left, full_at}`, from `diskforecast.brief()`. It is worked out at most every 10 minutes, since the summary is asked for every few seconds. It is null when it cannot be told, and a failure never affects the rest of the summary (contract section 21).
- `tests/test_disk_forecast.py` covers it, and records the summary the app's test uses.
