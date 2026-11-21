**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.26.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: backups no longer swallow editor servers and caches
Found on the test server: after a few days the backup grew from about 110 MB to 600 MB, because the home folder held a VS Code remote server (`.vscode-server`). With the disk nearly full, the next runs were then refused by the 500 MB free-space guard.
- Folders named `.vscode-server`, `.vscode-server-insiders`, `.cursor-server` and `.cache` are now left out of backups. They are downloaded again when needed; your own files are unchanged.
- New test `tests/test_backup_skip.py` runs the real `tar` and checks what is in the archive.
