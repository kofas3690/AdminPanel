**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.48.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: you could not paste into the Terminal on a phone
A phone has no way to paste straight into the terminal, and its keyboard has no Tab, Ctrl or arrow keys. Under the terminal there is now:
- **A command box with Send.** Type or paste a command (long-press, Paste), then Send or Enter: it goes in as if typed, then runs.
- **Paste.** Puts what you copied into the terminal without pressing Enter, so you can check it first. Several lines work; the shell does not run them one by one while they arrive. If the browser will not let the page read what you copied, it says so and you use the command box instead.
- **Tab, Ctrl+C, Esc, the four arrows and Enter.** The arrows also work inside `less`, `top`, `nano` and `vim`.

They work only while the terminal is connected. On a computer, Ctrl+V (or Ctrl+Shift+V) in the terminal works as before.

### Under the hood
- `static/terminal.html`, `static/page/terminal.js`, `static/app.css`. No server change.
- `tests/test_terminal_paste.py`.
