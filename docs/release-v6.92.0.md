**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.92.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: container and stack backups
A container keeps its data in folders and volumes, outside the image. You can now back that data up, and put it back, from the panel:

- **A container's page** has a **Backups** tab (administrators).
- **Each stack on the Compose page** has a **Backups** button (the box icon).

**Back up now** saves:
- the container's bind folders and named volumes;
- for a stack, those of all its containers, plus the stack's own folder (its file and `./` folders).

The backup goes into the **server's backup place** set on the Backups page: this server, a backup share or a disk. The server backup leaves these archives alone. The newest 10 of each container or stack are kept.

- **Stop it while it is copied** (on by default) stops what runs, copies, then starts it again, even when the copy fails. A database is then copied in one piece.
- **Left out, and said so:** Docker's socket, single files, and system folders such as `/etc`.

**Put back** returns the data to where it was:
- The containers are stopped meanwhile and started again.
- What is there now is **moved aside** (`FOLDER.before-restore-DATE`), not deleted, so you can go back. Delete it when all is well.
- A named volume that is gone is made again.
- If putting it back fails, everything is put back as it was.
- A stack whose file changed since: deploy it again afterwards.

**Safety:**
- An archive that names a system folder, or holds anything outside the folders its manifest names, is refused. A changed archive on a share cannot write anywhere else.
- Restoring needs enough free space and checks it first.
- Backups and restores are for administrators only, and audited.

### The guide: SSH keys and debugging
`docs/INSTALL.md`, section 5, has two new parts:
- **If a key is refused: `Permission denied (publickey,password)`.** What it means, and the three lines of `journalctl -u ssh` that tell you which case it is, each with its fix.
- **Guides that tell you to change SSH: what to keep and what to undo:**
  - don't turn SHA-1 `ssh-rsa` back on;
  - home folder 750, not 755;
  - don't leave a login key's private half on the server;
  - the panel's own key generator is safer.

Section 10, Troubleshooting, links to both.

### Under the hood
- **The backup helper** has `cbackup KIND NAME STOP BY`, `clist`, `cdelete FILE` and `crestore FILE BY`:
  - archives are named `adminpanel-ctr--KIND--NAME--DATE.tar.gz` and carry a manifest;
  - one container backup or restore runs at a time;
  - their sudo rules are added.
- **The helper now also checks that an archive was really written**, not only tar's exit code.
- **New `cbackups.py`:**
  - `GET /api/containers/backups`, plus `POST …/run`, `…/restore` and `…/delete`;
  - backups and restores are jobs followed at `/api/containers/jobs/ID`;
  - administrators only (`roles.ADMIN_ONLY`);
  - audited as `container_backup`, `container_restore` and `container_backup_delete`.
- **New `tests/test_container_backups.py`**, with real files and `tar` and Docker stood in for. It also runs as an ordinary user.
- No new packages.
