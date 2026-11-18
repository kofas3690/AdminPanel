**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.3.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the Panel access page reloaded itself behind nginx
Three forms on **Accounts, Panel access** (the "Confirm it is you" box, the sign-in address list and the new Phones form) blocked their own page reload with an inline `onsubmit` attribute. The panel's Content-Security-Policy forbids inline scripts, so behind nginx the browser ignored that attribute and reloaded the page whenever you pressed a button. The change itself still went through, but the page reset, so the pairing square vanished and the result message of an address-list save was lost. The forms are now handled by the page's script, and a new test fails if any page ever gets an inline event handler again.

### New: Phone address (Phones)
If the address you use in your browser is not one the phone can reach (an SSH tunnel to `localhost`, for example), type the address the phone should use in **Phone address** (such as `192.168.1.5:8443` or `panel.example.com`) before pressing **Add phone**. The square then carries that address instead of the browser's.

### New: no useless squares over plain http
The phone app only talks over https and checks the certificate, so a square made from a page opened over plain `http://` (for example the panel's internal port 8000 through a tunnel) can never work. The panel now says so and asks you to open the `https://` address or type the Phone address.

### Good to know
- No new package and no root helper.
