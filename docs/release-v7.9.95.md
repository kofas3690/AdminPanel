**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.95_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Sign-in history per account

The panel now keeps each account's sign-ins for 90 days (at most 200 per account). **Panel access**, under the known addresses and browsers, has **Recent sign-ins**: each sign-in, newest first.

- Each shows when, the address, the browser, and what was new about it (new address, new browser, a recovery code, or the very first sign-in). Unusual ones are in the warning color.
- It also says whether that session is **still signed in**, **ended**, or is **this one**.
- Administrators see anyone's history with the account picker from 7.9.92. Others see only their own.
- AdminPanel Mobile 0.76.16 shows the last 30 on the phone.
- The history starts with this version, so earlier sign-ins are not in it.

## Under the hood
- `signin_hooks.remember()` runs on each sign-in. `recent()` adds each session's state from the live session list. The answers of `GET /api/signinnotice/known` and `GET /api/mobile/v1/signins/known` gain `recent` (contract section 54, feature `signin_history`).
- New test `tests/test_signin_history.py`, which also records the answer the app's test uses.
