**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.55.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: disk health on the phone
With phone app **0.42.0**, **More, Disk health** shows each disk's SMART health, the same hourly reading as **Storage, Health** on the web panel:
- **For each disk:** its status (*Healthy*, *Warning signs*, *Failing*, *Asleep* or *No SMART*), its temperature, how long it has run, its wear (NVMe), and the reasons in plain sentences.
- **Who can see it:** everyone who may view the panel.
- **Looking only:** the phone never starts a reading, because asking every disk takes a few minutes and runs a root helper. It shows when the last reading was made.
- **Alerts:** a *disk is failing* or *shows warning signs* alert now opens this screen when tapped.

Serial numbers never reach the phone. Virtual and cloud disks usually have no SMART; the screen says so instead of showing an error.

### Under the hood
- New `mobiledisks.py`: `GET /api/mobile/v1/disks` (`features.disk_health`; contract section 29). Each field is copied one by one and checked.
- `mobileevents.py`: `disk_health` alerts get `deep_link.screen` `disks`.
- Tests: `tests/test_disks_v1.py`.
