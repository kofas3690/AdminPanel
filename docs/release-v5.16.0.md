**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.16.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Backup alerts.** The Alerts page, the top-bar count and every channel you have set up (email, Telegram, WhatsApp) now cover backups, as long as backups are switched on:
  - **The last backup failed** (critical), with the reason and how long ago.
  - **No backup for too long** (warning): the last good backup is older than the schedule allows (36 hours for daily, 8 days for weekly).
  - **Backups are on but none has run** (warning), after the schedule has had time to run once.
  Nothing is said while a backup is running or while backups are switched off. The alert clears by itself after the next good backup.
- **Out of file slots (inodes).** A disk can stop accepting new files while it still has free space, when it holds millions of tiny files. The Alerts page now warns at 90% of inodes used and goes critical at 97%, with a hint about where to look. Filesystems that do not report inodes (such as Btrfs) are skipped.

### Notes
- No new package is needed.
- The backup report is read through a new, cheap command of the existing backup helper (`brief`), which does not connect a share or list the copies, and is kept for two minutes because the Alerts list is requested often. If the helper cannot be reached the last good reading is used.

### Security note
- One command was added to the existing sudo rule for `adminpanel-backup`: `brief`, which takes no arguments and only reads the schedule and the last result. No new helper was added.
