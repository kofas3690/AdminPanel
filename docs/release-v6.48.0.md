**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.48.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the phone app's own alerts arrive at once
Until now the AdminPanel app learned about new alerts only when Android woke it, about every 15 minutes and often later. With phone app **0.38.0** and the free **ntfy** app on the phone, the panel now wakes the AdminPanel app the moment it records an alert. The app asks the panel what is new and shows it, usually within half a minute of the problem starting.

How it works: the ntfy app gives the AdminPanel app a private UnifiedPush address. The app hands it to the panel when *Alerts while the app is closed* is on. When something new goes wrong, the panel sends a tiny wake-up to that address, and the ntfy app passes it on.

- **No alert text goes through ntfy** for this. The wake-up holds only a number; the app fetches the details from the panel itself, over its pinned connection.
- Your choices still apply: alerts held during maintenance, and alerts below the phone's *Tell me about* level, wake nothing.
- The 15-minute check keeps running as a backup.
- The phone must be able to reach the panel at that moment (Wi-Fi or the VPN), exactly as for the 15-minute check.
- The existing *Push to the phone (ntfy)* alerts on the Alerts page are separate and unchanged.

### Safety
- The panel only accepts push addresses on the push server set on the Alerts page or on ntfy.sh, with the shape of a UnifiedPush topic, so a phone cannot make the panel send requests anywhere else. Redirects are never followed. The Alerts page's ntfy access token is sent only to that page's own server.
- Only a paired phone can register an address, and only for itself. Unpairing the phone forgets it. An address the push server says is gone is dropped (`notify_push_address_gone` in the audit log) and that phone goes back to the 15-minute check.

### Under the hood
- New `mobilewake.py`. `mobileevents.py`: the `unifiedpush` provider, `endpoint` and `push_seq` columns, `pref_where()` shared with the background check's filter, and the event check every 30 seconds (was 60) while any phone uses instant alerts.
- `features.instant_alerts` in the capabilities answer. Contract: `docs/mobile-api-v1.md`, section 9.
- No new package: the panel calls the push server over HTTPS itself, as it already does for ntfy alerts.
- Tests: `tests/test_wake.py`.
