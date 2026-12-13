**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.23_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a container's resource history
A container's details page has a new tab, **History**, with graphs of the container's last hour, 6 hours, 24 hours or 7 days:
- **CPU**, as a share of the whole machine;
- **Memory**, drawn against the container's memory limit when it has one;
- **Network**, in and out.

Next to the range it shows the highest memory and CPU use in that time. A container without a memory limit gets a suggested limit (half as much again as its highest use), to set on its Settings tab.

**How it is recorded:**
- **Once a minute:** the container alerts already look at every running container once a minute. That same sample is now also kept, so there is no extra `docker stats`. It is taken even when the container alerts are off.
- **Seven days:** each running container gets a row a minute in the panel database, kept for seven days.
- **By name:** a container that is recreated, updated, or restarted by its service goes on in the same graphs.
- **Real gaps:** while a container or the panel is stopped, nothing is recorded, and the graphs show a gap.
- **No negative rates:** network is recorded as the container's running totals, and the graphs show the rate between two samples. A container that started again (its totals back to zero) starts a new line, never a negative rate.

The graphs are the Overview's own graphs, so they look and behave the same: hover for values, and the same ranges.

### Under the hood
- New module `containerhistory.py` (`/api/containers/history?name=&rng=`), table `container_metrics`. `containerhealth.sample()` writes to it, and now samples always; its alerts still follow their own switch.
- `static/page/history.js` became `window.apHistory({...})`, used by the Overview (unchanged) and the container's History tab. Its styles moved to `app.css`.
- New test: `tests/test_container_history.py`.
