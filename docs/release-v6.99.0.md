**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.99.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: copy the backups to another server
A backup on the same disk, or with the same provider, is lost with it. The **Backups** page has a new section, **Copy to another server** (administrators). It copies the finished backups, the server's and the containers', to a folder on another server you have, over SSH with rsync. It runs once a day at the hour you choose, and when you press **Copy now**.

It is set up in four steps on the page:
1. **Where to:** the server, port, user and folder there. Two choices:
   - **Remove a copy there when its backup is removed here** (on by default), so the other server keeps the same backups as this one. Only files with backup names are ever removed there.
   - **A speed limit**, if the line is shared.
2. **Let the other server accept this server's key.** The panel makes its own key, for this only, and shows the commands to run once on the other server, ending with a line for `authorized_keys`:
   `command="rrsync -wo /home/backups/web1",restrict ssh-ed25519 ...`
   - `rrsync` comes with rsync. With `-wo`, the key can only write into that folder: it cannot read the backups back, run a shell, or reach anything else.
   - Add `-no-del` if copies there must never be removed.
3. **Trust the other server's key.** **Look at its key** shows its fingerprint. Compare it with what the other server says of itself (`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`), then trust that one. SSH then refuses any other key, so nobody in between can pretend to be it.
4. **Test, and Copy now.** The copy is a job you can watch, and the last ten results are listed.

**Only finished backups are sent:** `adminpanel-backup-DATE.tar.gz` and `adminpanel-ctr--...tar.gz`, never a `.partial` file or anything else in the folder.

**Errors say what to do:**
- the key was refused: add the line;
- the server's key changed: it was set up again, or someone is in between;
- rrsync is missing there;
- the server could not be reached.

**Alerts** (Alerts page, email or chat, the phone as `backup_offsite_failed`):
- when a copy fails;
- when there has been no good copy for two days while it is on.

This was run against a real SSH server with `rrsync -wo`, end to end:
- sending, and removing there;
- that the key cannot read back or get a shell;
- that a changed server key is refused.

### Under the hood
- **New root helper `adminpanel-offsite`:**
  - `status`, `set`, `scan`, `trust`, `forget`, `test`, `run` and `check`;
  - its key, the trusted host key and the settings are in `/var/lib/adminpanel/offsite` (root only);
  - SSH runs with `-F /dev/null`, `IdentitiesOnly`, no agent, no password, `StrictHostKeyChecking=yes` and its own `known_hosts`;
  - it has its own sudo rule, and is in the self-check and in the package's removal.
- **New `offsite.py`:**
  - the routes under `/api/backup/offsite`, administrators only (`roles.ADMIN_ONLY`), never from a phone;
  - a copy runs as a job;
  - a watcher copies once a day;
  - audited as `offsite_settings`, `offsite_trust`, `offsite_forget` and `offsite_copy`.
- **The package now installs `rsync`** (Depends). The self-check looks for `rsync` and `ssh-keyscan`.
- **New `tests/test_offsite.py`.**
