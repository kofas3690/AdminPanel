**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.17.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Panel access (Accounts, then Panel access)
Until now the panel's own administrators could only be managed from the server with `adminpanel-setup`. This page does it in the browser:
- **Administrators**: every panel administrator, whether two-step verification is on, how many recovery codes are left and how many sessions are signed in.
- **Add an administrator**: a name and a password. The new person cannot sign in until you press **Set up**, scan the QR code with an authenticator app and type the first code. The page then shows their ten recovery codes once.
- **Reset two-step** for anyone who lost their phone: a new QR code and new recovery codes; the old ones stop working.
- **Remove** an administrator: they are signed out at once. You cannot remove yourself, and the panel refuses to remove the last administrator who can sign in.
- **Change my password**: your other sessions are signed out afterwards.
- **My recovery codes** and **My sessions**: make a new set of recovery codes, see where you are signed in, and sign out one session or all the others (these used to exist only as hidden API calls).

### Safety
- Every change needs your password and a current six-digit code. A code works once, and wrong tries share the existing sign-in lock-out (429 after five).
- Password rules are the same as the setup command: at least 8 characters and one symbol.
- Nothing secret is written to the audit log. New events: `panel_admin_added`, `panel_admin_removed`, `panel_password_changed`, `panel_2fa_started`, `panel_2fa_enrolled`, `panel_stepup_failed`.
- No root helper and no new package: this only edits the panel's own `users.json`.
