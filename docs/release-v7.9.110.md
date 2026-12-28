**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.110_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## sudo in the File manager

The File manager can now open and change files that need root, such as configuration in `/etc` or files in `/root`. You stay connected as your own account and turn on **sudo**.

- **Use sudo…** beside the account asks for the account's own password, which sudo checks on the server. An account allowed sudo without a password can leave it empty. An account that may not use sudo is told so, and the panel gives it nothing more.
- **How it works:** with sudo on, the file manager's SFTP sessions and its copy, move and delete commands run through `sudo` on the server. The account's own sudo rules decide what is allowed, and the panel itself never runs anything as root for this.
- **For 30 minutes at most.** An orange **sudo** badge shows the minutes left, and a bar reminds you that you are working as root and that new files and folders belong to root. **Stop sudo** turns it off sooner.
- **The password:** kept only in the panel's memory, for that one connection. It is never written to disk, a log or a command line: it goes to sudo on its standard input. Stopping sudo, disconnecting, signing out or the connection going idle forgets it. If the password changes or the account loses sudo, sudo turns itself off and says so.
- **Wrong passwords count** like wrong sign-in passwords (tries left, then a wait).
- **Audit log:** every file action done with sudo names the account as "kofas (sudo)", and turning sudo on or off is logged too.
- **Packages:** the .deb now names `openssh-sftp-server` itself (it came with openssh-server before). The self-check says whether sudo can be used in the File manager.
- Administrators only, like the File manager itself. The root account still can't sign in here.
- The File manager's dialogs (the editor, Properties, sudo) now have a solid background in the Liquid themes.
- New test: tests/test_fs_sudo.py. It runs against a real SSH server and the real sudo, but only as root with ADMINPANEL_SUDO_TEST=1, because it adds throwaway accounts.
