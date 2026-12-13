**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.32_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: a new schedule no longer takes over an old one's last run
systemd remembers when a timer last fired (the panel's timers use `Persistent=true`, so a run missed while the server was off still happens). It keeps that in a file of its own, `/var/lib/systemd/timers/stamp-ap-NAME.timer`, which stays when the timer is removed.

So after you removed a container on a schedule and made a new one with the same name, the new one showed the old one's **last run** before it had ever run. Its result came from the new service, so a job that had never run could show an old date marked as ended well.

Now the stamp is removed with the schedule, and also before a new timer is made, which clears one left by an older panel. The file is removed directly, which works on every systemd version, including RHEL 8's 239, where `systemctl clean` does not exist.

The second run of `tools/apcheck.py` on the test server found this: its new `apcheck-job` showed the last run of the one removed an hour before. The check now tests that a new job has no last run.

### Under the hood
- `adminpanel-docker`: `stamp_drop()`, called by `sched_drop()` and `sched_run()`.
- `tests/test_sched_last_run.py`: the stamp.
