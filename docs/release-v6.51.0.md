**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.51.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the panel tells you when a newer AdminPanel is out
- **Overview:** one line, *AdminPanel X is available (this server has Y)*, with a link to how to update.
- **Software updates, AdminPanel itself:** the versions, when it last looked, the release notes link, and the exact command for this server. With the APT repository added that is `sudo apt update && sudo apt upgrade`, and **Upgrade all** on the same page includes AdminPanel. Without it, the command downloads the release's .deb and installs it.
- **Phones:** the first time a newer version is found, one *info* alert, *AdminPanel X is available*, which opens the Updates screen. It works with every app version.

It only tells you; nothing is installed by itself.

### Where it looks
- **apt, on the server itself:** `apt-cache policy adminpanel`, no network. It reflects the last `apt update`.
- **GitHub:** the latest release of kofas3690/AdminPanel, from one fixed https address. No redirects are followed, the answer is capped, and only a version like v6.51.0 is taken from it. The release link is used only when it points to this project's releases page.

It looks every 12 hours, and when an administrator presses **Check now** (at most every 30 seconds). An administrator can untick **Also ask GitHub for new versions**; apt is then still read.

### Under the hood
- New `updatecheck.py`: `GET /api/selfupdate` (every role), `POST /api/selfupdate/check` and `PUT /api/selfupdate/settings` (administrators), and the phone call `GET /api/mobile/v1/panel-update` (`features.panel_update`, contract section 27). Audit: `selfupdate_found`, `selfupdate_check`, `selfupdate_settings`.
- `static/page/selfupdate.js` on the Overview and Software updates pages.
- Tests: `tests/test_selfupdate.py`.
