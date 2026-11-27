**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.60.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Better: release notes look like release notes
The release notes on **Software updates** now show the formatting of the notes as written:
- headings, lists and numbered lists;
- tables;
- **bold**, *italic* and `code`;
- code blocks, quotes and lines.

Before, they were shown as raw text with the `**` and `###` marks. Long tables and code blocks scroll sideways instead of widening the page.

**Safety:** it is still never HTML from GitHub. The new `mdlite.js` reads the notes into plain data and builds the page from that with text only:
- `<script>`, images and anything else in angle brackets stay as visible text;
- a link is kept only when it starts with `https://`, and it opens in a new tab with no access back.

Phone app **0.44.1** formats them the same way on the Updates screen (no panel change needed beyond 6.60.0).

### Under the hood
- New `static/page/mdlite.js`, loaded by `updates.html`, used by `selfupdate.js`; styles in `app.css`.
- Tests: `tests/test_mdlite.py`. It runs `mdlite.js` with node on a stand-in document, covering headings, lists, tables, code, links, HTML that must stay text, and a table under a list item. The static checks run without node too.
