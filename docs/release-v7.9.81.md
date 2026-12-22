**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.81_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Disk space warnings, and safe clean-ups on the web and the phone

**New warnings** (on the web's alerts, by email and chat when set up, and on the phone):
- **Too little room, whatever the percentage.** On disks of 8 GB or more, less than 1 GB free is a warning, and less than 500 MB critical, because backups and updates stop below that. This matters when the percentage limits were raised: a 20 GB disk at 96% still has only 800 MB.
- **"/ is filling up: full in about N".** When the main disk grew by at least 2 points over the last day and would be full within 3 days at that rate. It is critical when less than 12 hours are left. It needs 12 hours of samples first, and says how fast it grows, such as "about 2.5 GB a day". It links to Disk usage, to see what is growing.
- The disk warnings for / now link to **Free up space**.

**Free up space has three more safe clean-ups:**
- **Unpacked update kits**: AdminPanel's own, in each person's `~/.cache/adminpanel-kits`. `tools/apply-kit.sh` unpacks each kit there and unpacks it again whenever needed. On a build machine like the test VM, these add up.
- **Crash reports** in `/var/crash`.
- **Old snap versions**: the previous version snapd keeps of each snap. The versions in use stay.

Symbolic links are never followed: a folder reached through a link is left alone, and a link inside a kit folder is removed as a link, not what it points to.

**On the phone** (AdminPanel Mobile 0.75.8): Free space lists the new ones, and administrators on a full phone can clean the safe ones with one tap: the package cache, the unpacked kits and the crash reports. Removing packages, old snaps and growing the volume stay on the web panel.

## Under the hood
- `adminpanel-freespace`: `kits-clean`, `crash-clean` and `snap-old`, and their sizes in `status`; the sudo rule allows exactly these.
- `freespace.py`: their web calls. `alerts.py`: the low-room limit and `fill_alerts()` (from the Overview graphs' samples).
- `mobilefreespace.py`: the new ideas, `cleanable`, and `POST /api/mobile/v1/freespace/clean` (contract section 21); capability and feature `freespace_clean`.
- New test `tests/test_disk_space.py`.
