**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.3.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Nothing changes until you pair a phone. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: pair phones with the panel (Accounts, Panel access, Phones)
This is the groundwork for the Admin Panel mobile app. It adds safe, separate phone access without ever putting your password on a phone.
- **Pair with a square.** Type your password and a current code, name the phone and press **Add phone**. The panel shows a QR code (and a typed code) that works **once** and expires after 10 minutes. The square carries the panel's address and its certificate fingerprint, so the app can check it is talking to your server and not an impostor.
- **A token, not a password.** The phone receives a long random token. The panel stores only a hash of it (`phones.json`, mode 600), so a copy of the file cannot be used to sign in. Tokens are never written to the audit log.
- **Narrower than a browser.** A phone can read the dashboard, alerts, services, backups and updates, and do the everyday actions: restart or stop a service, start a backup, run updates, set or cancel the reboot schedule. It can **never** open the Terminal or File manager, change people, roles, passwords or two-step settings, edit the allow-list, power off, or pair more phones. Denied tries are logged as `role_denied`.
- **Look-only phones.** Tick *Look only* and the phone behaves as a viewer: it can see everything it is allowed to and change nothing.
- **Still bound by the person's role.** A phone belongs to the person who paired it. Demote them and their phones lose rights at once; remove them and their phones are deleted.
- **Control.** Each person can pair up to 5 phones and see and revoke their own; administrators see all. A revoked phone stops working immediately. A phone unused for 90 days expires by itself.
- **Same walls as the browser.** The sign-in address list applies to phones too, wrong pairing codes are rate limited per address, and the audit log records `phone_pair_started`, `phone_paired`, `phone_pair_failed`, `phone_revoked` and `phones_removed`.
- **One call for the app's home screen:** `GET /api/mobile/summary` returns the host, load, memory, disk, network, alert counts, backup state and whether a reboot is pending.

### Good to know
- The fingerprint shown is that of the certificate in `/etc/ssl/certs/adminpanel.crt`. If you replace the certificate, pair phones again.
- No new package and no root helper.
