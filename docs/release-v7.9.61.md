**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.61_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Container alert limits from the Dashboard
Since 6.84.0, a container that uses a lot of CPU or memory for a while raises an alert, with one limit for all of them (Alerts page: 90% of the server's CPU for 10 minutes, 90% of its memory for 5). A database that is always busy and a small web app that should never be are different, so now each container can have limits of its own, or none.

On the **Dashboard**, click a container in the legend under **Containers: CPU** or **Containers: memory**:
- It is drawn bold and the others faded.
- Its alert limit is drawn as a dashed line, "alert over ...", in each graph's units: CPU as % of one processor, memory in bytes of its own memory limit, or of the server's memory. A limit far above its readings is given in words instead, so the graph keeps its scale.
- Under the CPU graph it says when it raises an alert, and whether those are its own limits or the defaults.
- Administrators set them there: **CPU over** and **Memory over** (10 to 100%; empty is the default), or **No CPU or memory alerts for it**. **Use the defaults** removes its own.
- Click it again, or **Show all containers**, to see them all alike.

The CPU and memory alerts:
- use the container's own limits, and say so ("over its own limit of 40%");
- open the Dashboard focused on that container over the last 6 hours, instead of its page.

The focused container is always in the graphs, even when it is not among the 12 busiest. The phone's alerts are unchanged.

Every change is in the audit log. For scripts: `GET /api/containers/health/limits`; `PUT` and `DELETE /api/containers/health/limits/{name}` (administrators); `GET /api/metrics/containers?focus=NAME`.
