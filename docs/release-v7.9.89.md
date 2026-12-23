**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.89_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Known sign-in places and browsers

The panel remembers the addresses and browsers each account signs in from. A sign-in from one it doesn't know gets a notice, and paired phones get **Not me**. Until now you could only forget all of them at once, and only an administrator could. Now:

- **Panel access** has **Where I have signed in from**. It lists your account's addresses and browsers (such as "Firefox on Windows"), each with when it was first and last seen, and marks the one you are using now.
- **Forget** one you no longer use, such as a lost laptop or an old office. The next sign-in from it gets a notice again. Nothing is signed out.
- Every role can do this for their own account, because it only makes the notices more watchful. The notice settings stay for administrators.
- AdminPanel Mobile 0.76.6 has it too: **More, Safety, Where I signed in from**.
- Lists from before this version keep working. They gain a "last seen" time from the next sign-in.

## Under the hood
- `signin_hooks`: entries are now `[value, first, last]`, written by `_learn()`. Also `known_list()` and `forget_one()`.
- `GET /api/signinnotice/known` and `POST /api/signinnotice/known/forget {kind, value}`, both open to every role for their own account (roles `ANY_ROLE`).
- Phone: `GET /api/mobile/v1/signins/known` and `POST /api/mobile/v1/signins/known/forget` (contract section 54, feature `signin_known`). Recorded in the audit log as `signin_known_forgotten`.
- New test `tests/test_signin_known.py`, which also records the answers the app's test uses.
