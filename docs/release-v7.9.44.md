**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.44_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Logs explorer (System, Logs)
The Journal page becomes an explorer in the manner of Grafana's log view.
- **Entries over time:** a bar chart above the list shows how many entries match the filters over the time range, with errors, warnings and the rest stacked in their colours, and the totals. A burst of errors stands out at a glance.
- **Zoom:** drag across the chart, or click a bar, and the list and the chart show just that stretch (a minute or more). **Zoom out** doubles it; **Back to the range**, or Escape, returns. Live updates are off while zoomed. The address keeps the window, so it can be bookmarked or shared.
- **Details:** click an entry to open its fields: unit, identifier, process, user, host, transport, container, code location and so on. A chosen list only: the command line and environment are never shown, as they can hold passwords.
- **Show everything around this time:** from an open entry, five minutes either side, from every source, at every priority: what else happened then.
- **Show only this source:** click an entry's source (on the right) to filter by it.
- **From the Dashboard:** **Logs for this time** opens the journal for the time the graphs show, zoomed or not: a spike in a graph, then what the logs said.

Counting reads only each entry's time and priority, and stops at 500,000 entries or 20 seconds; the chart then says so, and zooming in gives an exact count. Nothing new is installed: it uses journalctl, as the page always did.

### Under the hood
- `journal.py`: `window()` (a range or a start and end), `filters()`, `GET /api/journal/volume`, `GET /api/journal/entry?cursor=` (only the fields in `FIELDS`); `GET /api/journal` takes `start` and `end`, and each entry carries its cursor (`c`).
- `static/logs.html`, `static/page/logs.js`: the chart, the zoom, the details. `static/dashboard.html` and `static/page/dashboard.js`: Logs for this time.
- New test: `tests/test_logs_explorer.py`.
