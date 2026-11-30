**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.66.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the clock on the phone
AdminPanel Mobile 0.47.0 can show this server's clock, the same as the warning box on the Date & time page (6.65.0):
- whether network time has synchronized the clock, and with which service;
- how far the clock is from the hardware clock;
- with chrony, how many of its time servers are usable;
- what is wrong, with the fix.

**Operators and administrators on a full phone** get the page's two buttons:
- **Restart network time.**
- **Set the clock from the hardware clock.** The app asks first. It is refused while network time has synchronized the clock.

The clock alerts (`clock_wrong`, `clock_ntp_off`, `clock_unsynced`) now open this screen on the phone. Each fix is in the audit log, with the phone.

### Under the hood
- **New `mobileclock.py`:**
  - `GET /api/mobile/v1/clock`, for anyone who may view.
  - `POST /api/mobile/v1/clock/fix` `{action: resync|from-rtc}`. It needs the capability `clock_fix` and an Idempotency-Key.
- **Contract:**
  - New section 34 in `docs/mobile-api-v1.md`.
  - New feature flag `clock`.
  - The deep-link screen `clock`.
- **Tests:** new `tests/test_clock_v1.py` covers:
  - the 5-hour case;
  - roles and the read-only phone;
  - the Idempotency-Key and a replay;
  - the helper through `sudo -n`, and its refusal;
  - the audit log.
- **No new packages:** it uses the same root helper and the same sudo rule as 6.65.0.
