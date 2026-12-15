**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.36_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Time servers on the phone (app 0.62.0)
The phone's Clock screen (More, Clock) now has the **Time servers** of the Date & time page (7.9.35):
- **chrony's servers** with how each is doing (in use, usable, not reached, seems wrong), for anyone who may view.
- **Add pool.ntp.org** (or names of your own, up to 5) to be used beside the system's own, and **Back to the system's own**, for an administrator on a full phone. The phone asks first, and says whether a new server answered.

So a server whose clock cannot synchronize because its network blocks NTS (TCP port 4460) can be fixed from the phone, without signing in to the web panel, which may itself refuse codes while the clock is wrong.

### Under the hood
- `mobileclock.py`: `GET /api/mobile/v1/clock` also gives `servers` and `chrony`; `POST /api/mobile/v1/clock/servers` `{servers}` (Idempotency-Key, audited with the phone) answers `{servers, reached, clock}`.
- Capability `clock_servers` (administrators on a full phone) and feature `clock_servers`. Contract section 34.
- `tests/test_clock_v1.py` covers it and records the app's fixtures.
