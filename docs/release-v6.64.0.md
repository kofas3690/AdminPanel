**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.64.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: scheduled updates on the phone
With phone app **0.46.0**, **Fleet overview** shows each server's scheduled updates (6.63.0):
- on or off, and the day and time, with that server's time zone;
- the next run;
- how the last run went;
- whether an update of several servers is running now, and which server it is at.

**Administrators on a full phone** can switch it on or off and change the day and time from there. As for every change from a phone, this needs the usual confirmation and an Idempotency-Key, and the audit log records it with the phone. Everyone else who may view the panel only sees it.

The card shows only for servers that have servers on their remote list, or a schedule switched on.

### Under the hood
- New `mobilefleetsched.py`: `GET` and `PUT /api/mobile/v1/fleet-schedule`, with capability and feature `fleet_schedule` (contract section 33).
- Tests: `tests/test_fleetsched_v1.py` (fixture `fleet_schedule_664`).
