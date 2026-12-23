**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.93_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The weekly report

One message a week on the alert channels you already use (email, Telegram, WhatsApp, ntfy). It covers what moves too slowly for an alert:

- **Disk:** how full it is, and when it would be full at last week's rate.
- **Services by memory:** the five biggest, each with its share, and any that keep growing like a leak.
- **Alerts:** how many are open, and which. Muted ones are left out.
- **Backups:** when the last one ran, and whether it succeeded.
- **Restart:** whether one is waiting, and for what.

It is off until an administrator switches it on under **Alerts, Weekly report**, choosing the day and hour (server time; Monday 08:00 to start with). It is never sent twice within 6 days. **Send now** sends it at once, and **Show what it would say** previews it. Every role can read the settings and the preview; only administrators can change or send. A part that can't be read says so, and the rest still goes. Nothing secret goes in it.

## Under the hood
- New `weeklyreport.py` (in MODULES), started with the panel. It checks every 10 minutes whether the report is due. `GET`/`PUT /api/weeklyreport`, `GET /api/weeklyreport/preview` and `POST /api/weeklyreport/send` (administrators change and send; `ADMIN_WRITE`). Recorded in the audit log as `weekly_report_settings` and `weekly_report_sent`.
- New test `tests/test_weekly_report.py`.
