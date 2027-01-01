**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.133_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Messages about shared links

The panel can tell you when a file you shared by link is downloaded, and it tells you when someone keeps guessing a link's password. Messages go through the channels you already set up on the Alerts page: email, Telegram, WhatsApp or ntfy.

- **When it is downloaded:** tick **Send me a message when it is downloaded** as you make the link. In **Shared now**, **Message me** turns it on or off for a link at any time. The message names the file, when and from which address, and how many downloads there have been. It also says when that was the last one allowed.
- **Not a flood:** the first download is told at once. More within ten minutes come together in one message.
- **Wrong passwords:** ten in a row pause a link for 15 minutes, as before, and now you get a message with the address they came from. This is on for every link with a password, at most once every six hours for each.
- **Never in a message:** the link itself or its password.
- **A download never waits for a message.** If a channel does not take one, the audit log says so (`share_link_message_failed`).
- Links made with 7.9.132 keep working, with download messages off until you turn them on. Restarting the panel drops download messages still waiting for their ten minutes; the downloads are in the audit log all the same.
- **Packages:** nothing new to install.
- New route: `PUT /api/fs/links/{id}`. New test: tests/test_link_alerts.py.
