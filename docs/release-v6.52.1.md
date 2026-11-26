**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.52.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### The Terminal on a phone, part 2
- **Text size:** **A−** and **A+** under the terminal, from 8 to 28. Or pinch with two fingers on the terminal, which zooms its text instead of the whole page. The terminal then re-fits its columns and tells the server, so programs like `top` redraw at the new size. The size is remembered in that browser. A phone starts at 15 instead of 14.
- **Recent commands:** the commands you sent with the command box, newest first, at most 20.
  - Tap one to put it back in the box. Nothing runs until you press **Send**.
  - The list is kept only in that browser tab and is gone when you close it. **Clear** empties it at once.
  - As in bash, a command that starts with a space is not kept, so start a line with a space when it holds something private.

Text size and recent commands also work while the terminal is not connected.

### Under the hood
- `static/terminal.html`, `static/page/terminal.js`, `static/app.css`. No server change.
- `tests/test_terminal_paste.py`; also tried in a phone-sized Chromium.
