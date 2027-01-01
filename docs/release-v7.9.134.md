**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.134_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Compare two files

In the File manager, select two files and press **Compare…** to see them side by side, and copy changes from one to the other. For files in different folders, select the first and press **Compare…**, then do the same with the second.

- **Only the places that differ are shown,** with three lines around each. In a changed line, the part that differs is marked.
- **Arrows copy one change** to the left or to the right. The other side shows at once how it will be. **Copy all** takes every change.
- **Nothing is written until you press Save.** A file is then saved once, whatever the number of changes, and its old version is kept first (History in the editor). A file that changed since you compared is left alone.
- **Undo** puts both files back as they were before the save.
- **Ignore spaces** hides lines that differ only in spaces and tabs.
- **Line endings are told apart from the text.** A Windows file and a Linux file with the same text say so, and copied lines get the endings of the file they go to.
- **System files are checked,** with sudo on, as in the editor: when nginx -t, say, finds a problem, the old text is put back. A service that needs it can be reloaded from the same window.
- **Limits:** UTF-8 text files up to 256 KB. Not Git's own files or kept versions.
- **Packages:** nothing new to install.
- New module: comparer.py. New routes: `POST /api/fs/compare` and `/compare/save`; Undo is the one of Replace in files. New test: tests/test_fs_compare.py (its real SSH, sudo and nginx part runs only as root with ADMINPANEL_SUDO_TEST=1).
