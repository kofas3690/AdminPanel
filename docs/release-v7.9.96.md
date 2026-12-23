**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.96_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Choose the weekly report's parts

**Alerts, Weekly report** now has a tick box for each part. Choose any of them; all seven are on to start with, also for settings saved before this version:

- **Disk**, **Services by memory**, **Alerts**, **Backups** and **Restart**, as in 7.9.93.
- **Updates** (new): how many are waiting, how many are security fixes and which, and whether the package list is old.
- **Sign-ins** (new): the last 7 days' sign-ins per account, and how many were from a new address or browser or used a recovery code. It gives account names and counts only, never addresses, since the report may go to a chat.

**Show what it would say** previews the boxes as ticked, before you save. AdminPanel Mobile 0.76.17 has the same choice, for administrators on a full phone.

## Under the hood
- `weeklyreport.PARTS`, `settle()` and `compose(parts=)`. The settings gain `parts`, and the answers gain `part_names`. `GET /api/weeklyreport/preview?parts=` previews a choice. An unknown part is a 422. The phone's `PUT /api/mobile/v1/weeklyreport` takes `parts` too (contract section 55, feature `weekly_report_parts`). The audit row lists the parts.
- New test `tests/test_weekly_report_parts.py`, which also records the answer the app's test uses.
