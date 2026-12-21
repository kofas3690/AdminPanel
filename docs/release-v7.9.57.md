**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.57_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Hang guard on the phone (app 0.70.0)
The phone app gets the Hang guard: **More, Hang guard**.

At the top it says how the last boot ended. After a boot that ended without shutting down, it shows when it stopped, what the log shows (out of memory, a processor stuck, a kernel error, disk errors) with the newest signs, and a button that opens **Logs** at the last minutes before it stopped.

Below that are the three protections with their switches:
- **Free memory before the server freezes** (earlyoom);
- **Restart by itself after a kernel crash**;
- **Keep the log across restarts**.

**Turn on everything recommended** turns on all three. Memory, swap and the hardware watchdog are shown too.

Anyone who may view can read it. The switches are for an administrator on a full phone, as on the web, and every change is in the audit log with the phone's name.

For the app: `GET /api/mobile/v1/hangguard`, `POST /hangguard/{id}` and `POST /hangguard/recommended`; `features.hangguard`, capability `hangguard_manage`; contract section 47. Older apps simply do not show it.
