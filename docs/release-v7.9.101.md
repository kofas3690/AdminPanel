**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.101_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## An alert at once when someone has the password

When someone types the right password but a wrong two-step code, the code stopped them, but they have the password. Since 7.9.99 that shows in the account's failed attempts and the weekly report. Now it is also told at once.

- **On the phones:** a critical alert, "Someone has the password of <account>", with the address and the browser. Tapping it opens that account's sign-ins and failed attempts (needs app 0.76.20; an older app shows the alert's text).
- **By email and chat:** when the sign-in notices are on (Alerts page), a message on every channel. It never contains the password.
- **Not too often:** at most one alert per account and address in ten minutes.
- **Who sees it:** administrators, and the account itself. Other accounts do not, since it names an account and an address.
- **The switch:** Alerts page, Sign-in notices, "Tell me at once when the right password comes with a wrong code". On by default.
- A wrong password alone still tells nothing at once (it is in the failed attempts and the weekly report).
- New test: tests/test_signin_guess.py.
