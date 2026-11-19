**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.5.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: an alert center for the phone app
The panel now keeps a log of what went wrong and when, so the phone app can show an alert history, an unread count and links to the right screen, and can check in the background for anything new while the app is closed. It watches the same alert engine as the Alerts page and writes one event when something new goes wrong (a failed service, a failed or overdue backup, a disk or memory problem, a failing disk, an expiring certificate), a calm "ok" event when a service recovers or a backup problem clears, and events for newly available security updates and for a restart becoming necessary. The same problem is reported once, not on every check.

Each phone has its own read marks, filters and notification registration. They are deleted when a phone is unpaired or revoked, and a revoked phone receives nothing. The log keeps the newest 2000 events for up to 30 days. Events never contain passwords, tokens or certificate fingerprints.

The calls are in [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 9. Delivery is by the phone checking in (polling); the registration already names a provider, so push delivery can be added later without changing the app's other calls.

### Good to know
- Nothing changes in the web panel. Older app versions keep working; they simply do not show the alert center.
- Two new audit lines: `notify_device_registered` / `notify_device_removed` and `notify_prefs`.
- No new package and no root helper.
