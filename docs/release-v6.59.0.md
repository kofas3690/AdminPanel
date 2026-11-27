**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.59.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: release notes on Software updates
Under **AdminPanel itself**, a **Release notes** box now shows what is in each version, without leaving the panel:
- **When a newer version is out:** *What is new since 6.58.1 (2 versions)*. Each newer version is listed, newest first, with its date, its notes and a link to its release page. The newest is open.
- **When this server is up to date:** *What is in 6.59.0*, this version's own notes.

**Where the notes come from:**
- **Newer versions:** GitHub. With GitHub switched on, each update check (every 12 hours, or **Check now**) also reads the newest 10 releases. It reads only from one fixed address, and leaves out drafts and pre-releases. Each release's notes are capped at 8000 characters, with a pointer to the release page.
- **A version that only apt offers:** it is listed with a link to its release page, because apt has no notes.
- **This version:** the package now installs `RELEASE_NOTES.md`.

**Safety:** the notes are shown as plain text, never as HTML, and control characters are removed. Everyone who may view the panel can read them. Nothing here installs anything.

### Under the hood
- `updatecheck.py`: `github_releases()`, `parse_releases()`, `local_notes()`, `GET /api/selfupdate/releases`.
- `selfupdate.js`, `updates.html`, `app.css`.
- `packaging/build.sh` installs `/usr/share/adminpanel/RELEASE_NOTES.md`. It is not put under `/usr/share/doc`, which minimal images leave out.
- Tests: `tests/test_relnotes.py`. `tests/test_selfupdate.py` now expects the two fixed GitHub addresses.
