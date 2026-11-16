**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.15.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Sign-in notices.** A new section on the *Alerts* page. When switched on, the panel sends a message on every channel you have turned on (email, Telegram, WhatsApp) when:
  - someone signs in to an account from an address that account has not used before,
  - a recovery code is used to sign in,
  - sign-in is locked after too many wrong attempts (optional).
  You can choose **new addresses only** (the default) or **every sign-in**. There is a **Send test message** button and a **Forget my known addresses** button.
- The message says who, from which address, when, with which browser, and why you are being told, and what to do if it was not you.

### Notes
- The panel learns an account's addresses on every successful sign-in, even while the notices are off, so switching them on does not make your ordinary sign-in look new. The first address an account ever uses is learned without a message. Up to 50 addresses are remembered per account.
- Messages are sent from a background thread, so a slow mail server or a Telegram outage never delays or blocks a sign-in. A failed notice is recorded once in the audit log (`signin_notice_failed`).
- At most one lock-out message is sent per account and address every ten minutes, so someone attacking the panel cannot flood you.
- No new package is needed. It uses the email, Telegram and WhatsApp settings from the Alerts page.

### Security note
- Nothing sent contains a password, code or token. The browser text is stripped of control characters and shortened before it goes into a message. No root helper or sudo rule was added. Changing the settings, the test and clearing the known addresses are written to the audit log.
