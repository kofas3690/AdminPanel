**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.43_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Dashboard (System, Dashboard)
In the manner of Grafana: one page of graphs on one time range.
- **The graphs:** CPU, memory, disk (/), load (1 minute), temperature, network (down and up), and the response times of the Uptime monitors (websites, TCP ports, ping), one line each, with the stretches where one failed in red.
- **The time range:** 1 hour, 6 hours, 24 hours, 7 days or 30 days; the page remembers your choice. It refreshes every minute, which can be switched off.
- **Read them together:** hover any graph, and every graph shows its value at that moment, with a line across all of them.
- **Zoom:** drag across any graph to zoom all of them into that stretch (10 minutes or more). **Zoom out** doubles it; **Back to the range**, or Escape, returns.
- **Each graph says:** the latest value, and the lowest, average and highest in the window. Over a long range each point is an average (over 30 days, of 3 hours), so a short peak looks lower than it was. The graph says so; zoom in to see it.
- **Alert levels:** memory and disk show their alert levels from the Alerts page's settings as dashed lines.

**Readings are kept 30 days**, no longer 7: the Overview's graphs gain a 30-day range on the Dashboard. That is one small row a minute, about 2 MB a month in the panel's database.

### Under the hood
- `metrics.py`: keeps 30 days; `series_between()` and `window()`; `GET /api/metrics` takes `start` and `end` (a window of 10 minutes to 30 days) and gives `load1` and `temp`, and the range `30d`.
- `uptime.py`: `history_between()`; `GET /api/uptime/series` (every monitor with a response time, over a range or a window); `/api/uptime/{id}/history` takes a window and `6h`.
- The phone's ranges stay as they were (`mobilemetrics.py`, `mobileuptime.py`); `retention_seconds` now says 30 days.
- New page: `static/dashboard.html`, `static/page/dashboard.js`. New test: `tests/test_dashboard.py`.
