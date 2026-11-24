**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.36.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a code editor in the file manager
Opening a text file in the file manager now opens a proper editor instead of a plain box. It is written for this panel, needs no internet and adds no packages: nothing is fetched from a CDN, so it also works on a server with no way out to the internet.

- **Line numbers**, the line you are on, and a status line with *Ln, Col*, the language, the indent and a **Wrap** switch.
- **Colours** for 26 languages, picked from the file's name or its `#!` line: Python, JavaScript, TypeScript, JSON, HTML (the `<script>` and `<style>` parts get their own colours), XML, CSS, Sass, shell, Java, C and C++, Go, Rust, PHP, Ruby, Perl, Lua, SQL, YAML, config and unit files, nginx, Dockerfile, Makefile, Markdown and diffs. The language can also be chosen by hand at the bottom right.
- **Indenting that behaves:** Tab and Shift+Tab indent the lines you selected, Enter keeps the indent (and adds one after `{` or a Python `:`), Backspace takes a whole indent away, brackets and quotes close themselves, and the editor keeps the file's own style (tabs, or 2, 4 or 8 spaces).
- **Keys:** Ctrl+S save, Ctrl+F find, Ctrl+H find and replace, Ctrl+G go to line, Ctrl+/ comment or uncomment, Ctrl+D duplicate the line, Alt+Up / Alt+Down move lines. Undo and redo are the browser's own, so they cover everything above.
- **Find and replace** with a match count, next and previous, replace one and replace all.
- **Expand** fills the window, and a dot next to the name shows when there is something not saved; closing with changes asks first.
- Colours go off by themselves above 160 KB so a very large file still opens quickly, and the 256 KB edit limit is unchanged.
- An **Edit** entry in the right-click menu opens any file in the editor, even one that would otherwise be downloaded.

Nothing changed on the server: the same `GET /api/fs/read` and `PUT /api/fs/write` are used, and a save still refuses when the file changed since it was opened. No new package is needed, so the `.deb` dependencies are unchanged.

- New files `static/page/editor.js` and `static/editor.css`; `static/files.html` and `static/page/files.js` use them.
- New test `tests/test_editor.py` (it runs the colouring under `node` when node is installed).
