**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.12.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Telegram alerts.** The *Alerts* page has a new **Telegram** section. Create a bot with @BotFather, paste its token, send the bot a message, press **Find my chat ID**, pick your chat and save. A **Send test message** button checks the whole path.
- **WhatsApp alerts.** A new **WhatsApp** section uses Meta's WhatsApp Business Cloud API (access token, phone number ID and the number to send to, with country code). A free-text message is delivered only to someone who has written to your business number in the last 24 hours; for anything else, enter the name of an approved message template with one variable and the alert text is put into it. The test button reports the 24-hour case in plain words.
- The messages are the same ones email already sends: new problems, and a note when they clear. Email, Telegram and WhatsApp can be on together. **Each channel keeps its own record**, so if one is down the others are not repeated; the failed one is retried at the next check (every two minutes).

### Notes
- No new package is needed. The panel calls `api.telegram.org` and `graph.facebook.com` over HTTPS itself, using Python's standard library, so nothing is added to Depends, Recommends or Suggests, and the machine needs outgoing HTTPS to those two addresses.
- The failure line in the audit log is now named `alert_notify_failed` (it was `alert_email_failed`) because it covers all three channels.

### Security note
- The Telegram token and the WhatsApp access token are saved in their own files in the data folder (mode 600, readable only by the panel account), are never sent back to the browser, and are never written to the audit log or to error messages (they are removed from anything the services answer). Settings are checked against strict patterns before saving. No root helper or sudo rule was added. Saving, tests and chat lookups are recorded in the audit log without the tokens.
- Anyone who can read the panel's data folder can read the tokens, as with the email password. Use a bot that is only for this purpose.
