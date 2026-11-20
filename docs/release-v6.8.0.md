**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.8.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: maintenance windows for the phone app
Admins can announce planned work from the phone: `POST /api/mobile/v1/maintenance` starts a window now or at a chosen time (5 minutes to 24 hours, up to 30 days ahead, with an optional reason). While a window with muting is active, new alerts are **held**: they are still recorded and still listed (marked `muted`), but they do not raise the unread count and are not delivered to a phone's background check. Nothing is hidden or deleted. The start and the end of a window are announced as alerts of their own, and the end says how many alerts were held. An alert that appeared during the window and is still active afterwards is announced again when the window ends.

Only admins can start, plan or end a window (a read-only phone cannot). Every change needs an `Idempotency-Key` (a retry never creates two windows), windows never overlap, and each change is written to the audit log (`maintenance_start`, `maintenance_schedule`, `maintenance_end`) with the phone and request ID. Everyone who can view can see the current and planned windows.

### New: what depends on a service
`GET /api/mobile/v1/units/dependents?name=...` lists the units that depend on a service, with their state, so the phone can warn "3 running services depend on this" before you stop or restart something. It is read-only.

Details: [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 13. The capabilities answer now says `"maintenance": true` and `"service_dependents": true`.

### Good to know
- The alert log gains a `muted` column; it is added automatically on first start and old events count as not held.
- The web panel's own alert page is unchanged. Older app versions keep working; they do not know about held alerts and will list them like any other.
- No new package is needed.
