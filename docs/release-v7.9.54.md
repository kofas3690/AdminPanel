**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.54_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: disks and containers on the phone (with app 0.69.0)
The Dashboard's newest graphs (7.9.53) come to the phone's **Performance** screen:
- **Disk reads and writes**, as two lines.
- **Containers: CPU** and **Containers: memory**, a line for each of the 8 busiest containers, with a legend.

They share the touch line and double-tap zoom with the other graphs. Older apps ignore the new values.

### Under the hood
- `mobilemetrics.py`: `dr` and `dw` in `/api/mobile/v1/metrics/history`; new `GET /api/mobile/v1/metrics/containers` (a range or a window, the 8 busiest, each point `[t, cpu, mem]`), for anyone who may view.
- `features.metrics_containers`; contract section 46.
- New test: `tests/test_mobile_containers.py`, which also records the app's fixtures.
