**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.9.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: records for the phone app (admins)
An admin's phone can now read three things, all redacted by the panel before they leave it:
- **Audit log** (`/api/mobile/v1/audit`): who did what, from which device, with what result. Filter by person, action, result and time (1 hour to 30 days or an exact window) and search; pages never shift when new lines are written meanwhile.
- **Incident timeline** (`/api/mobile/v1/timeline`): alerts (held ones marked) and notable actions merged into one chronology for up to 7 days. If one source cannot be read, the answer says so instead of silently leaving it out.
- **Incidents** (`/api/mobile/v1/incidents`): bursts of warning or critical alerts from the last 30 days, so you can pick "what happened Tuesday night".

Only a short list of harmless fields is ever passed on (never paths, commands, passwords, keys, codes or file contents), and every address comes with a masked twin so an export can leave the last part out. The web audit page is unchanged and still admin-only; operators, viewers and read-only phones get 403 from the new calls.

Details: [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 14. The capabilities answer now says `"audit": true`, `"timeline": true` and `audit_view` is true for an admin's phone.

### Good to know
- Nothing is stored or changed: these calls only read the existing audit log and alert history.
- No new package is needed. Older app versions keep working and simply do not show the new screens.
