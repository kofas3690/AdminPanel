**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.68_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Meters on the Overview page
Under the CPU, memory, disk and network cards (which stay, with their small graphs, as do the History graphs below), the Overview page has four new meters in the style of the new look:

- **Capacity:** every real filesystem (up to four, `/` first, then the biggest; the rest are counted and listed on Storage) with its used and total size and a segmented bar, purple, turning amber at 85% and red at 95%. The total of all of them, with a small bar, at the top.
- **Health:** an upright segmented meter (red at the bottom, amber, then teal) with the health score, a word for it (Good, Fair or Poor) and what lowered it. It is the same score as in the phone app, worked out by the same rules.
- **Temperature:** the hottest sensor on a ruler that slides under a fixed pointer, coloured from cool to hot, with a word (Cool, Normal, Warm or Hot) and the sensor's name. Virtual machines usually have no sensors, and the card says so.
- **Disk speed:** two needle dials, Read and Write, in MB/s, measured every 5 seconds. The scale grows with the fastest speed seen (10, 25, 50 ... MB/s). Under them, the total read and written since the machine started.

Every role can see them. They refresh every 5 seconds while the page is open, and not while it is in a hidden tab.

## The light theme, checked
Every page was opened in Chrome in the light theme and checked with axe, an automatic accessibility checker, for text that is hard to read:

- Red, amber and green text was just under the 4.5:1 contrast that text needs on the light panels (on 38 of 63 pages, mostly error lines and failed events). These three colours are now a shade darker, and all 63 pages pass.
- The Kernel page's "Different" pill had black text on amber; it is white now.
- The main purple buttons ran to a pale purple that white text could not be read on; the purple is deeper now.
- The Session menu and the page tours were so see-through that the page under them showed through their words. Pop-ups are now nearly solid (in both themes).

## Fixes
- `tests/test_selfupdate_phone.py` could fail on a slower machine ("FAIL installing", seen in a release check): it looked for the install step the moment the install started, but the step is recorded a moment later. It now waits for the record, and its waits allow more time.

## Under the hood
- `meters.py`: `GET /api/meters` (any signed-in role): `health` (kept 15 seconds), `disks` and `more_disks`, `temp`, and `io` (bytes read and written; the page works out the speed). `score()` is the phone app's health rules.
- `static/page/meters.js`: draws the meters with DOM and SVG nodes and text only.
- `static/index.html`: the meters' place; `static/app.css`: their styles (the "7.9.68" block).
- `packaging/build.sh`: `meters` in `MODULES`.
- Test `tests/test_meters.py`.
