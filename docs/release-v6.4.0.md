**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.4.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Mobile API v1 (the foundation for the next phone app)
The phone app now has a stable, versioned contract with the panel, written down in [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md). The first endpoint is `GET /api/mobile/v1/capabilities`, which tells the app which panel version it is talking to, who the phone is signed in as, and exactly what that phone may do (look, restart a service, run updates, schedule a restart, start a backup). The answers are worked out by the same permission function the panel already uses to allow or refuse requests, so the list cannot say yes where the panel would say no.

All v1 replies use one envelope with a request ID and the server's time, and every v1 error uses one error format. The request ID is also sent back as an `X-Request-ID` header so a problem seen on the phone can be found on the server.

The document also fixes, for everything the app will add later: one event shape shared by alerts, push messages and the audit log, paging rules, safe retries for actions that start work, which actions need which right and which audit record, and the rules the app follows for storing server details and upgrading them.

### Good to know
- Nothing changes in the web panel and nothing about existing phones: current endpoints and tokens work as before.
- No new package and no root helper.
