**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.14.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Scheduled reboot.** A new **Scheduled reboot** tab in the Software updates group. Choose a date and time (or use *In 1 hour* or *Tonight or tomorrow at 03:00*), confirm, and the reboot is booked. The page shows the booked time and how long is left, lets you change the time or cancel it, and says when a reboot is waiting for installed updates. Users who are logged in are warned by the system. The system itself keeps the booking, so it still happens if the panel is restarted.
- The time is worked out in your browser's time zone and rounded up to the next whole minute. It must be between two minutes and thirty days from now.

### Notes
- A booked reboot does not check whether a software update is running when the time comes. Avoid booking it at the time your automatic updates run.
- **Packages:** the programs needed are installed with the package. `systemd-sysv` (which provides `shutdown`) is added to Depends, and the self-check now looks for `shutdown`.

### Security note
- New root helper `adminpanel-schedule` with `status`, `set MINUTES`, `cancel` and `check`. It can only book a **reboot** (never a power-off), only between 2 minutes and 30 days ahead, and the message users see is fixed in the code. It will not replace or cancel a shutdown that is a power-off or something else, and it never reboots right now (the Overview page keeps its own stricter path with the machine name typed). The sudo rule uses a single trailing `*`. Every booking and cancellation, including a refused one, is recorded in the audit log.
