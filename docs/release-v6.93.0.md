**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.93.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: restart and shut down from the phone
Until now a phone could restart the server only through a two-person approval, which a server with one administrator can never give.

- **Scheduled reboot page, Phone:** a new switch, *Let administrators restart and shut down this server from the phone app*. It is **off by default**, and only an administrator can change it, from the web panel.
- **Switched on:** an administrator's phone (not a read-only one) restarts or shuts down the server at once, after typing the server's name. App 0.53.0 has the buttons.
- **Switched off:** the phone can only ask, and a different administrator approves. Shut down can now be asked for too, not only restart.
- **Always:**
  - nothing starts while a software update is running;
  - a retried request never restarts twice;
  - every attempt is in the audit log with the phone.

A server that is shut down does not come back by itself. Start it again from your provider's console or its power button.

### Under the hood
- **New `phonepower.py`:**
  - the web switch `GET`/`PUT /api/power/phones` (administrators only, never from a phone);
  - `GET /api/mobile/v1/power` and `POST /api/mobile/v1/power/{reboot|poweroff}`.
- **New capability `power_now` and feature `power`.** The phone contract has a new section 38.
- **Approvals take a new action, `poweroff`.**
- **New audit entries:** `phone_power_setting` and `power_failed` have names on the phone's audit screen.
- **New `tests/test_phone_power.py`**, with real sign-ins and paired phones through the whole app.
- No new packages: the sudo rule for `systemctl --no-block reboot` and `poweroff` is already installed.
