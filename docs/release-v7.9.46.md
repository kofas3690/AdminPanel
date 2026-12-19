**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.46_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Logs explorer on the phone (with app 0.67.0)
The web's Logs explorer (7.9.44) comes to the phone, under **More, Logs**, read only:
- **The chart** of matching entries over time, errors, warnings and the rest stacked; tap a bar to see just that time.
- **Filters:** a range (1 hour to 7 days, or this boot), a priority, a source and a search.
- **The newest entries,** updated every 10 seconds; tap one for its details, **Everything around this time** or **Only** its source.
- **From Uptime:** a monitor's screen opens the logs around its last failure.

Anyone who may view may read it, as on the web. The same chosen list of fields as on the web: never a process's command line or environment.

### Under the hood
- New `mobilejournal.py`: `GET /api/mobile/v1/journal` (a range or a window, `after` a cursor for new entries; 50 to 500 lines), `/journal/volume` (buckets `[t, errors, warnings, other]`), `/journal/entry`, `/journal/sources`. It calls the same code as the web page (`journal.py`).
- `features.journal`; contract section 44.
- New test: `tests/test_mobile_journal.py`, which also records the app's fixtures.
