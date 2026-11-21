**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.12.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: push alerts to the phone (ntfy)
A new section on the *Alerts* page, **Push to the phone (ntfy)**. Alerts are sent to a topic on an ntfy server (the free ntfy.sh by default, or your own), and the free **ntfy** Android app shows them the moment they arrive, even when the AdminPanel app is closed. It works beside email, Telegram and WhatsApp and sends the same messages, including sign-in notices.
- **Make a topic** creates a random topic. Anyone who knows the topic can read the alerts, so keep it private. A private server can be used with an access token, which is kept in its own file readable only by the panel account and never sent back.
- The panel never follows a redirect from the push server, so the token only goes where you set it.
- The phone app (0.21.0) has a **Push alerts** screen for administrators: it shows the topic, opens the ntfy app already subscribed, and sends a test.

Details: [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 18. The capabilities answer has the `push` feature and the `push_info` capability.

### Good to know
- No new package is needed: the panel calls the ntfy server over HTTPS itself.
- Older app versions keep working and simply do not show the new screen.
