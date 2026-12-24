**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.99_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Failed sign-in attempts in the history

**Panel access** now has **Failed attempts** under Recent sign-ins: each failed sign-in to the account in the last 90 days, newest first. You can see a guessing attack there before it locks anyone out.

- Each row shows when, the address, the browser, and what was wrong. Tries from the same address and browser within an hour are one row, with how many tries.
- **Right password, wrong code** (in red) means someone has the password: change it. A row that caused a lock-out says so.
- Only accounts that exist are recorded, not made-up names. At most 300 per account are kept.
- Administrators see anyone's with the account picker; others see their own.
- The weekly report's **Sign-ins** part now also counts failed attempts, and how many had the right password.
- AdminPanel Mobile 0.76.19 shows them on the phone.

## Under the hood
- `auth.login` notes whether the password was right, without checking it a second time. `signin_hooks.remember_failure()` and `failed()`. The answers of `GET /api/signinnotice/known` and `GET /api/mobile/v1/signins/known` gain `failed` (contract section 54, feature `signin_failed`).
- New test `tests/test_signin_failed.py`, which also records the answer the app's test uses.
