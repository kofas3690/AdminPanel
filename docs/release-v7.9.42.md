**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.42_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Uptime on the phone (app 0.65.0)
The Uptime page's monitors (7.9.41) are on the phone, under **More, Uptime**:
- **The list:** how many are up, down, failing and paused; each monitor's status, uptime over 24 hours, last response time and its last 60 heartbeats as a bar.
- **A monitor's screen:** its last check and why it failed, its uptime over 24 hours, 7 and 30 days, its average response time, its certificate's days left, and a response-time chart over 1 hour to 30 days, with failed stretches in red.
- **For an administrator on a full phone:** **Check now**, and **Pause** or **Resume**. Adding, editing and removing monitors stay on the web.
- **Notifications:** a monitor that goes down, or a certificate that expires soon, opens that monitor's screen.

### Under the hood
- `mobileuptime.py`: `GET /api/mobile/v1/uptime`, `/uptime/{id}` and `/uptime/{id}/history`; `POST /uptime/{id}/pause` and `/uptime/{id}/check` (capability `uptime_manage`, Idempotency-Key, audited with the phone). Feature `uptime`. Contract section 42.
- `mobileevents.py`: the alerts become the events `uptime_down` and `uptime_certificate`, with the screen `uptime` and the monitor's id.
- New test: `tests/test_mobile_uptime.py`, which records the app's fixtures.
