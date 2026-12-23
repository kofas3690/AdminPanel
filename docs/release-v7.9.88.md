**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.88_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Service memory on the Services page

7.9.87 started reading each system service's own memory every 10 minutes for its alerts. Now those readings show on the Services page too:

- **Services** (System) has a **Memory** column: the size, the share of the memory, and "growing" when it rises like a leak. It is in the warning color at a quarter of the memory or more, or when growing. Click the column heading to list the biggest first. Only services of 32 MB or more are listed.
- A service's page has **Memory, last 24 hours**: what it holds now, the rise when it is growing, and a small chart. A gap in the line means the service or the panel was stopped. **Restart** is at the top of the page.
- The Details table's memory figure is now labelled **Memory, with file cache**, since systemd counts the files it caches for the service.
- AdminPanel Mobile 0.76.5 shows the same thing on the phone's Services screen, with **Biggest memory first** and the chart in each service's sheet.

## Under the hood
- `GET /api/units/memory` returns `{total, every, services: [{unit, bytes, share, growing}]}`, biggest first. `GET /api/units/memory/history?name=` returns `{unit, total, every, points, growing, first, last}` for the last 24 hours. Both are readable by every role and by phones. Phones are told by the feature `service_memory`.
- `servicemem.history()`. New test `tests/test_service_memory_view.py`, which also records the answers the app's test uses.
