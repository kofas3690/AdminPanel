**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.53_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on the Dashboard: disks and containers
Three more graphs on the Dashboard. They share its time range, crosshair and drag-to-zoom.

**Disk reads and writes:** bytes a second read from and written to the disks, as two lines. Only whole disks are counted: not their partitions, loop devices (snaps), RAM disks, RAID or LVM volumes, which would count the same work twice. They are recorded from this version on.

**Containers: CPU** and **Containers: memory:** a line for each container, the 12 busiest in the time shown. Each line has its own colour and a legend with its value now, or at the crosshair. CPU is in % of one processor core, so a container using two cores shows 200 %.

**What the panel does:**
- Once a minute, the panel takes one `docker stats` reading through the Docker helper, as the Containers page does, and keeps it 30 days like the other graphs.
- On a machine without Docker or Podman it only checks every ten minutes whether one has appeared.
- A failing helper is asked every five minutes.

### Under the hood
- `metrics.py`: the columns `dr` and `dw` (bytes a second), read with `psutil.disk_io_counters(perdisk=True)` from whole disks only (`_disk_bytes()`); in `/api/metrics`.
- New `ctrmetrics.py`: the table `ctr_metrics` (time, name, CPU, memory), the sampler, and `GET /api/metrics/containers` (a range or a window, as `/api/metrics`).
- `adminpanel-docker stats` also gives each container's name.
- `static/page/dashboard.js`: the three graphs. New test: `tests/test_ctrmetrics.py`.
