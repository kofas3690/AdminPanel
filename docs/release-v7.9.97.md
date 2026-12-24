**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.97_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Security fix: other accounts' sessions

Until now, any account, even a viewer, could see every account's sessions on the Security page (address and browser), and could sign out an administrator. **Sign out everywhere else** also signed out every other account. Now:

- An administrator still sees and can end every account's sessions. Their **Sign out everywhere else** still covers every account.
- Everyone else sees and ends only their own sessions, and sees only their own sign-in activity there.
- The audit row of **Sign out everywhere else** now says whether it covered every account or just their own.

## End a session from the recent sign-ins

**Recent sign-ins** (Panel access) now has **End it** on each sign-in that is still signed in. That browser is signed out at once. Anyone can do it for their own account, and administrators can do it for the account they picked. It is refused for the session you are using (use Log out), and for a session that is not that account's. AdminPanel Mobile 0.76.18 has it too.

## Under the hood
- `security.is_admin()`. `GET /api/security/status` now lists every session for administrators only, and gains `all_accounts`. `revoke` and `revoke-others` keep to the account for others.
- `signin_hooks.end_session()` ends only a session in that account's history. `recent` gives an active row its `id`. `POST /api/signinnotice/known/end {id, account?}` and `POST /api/mobile/v1/signins/end` (Idempotency-Key; contract section 54, feature `signin_end_session`) are both recorded as `session_revoked`.
- New tests `tests/test_session_scope.py` and `tests/test_signin_end.py`. The latter also records the answer the app's test uses.
