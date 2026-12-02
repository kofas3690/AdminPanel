**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.72.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New look for the Containers page, in the style of Portainer
- **A count by state at the top:** **Total**, **Running**, **Stopped**, and **Unhealthy** and **Paused** when there are any. Click one to show only those; click it again to show all.
- **Sort by** Name, State, CPU, Memory or Age. Click again to reverse.
- **A search** across names, images, ports, Compose projects and networks.
- **One card per container:**
  - its state: *Up*, *Stopped*, *Unhealthy*, *Paused* or *Starting*;
  - how long it has been up, or when it stopped;
  - its image and published ports;
  - its Compose project and network;
  - who made it, when it was made in the panel;
  - **tiles** with live **CPU**, **Memory** (with a bar that turns amber, then red, as it nears its limit), **Processes** and **Ports**;
  - **buttons** on the right: start or stop, restart, details, or remove for a stopped one.
- **Click a name** for the details, console and log, as before. Its card stays marked while the details are open.
- **The cards for Images, Volumes, Networks and Docker itself** are now under the list, as *Docker on this machine*.
- **On a phone,** the tiles go two by two and the buttons go under each card.

### Fixed
On a phone the top bar of every page was wider than the screen, so the page could be pushed sideways. The host name now shrinks with "…" instead.

### Under the hood
- **`adminpanel-docker list`** also gives each container's Compose project, networks and health, and the panel account that made it (the `adminpanel.created-by` label).
- **Tests:** `tests/test_containers_dash.py` checks the new list fields and the page's new parts.
- **No new packages.**
