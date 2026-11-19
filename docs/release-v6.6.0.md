**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.6.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: performance history for the phone app
The panel already recorded CPU, memory, disk and network once a minute for seven days (the Overview graphs). The phone app can now read that history: `GET /api/mobile/v1/metrics/history?range=1h|6h|24h|7d` returns up to about 240 chart points, exact minimum / average / maximum for the range, the latest reading, how much of the range was actually recorded, and the panel's own warning levels for display.

The sampler now also records the one-minute **load average** and the **temperature** of the hottest sensor, and notes when a reading could not be taken. A machine without a temperature sensor (most virtual machines) shows temperature as unavailable, never as 0. Gaps stay gaps: while the panel was stopped nothing was recorded and nothing is invented. Every timestamp is the panel's own clock, and the reply says whether the sampler looks stuck, so the phone can label old data as old.

Every role and a read-only phone may read it (it shows what the web Overview already shows); nothing can be changed through it. The calls are in [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 11. The capabilities answer now says `"metrics_history": true`.

### Good to know
- Existing data is kept. The history table gets three new columns when the panel starts; older rows simply have no load or temperature.
- Nothing changes in the web panel. Older app versions keep working; they do not show the performance screen.
- No new package, no root helper and no new audit lines (reading history is not an action).
