**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.90_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## When the disk would be full

7.9.81 raises an alert when the main disk would be full within 3 days. Now **Free up space** shows the trend every day, well before that, under **Where it is heading**:

- "At the rate of the last week (about 2.5 GB a day), the disk would be full in about 43 days." It is shown in the warning color within two weeks.
- "Not filling up", "The disk is emptying", or "Too early to tell" when there are fewer than 12 hours of readings.
- A small chart of the last week, with a dashed line at full.
- AdminPanel Mobile 0.76.11 shows the same at the top of its Free up space screen, with the date it would be full.

The rate is a straight line through the last 7 days of readings, as the alert uses, but without its minimum rise, so any steady rise counts. A rate that would take more than a year counts as not filling up.

## Under the hood
- New `diskforecast.py` (in MODULES). `GET /api/freespace/forecast` and `GET /api/mobile/v1/freespace/forecast` both return `{percent, total, per_day, days_left, full_at, state, text, span, points}` (contract section 21, feature `freespace_forecast`). Every role and every phone can read it.
- New test `tests/test_disk_forecast.py`, which also records the answers the app's test uses.
