**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.13.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed (storage)
- **A stuck disk could freeze the panel.** Asking a filesystem for its size can wait forever when the disk behind it has disappeared (a lost iSCSI disk, for example). The Storage page, the Alerts page and the alert checker all asked, so one stuck mount could tie up every request. Each question now gets five seconds. A mount that does not answer is shown as **Not answering**, raises a critical alert, and is left alone for a minute before the next try.
- **Network shares were missing from the Filesystems table.** Mounted NFS and SMB shares now show with their size and usage, marked *(network share)*.
- **The same disk was listed several times** when it is mounted in more than one place (bind mounts, Btrfs subvolumes). It now has one row with *also mounted at ...* under it, and the Alerts page reports it once.
- **Disk usage silently left folders out** when the measurement ran out of time: the folders it had not reached simply were not listed. They are now listed and marked *(not measured)*, and the notice says how many.
- **Disk usage could not look inside a folder on another filesystem** (for example /home when it is a separate disk). Those entries are now links.
- **Disk and share actions that timed out were not written to the audit log**, although the change may have partly happened. They are now recorded as failed, with a message to check the device state before retrying.
- **Swap on Btrfs, ZFS, tmpfs, overlay or a network share** failed with a confusing error. The Swap page now says why a swap file cannot go there and disables the button; where a filesystem makes a sparse file that cannot be used as swap, the file is written out in full and tried again.
- **Disk health**: several requests arriving while a reading was in progress each started their own slow reading; they now share one. A failing background reading is recorded once in the audit log (`disk_health_failed`) instead of being ignored.
- The Storage page now shows the error when it cannot load, instead of staying empty. A damaged answer from the disk helper gives a clear message instead of a crash.

### Notes
- No new package is needed, and no new root helper or sudo rule was added.
- Not covered by this audit: the partition, LVM, RAID, LUKS and iSCSI operations inside the large `adminpanel-disk` helper. Those need a real test disk.
