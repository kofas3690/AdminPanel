**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.74_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Fix the clock from the phone

The web panel offers to fix a clock that is far off (7.9.70), from the browser's clock. Now the phone app can too, from the phone's own clock (AdminPanel Mobile 0.75.2).

- New call `POST /api/mobile/v1/clock/set {now}`. It does what the web's Fix the clock does: the helper checks the time again (2024 to 2100), sets it, turns network time on where a time service is installed, and saves it to the hardware clock.
- Administrators on a full phone only (capability `clock_set`), as on the web, where it is admin-only. An Idempotency-Key is needed, as for every change from a phone. Closer than a minute it changes nothing (409).
- Recorded in the audit log as `clock_fix`, with the phone and how far the clock moved.
- The app compares the summary's `time` with the phone's clock, and shows the warning on Home past 2 minutes.

## Under the hood
- `mobileclock.py`: `POST /clock/set`; `mobileapi.py`: capability and feature `clock_set`.
- Contract section 34 in `docs/mobile-api-v1.md`.
- New test `tests/test_clock_set_v1.py`; `tests/test_mobilev1.py` knows the new feature.
