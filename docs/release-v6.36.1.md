**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.36.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: the editor opened at the bottom of the page and dragged the file list down with it
In 6.36.0 the editor's window was given a `display` of its own, which also applied while it was **closed**. A closed `<dialog>` is supposed to disappear; this one stayed in the page, below the file list, which made the page taller, and the browser then did not always treat the next open as a window over the page. Opening a file could scroll the file list to the bottom and show the editor there, half off the screen and with the page behind it still live.

- The editor's layout now applies only while it is open (`#editor[open]`), so a closed editor is gone from the page again.
- Both file manager windows are pinned to the middle of the browser window, so even if a browser or an extension ever takes one out of its top layer, it cannot fall to the bottom of the page.
- Opening a file no longer moves the page: the editor asks for the keyboard without scrolling, puts the scroll position back, and opens the window again as a proper one if it finds that it is not.
- `tests/test_editor.py` now checks all of this, so it cannot come back.
