**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.129_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The File manager on the phone

Needs the phone app 0.76.26. The panel's part:

- **Off until you turn it on:** File manager, **Phone app**, at the foot of the page. Only an administrator's full phone can use it, never a read-only one.
- **What the phone can do:** look through folders, view and edit text files up to 256 KB, see the end of larger ones, make and rename files and folders, see a file's earlier versions and put one back, and move things to the recycle bin and back. Deleting for good, moving, copying, uploading, permissions and owners stay on the web.
- **The same rules as the web:** the phone connects as a Linux account with that account's password and reaches only what that account may. sudo is a second step, for 30 minutes at most. Saving keeps the old version, and system files are checked before they count.
- **A connection belongs to one phone.** It ends after 15 minutes without use, when the phone is unpaired, when the person is no longer an administrator, and at once when the switch is turned off.
- **Passwords** are not stored by the panel and are in no log. Every line in the audit log names the phone.
- **Fixed:** when a sudoers file did not pass its check, the editor said so without the reason. It shows visudo's own words now, on the web too.
- **Packages:** nothing new to install.
- New module: mobilefiles.py. Contract section 60, `features.files`, capability `files`. New routes: `GET` and `PUT /api/fs/phones`, and `/api/mobile/v1/files/…`. New test: tests/test_phone_files.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).
