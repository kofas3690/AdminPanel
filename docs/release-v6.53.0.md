**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.53.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: saved snippets in the Terminal
Under the Terminal, **Saved snippets** keeps the commands you use often.
- **Save one:** type the command in the box, give it a name, and press **Save the box**.
- **Use one:** tap it to put it in the box. Nothing runs until you press **Send**, and then it runs as the Linux account you signed in with, never as root. Command presets are different: they run as root.
- **Kept on the server for your panel user,** so the same list is there from your laptop and your phone. Other administrators have their own list.
- **Delete** asks with a second tap.

Limits: up to 30 snippets, a name of up to 40 characters, and a command of one line up to 1000 characters with no control characters. Administrators only, like the Terminal itself, and never from the phone app. The audit log records each snippet's name and length, never the command.

**Do not save passwords in snippets:** they are stored as plain text in the panel's database.

### Fixed
A long command in **Recent commands** (6.52.1) made the page wider than a phone screen. Long commands are now cut short with "..." instead.

### Under the hood
- New `termsnips.py`: `GET`/`POST /api/terminal/snippets`, `PUT`/`DELETE /api/terminal/snippets/{id}`.
- `static/terminal.html`, `static/page/terminal.js`, `static/app.css`.
- Tests: `tests/test_termsnips.py`.
