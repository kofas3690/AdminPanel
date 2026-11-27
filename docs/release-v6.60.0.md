**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.60.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: release notes on the phone
With phone app **0.44.0**, the **Updates** screen shows the release notes too. The new-version card lists *What is new since 6.59.0*: each newer version, newest first, with its date and notes. Tap a version to open or close it.

- **Where they come from:** the same as on Software updates (6.59.0). Newer versions come from GitHub's list of releases, read with each update check, and apt's version, which links to its release page.
- **What the phone gets:** at most 5 versions, each up to 4000 characters, as plain text.
- **Who can see them:** everyone who may view the panel. Looking only.

### Under the hood
- `updatecheck.py`: `release_view()`, shared by `GET /api/selfupdate/releases` and the new `GET /api/mobile/v1/release-notes` (`features.release_notes`; contract section 31).
- Tests: `tests/test_relnotes.py` (the phone part, fixture `release_notes_660`).
