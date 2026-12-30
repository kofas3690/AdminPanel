**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.118_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Search inside files

Find (7.9.114) can now look for text inside files.

- **Containing** searches the contents of the files below the folder. It looks for the text exactly as typed, so characters such as `.`, `*`, `$` and quotes are just characters, not a pattern. It ignores upper and lower case unless **Match case** is ticked.
- **Results** are grouped by file: its name and folder, then its matching lines with their line numbers and the text found highlighted. At most 5 lines per file and 500 files are shown.
- **Open** (or clicking a line) opens the file in the editor at that line.
- It combines with the other filters (name, size, when changed, hidden, other disks).
- It searches files only, skipping binary files and files over 10 MB, and the message says so. Like Find, it stops after a minute. Folders the account may not read are counted; turn on sudo to search them too.
- The audit log records each search, but only the length of the text searched for, never the text itself.
- The editor can now go to a given line for other features too (`goLine`). New test: tests/test_fs_grep.py, with the real find, xargs and grep (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).
