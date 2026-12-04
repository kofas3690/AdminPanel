**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.1.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: get a backup back from the other server
Since 6.99.0 the backups are copied to another server. Now you can also bring one back: when this server's disk was lost, when you are setting up a new server, or when you want an older backup. It is the new step 5 of **Copy to another server** on the **Backups** page, for administrators.

1. **Make the restore key.** This is a second key, separate from the copy key. The page shows a line to add on the other server, which lets that key only *read* the folder (`rrsync -ro`). The copy key stays write-only, so a stolen server still cannot read your backups back with it.
2. **List the backups there.** You see each backup's size and date, and which ones are here already.
3. **Bring it back.** The backup is copied into the backup place, next to the others, and followed until it is done. It then shows in **Copies** (a container's or stack's on its Backups tab), and you put it back from there as usual.
4. When you have what you need, **remove the line** on the other server (the page shows the command), then press **Forget the restore key**. If you keep the restore key for more than a day, it becomes an alert.

Bringing a backup back is careful:
- It never replaces a file that is here.
- It needs room for the file first.
- It downloads into a new folder, and keeps the file only if it is exactly the one compressed file that was listed, at its listed size.

On a new server: install the panel, fill in step 1, Save, trust the other server's key (step 3), then use step 5.

Put an old backup back soon: the next scheduled backup removes the oldest copies beyond **Keep**.

### Under the hood
- **`adminpanel-offsite`:** new commands `rkey make|forget`, `list` and `fetch NAME BY`. The restore key is kept in `/var/lib/adminpanel/offsite` (root only), and the last things brought back in `fetched.json`. A fetch shares the copy's lock, so only one transfer runs at a time.
- **Routes** (`/api/backup/offsite`, administrators only, not from a phone): `POST /restore-key`, `POST /restore-key/forget`, `GET /remote`, and `POST /fetch` (a job of kind `offsite-fetch`).
- **Audit:** `offsite_restore_key`, `offsite_restore_key_forget` and `offsite_fetch`.
- **Alerts:** the new alert `offsite:restore-key` reaches the phone as the event `backup_restore_key_kept` (phone API contract, section 7).
- **Sudo:** the rule allows the new helper commands.
- **New test:** `tests/test_offsite_restore.py`.
- **Tested for real** against an SSH server: the restore key could list and read, but could not write, run a shell or leave the folder, and the copy key still could not read back.
- **No new programs are needed:** rsync (with rrsync) is already installed with the package.
