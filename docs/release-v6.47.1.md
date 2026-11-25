**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.47.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: File manager downloads failed with a download manager installed
A download manager's browser extension (Neat Download Manager, IDM and others) takes over every browser download and fetches it again by itself. It does that without your panel sign-in, so the panel answered "Not logged in", and it usually doesn't trust the panel's own certificate either ("SSL HandShake Error"). In the browser this showed as "File wasn't available on site".

The File manager now fetches the file itself, so the download manager isn't involved:

| Browser | How the file is saved | Size |
|---|---|---|
| Chrome, Edge, Brave and other Chromium browsers on a computer | You choose where to save it, and the file goes straight to disk, with progress at the bottom of the page | Any size |
| Other browsers | The page holds the file, then hands it to the browser | Up to 200 MB |
| Other browsers, bigger files | A one-time download link | Any size |

### Added: Copy download link
Right-click a file and choose **Copy download link** to paste it into a download manager. The link needs no sign-in, so it is kept tight:
- it works **once**, within **60 seconds**, for that one file;
- only from the same address that made it;
- only while your panel sign-in and the File manager's connection to that account are still open;
- only while you are still an administrator.

A used, expired or refused link says why. Make a new one from the File manager.

### Audit log
Every download is still recorded as `fs_download`; one through a link also has `"via": "link"`. Making a link is `fs_download_link`, and a link tried from another address is `fs_download_link_refused`.

### Under the hood
- `fs.py`: the download is split into `_open_file` and `_stream` (now with `Cache-Control: no-store`). New: `POST /api/fs/link` and `GET /api/fs/get/{token}/{name}`. Links are kept in memory only, so restarting the panel cancels any that are waiting.
- `static/page/files.js`: `download()` picks the way (save picker, page, link); new `copyLink()` and the menu item; 409 opens "Connect again".
- `tests/test_fs_links.py`.
