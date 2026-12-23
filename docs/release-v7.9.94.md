**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.94_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The weekly report on the phone

AdminPanel Mobile 0.76.15 adds **More, Weekly report**. It shows the report's settings, its channels, when it was last sent, and what it would say now. Administrators on a full phone can also switch it on, choose the day and hour, and send it now, as on the Alerts page.

## Under the hood
- New `mobileweekly.py` (in MODULES): `GET /api/mobile/v1/weeklyreport`, `PUT /api/mobile/v1/weeklyreport` and `POST /api/mobile/v1/weeklyreport/send`, the last two with an Idempotency-Key (contract section 55). Capability `weekly_report_manage` (administrators on a full phone), feature `weekly_report`. Changes are recorded in the audit log as on the web, with the phone.
- New test `tests/test_weekly_report_v1.py`, which also records the answers the app's test uses.
