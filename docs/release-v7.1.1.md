**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.1.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New screenshots
The README's screenshots were taken at versions 0.9 to 2.6, long before Docker, stacks, the security check or the copy to another server. They are now retaken at 7.1, from a real server, and there are more of them: 32 in place of 24, now including:
- Containers, a container's own page, Stacks, Images, and Docker disk;
- Firewall, Accounts, the Security check and SSH keys;
- Backups, with the copy to another server and getting a backup back.

The panel itself does not change in this release.

### Under the hood
- **New `tools/screenshots.py`:** takes all of them again from your own running panel.
  - It signs in once (it asks for the password and 6-digit code, and stores neither) and opens each page in a headless Chromium at 1280×900 in the dark theme.
  - It saves `screenshots/NAME.png`, then signs out.
  - `--hide-ips` shows documentation addresses (192.0.2.x, 2001:db8::) in place of the real ones; `--only` retakes some; `--list` prints the list.
  - It runs on your own computer and needs Playwright (`pip install playwright`, `python3 -m playwright install chromium`). Nothing is added to the package.
- **README:** the table is made from the tool's list. The two pictures it no longer uses (`overview-power`, `alerts-email`) are removed.
- **Release check:** a release now stops if the README shows a screenshot that is not in `screenshots/`.
- **New test:** `tests/test_screenshots_tool.py`.
