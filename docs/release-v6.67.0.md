**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.67.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: whose clock is off, on the Servers page
The Servers page compares every listed server's clock with this server's. Two minutes apart is enough for sign-in codes to fail there.
- **How it is measured:** every web server sends its time with each answer (the `Date` header), so the page's usual look at each server (`/api/health`) is enough. Nothing new is asked of the other servers, and they need no update for this.
- **On the page:**
  - A server more than 2 minutes off shows **Clock: 5 h 5 min behind this server's**, with a link to its own **Date & time** page, which says what is wrong and can fix it (6.65.0).
  - A line under the version summary says whether all the clocks agree.
  - If this server's own clock is not right, that line says so first. No comparison is trusted until it is fixed.
- **An alert** for each such server (`fleet_clock` on the phone; with app 0.48.0 it opens Fleet overview). It is raised only while this server's own clock is synchronized. The Alerts page never waits for the network: it uses the last look, and every 10 minutes it starts a fresh look at every listed server in the background.

### Under the hood
- **`fleet.py`:** `clock_skew()` reads the `Date` header and takes off the time on the way. Also new: `skew_words()` and `clock_alerts()`. `/api/fleet/hosts` adds `skew` and `clock_off` per server, and `clock` for this server.
- **`alerts.py`:** `fleet_clock_alerts()`. **`mobileevents.py`:** the type `fleet_clock`, with the screen `fleet`.
- **Contract:** `docs/mobile-api-v1.md` lists `fleet_clock` and the screen `fleet`.
- **Tests:** new `tests/test_fleetclock.py` makes a real TLS request to a made-up server whose clock is 5 hours slow. It also covers a right clock, a missing or bad `Date` header, the page's fields, the alert, this server's own clock not synchronized, and the background look.
- **No new packages.**
