**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.131_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Replace in files

In the File manager's **Find**, search with **Containing**. Below the result, type the new text and press **Preview…**.

- **Nothing changes until you say so.** The preview shows every place, file by file, the old text struck out and the new one beside it. Untick files to leave them out, then press **Replace in N files**.
- **The text is taken as it is,** never as a pattern. It follows the search's Match case, and **Whole words** leaves longer words alone. An empty new text takes the old one out.
- **Every file's old version is kept first,** in its versions (History in the editor). A file whose old version can't be kept is not changed. One that changed after the preview is left alone too.
- **Undo** puts the old text back in all of them, except files changed again since.
- **System files are checked,** with sudo on, as in the editor. Files checked together (all of nginx's, Apache's or sshd's included files) are changed together and checked once, so a name used in several of them can be changed; when the check fails, all of them are put back. You can go on anyway, but never with a sudoers file. A service that needs it can be reloaded from the same window.
- **Limits:** UTF-8 text files up to 256 KB, 200 files in one go. Left out, with the reason: larger and other files, Git's own files and kept versions.
- **Packages:** nothing new to install.
- New module: replacer.py. New routes: `POST /api/fs/replace`, `/replace/preview` and `/replace/undo`. New test: tests/test_fs_replace.py (its real SSH, sudo and nginx part runs only as root with ADMINPANEL_SUDO_TEST=1).
