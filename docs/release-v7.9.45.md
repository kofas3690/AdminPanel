**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.45_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Dashboard on the phone (with app 0.66.0)
The phone's Performance screen becomes the Dashboard (7.9.43) in your pocket:
- **30 days** next to 1 hour, 6 hours, 24 hours and 7 days.
- **Network** down and up on one chart.
- **The Uptime monitors' response times** (websites, TCP ports, ping), with failed checks in red, one chart each.
- **Double-tap to zoom:** all the charts zoom into that stretch; **Zoom out** and **Back** return. Touching a chart still shows every chart at that moment.

Older apps keep working as before: they ask for the four ranges and ignore the network values they do not know.

### Under the hood
- `mobilemetrics.py`: `GET /api/mobile/v1/metrics/history` takes `range=30d`, and `start` and `end` for a window of 10 minutes to 30 days (`range: "window"` in the answer), and gives `rx` and `tx` (bytes a second); new `GET /api/mobile/v1/metrics/monitors` (each monitor's points as `[t, ok, ms]`), for anyone who may view.
- `features.metrics_dashboard`; contract section 43.
- New test: `tests/test_mobile_dashboard.py`, which also records the app's fixtures.
