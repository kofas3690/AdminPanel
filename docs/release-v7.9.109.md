**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.109_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Update all on the Installed tab

The app store's Installed tab can now update every app that has an update in one go. It is the automatic update's Update all (the one the phone has had since 7.9.33), with the newer fix versions of 7.9.107 added.

- **Update all…** shows when any app has an update. It first lists what each app will get, and what is left out and why, then asks.
- **What each app gets:**
  - a newer build of its own tag (for example `latest`) is updated as the automatic update does it. The new container is watched for the Automatic updates wait (90 seconds unless changed). If it does not stay up, the old one is put back and that update is held.
  - a stack with a newer image is updated as a stack.
  - a newer **fix** version (1.29.3 to 1.29.4) is changed to, as Change version does.
- **Left out, with why:** what the automatic update leaves out (a stopped container, one in the middle of its scheduled run, an update held after a rollback); an app whose only newer version is a minor or major one, since that can change how it works (use Change version on its page, after reading its notes); and a stack's container with only a newer version (change it in the stack's file).
- **One at a time, never beside another update:** it shares the automatic update's lock, so it never runs at the same time as the daily automatic update or the phone's Update all. A failed app does not stop the others, and the result says which ones failed and why. It shows in the automatic update's progress and history on the Containers page, and the maintenance window (when switched on) covers it.
- **Followed live** like any other container job, and picked up again if you leave the page.
- **Who:** administrators on the web; on the phone, a full phone of an account allowed templates and Recreate (app 0.76.25, **Update all** on the App store's Installed tab).
- The panel now never drops a running container job from its list of recent jobs.
- New module: updateall.py. New phone routes: `GET` and `POST /api/mobile/v1/templates/update-all` and `GET /api/mobile/v1/templates/update-all/{job}` (feature `store_update_all`, contract section 59). New test: tests/test_update_all.py.
