**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.87_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## A service using too much memory

On one RHEL 10 server, polkitd grew to 6 GB (82% of the memory) over 11 days before anyone noticed. The old "memory is 90% used" alert comes late and doesn't say which program is to blame. Now the panel looks at each system service on its own, every 10 minutes:

- **Big:** a service holds a quarter of the memory or more, and at least 512 MB. That is a warning; half or more is critical. Example: "polkit.service uses 6.1 GB of memory (76%)".
- **Growing:** over the last 24 hours (at least 12 hours of readings), it rose by 256 MB or more, at least doubled, and rose in most readings, as a leak does. That is a warning, with when it would fill the memory at that rate. Example: "leaky.service keeps growing: 120 MB to 1.0 GB in 24 hours".

The alerts are on the **Alerts** page, and **Open** goes to the service, where **Restart** usually frees the memory at once. **Mute** works by service name, as it does for failed services. The phone gets them too (AdminPanel Mobile 0.76.4): the alert opens that service, and a calm "back to a normal size" follows when it clears.

The panel measures each service's own memory from its control group (cgroup v2 `memory.stat`, `anon`). That leaves out the file cache, so a busy file server is not flagged. Without cgroup v2 it adds up the service's processes instead. Containers have their own alerts and user sessions are left out. Readings are kept for 36 hours in `data/service-memory.json`, and a service that stops is forgotten.

## Under the hood
- New `servicemem.py` (in MODULES), started with the panel. `alerts.service_memory_alerts`. `mobileevents.classify` adds `service_memory_high`, and `service_memory_normal` when it clears (contract, events).
- New test `tests/test_service_memory.py`, which also records the events the app's test uses.
