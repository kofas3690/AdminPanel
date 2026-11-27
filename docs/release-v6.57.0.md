**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.57.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: who is holding apt, on the phone
With phone app **0.43.0**, the **Updates** screen shows the same box as the Software updates page (6.56.0) when another program is using apt:
- **What it shows:** the program and its command, its terminal (such as `pts/2`), who started it, how long it has run, and which locks it holds.
- **What to do:** one plain sentence for each case. It might be waiting for an answer, paused with Ctrl+Z, installing, downloading, or running automatic updates.
- **When it shows:** when you open the screen, and again when an update fails because apt was busy. It refreshes until apt is free.
- **Who can see it:** everyone who may view the panel.

Looking only: the phone can stop nothing, and nothing deletes a lock file.

### Under the hood
- New `mobileaptbusy.py`: `GET /api/mobile/v1/apt-busy` (`features.apt_busy`; contract section 30). It uses `aptbusy.py`, and each field is copied one by one and checked.
- Tests: `tests/test_aptbusy_v1.py`.
