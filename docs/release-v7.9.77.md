**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.77_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## New sign-in alerts on the phone

When someone signs in to the web panel from an address or a browser that the account has not used before, paired phones are told at once: a warning in their Activity and a push notification. A sign-in with a recovery code counts too.

- **Not me.** The alert has a **Not me** button (AdminPanel Mobile 0.75.5). It signs that session out at once, and says to change the password and recovery codes on the web panel. The account's own phones can use it, even a look-only one, since it only takes access away. An administrator on a full phone can use it for any account. Other sessions are not touched.
- **New browsers count, not only new addresses.** The panel learns each account's browsers by name, such as "Firefox on Windows", without versions, so a browser update is not a new device. An account's first browser is learned without an alert. The email and chat sign-in notices name a new browser too.
- **Others' sign-ins are for administrators only.** An administrator's phone sees every account's; anyone else's phone sees only its own: in the list, the unread count and the push.
- **Switch:** Alerts page, Sign-in notices, "Tell paired phones about new sign-ins" (on by default). **Forget my known addresses** forgets the browsers too.

## Under the hood
- `signin_hooks.py`: `device_of()` and the known browsers; the `signin_new` event carries the session's short id (as on the Security page), never the session.
- `auth.py` passes the session's short id to the sign-in hook.
- `mobileevents.py`: `visible()`, applied to the list, the unread count and (in `mobilewake.py`) the push.
- New `mobilesignin.py`: `POST /api/mobile/v1/signins/not-me` (contract section 51); capability `signin_end_any`, feature `signin_alerts`.
- `signinnotice.py`, `static/alerts.html`, `static/page/alerts.js`: the phone switch and the browser count.
- New test `tests/test_signin_alerts.py`.
