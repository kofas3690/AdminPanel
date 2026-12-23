**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.92_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Administrators manage others' known sign-ins

7.9.89 let each account see and forget the addresses and browsers it has signed in from. Now an administrator can do it for anyone, for example after a person lost a laptop:

- **Panel access, Where I have signed in from** has an **Account** picker for administrators. Choose a person to see their lists, with first and last seen, and **Forget** one for them. The next sign-in from it gets a notice again, and nothing is signed out.
- AdminPanel Mobile 0.76.14 does the same for administrators on a full phone.
- Others still see only their own account. A look-only phone, even an administrator's, also sees only its own.
- The audit log row (`signin_known_forgotten`) now names the account as well as who did it.

## Under the hood
- `?account=` on `GET /api/signinnotice/known` and `GET /api/mobile/v1/signins/known`, and `account` in the body of both `forget` calls. Administrators' answers carry `accounts`, the names of every account. Others get 403, and an unknown account is 404 (contract section 54, capability `signin_known_any`).
- New test `tests/test_signin_known_any.py`, which also records the answer the app's test uses.
