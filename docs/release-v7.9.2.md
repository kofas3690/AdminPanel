**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.2_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

7.9.1 was tested again on Fedora 45. Every fix it was checked for works on the real system: the Network page's revert, the VPN and Websites with SELinux, the restart check after updates, the freed space on btrfs, and the rest. This release fixes what that test found next, and makes copying and pasting work in the Terminal.

### New: copy and paste in the Terminal with the mouse and keys
A right-click in the Terminal opened the browser's own menu, which cannot paste into it. Now the Terminal works like a desktop terminal:
- **Right-click** pastes what you copied, or, when text is selected, copies it.
- **Ctrl+Shift+V** pastes and **Ctrl+Shift+C** copies.
- **Shift+right-click** opens the browser's menu, as before.
- **Ctrl+C** still stops the running program, and **Ctrl+V** still goes to the program.

Several lines arrive as one paste, as with the Paste button, so a shell does not run them one by one while they arrive. Copied text no longer ends in the empty lines below it.

### Fixed: Software updates while another dnf is running (Fedora)
When another dnf was waiting, for example `sudo dnf install` left at its "Is this ok [y/N]:" question, the list of updates waited for it too. After a minute the page showed the web server's "504 Gateway Time-out", and each refresh left one more waiting dnf behind. The list now gives up after 25 seconds and says another program is using dnf. The busy box already shows which program that is.

### Fixed: Packages with no package lists yet (Fedora)
On a machine whose dnf had no package lists yet (just installed, or after `dnf clean all`), Packages found nothing and said only "dnf cannot install htop". Search and installing now say that dnf has no package lists yet, and to press **Check for updates** on the Software updates page first.

### Fixed: "Package lists are N minutes old" after a long download (Fedora)
When Check for updates downloaded new lists, which can take minutes, the age counted from the start of the download. It now counts from the end.

### Fixed: VPN keys left behind (all systems)
When turning the Quick VPN on failed, the key made for that try stayed on the server. After several tries the panel could refuse to make another ("too many stored keys"). That key is now deleted straight away. A key the VPN uses is never deleted.

### Fixed: applying network settings dropped an interface that did not change (Fedora)
Adding a VLAN, for example, also restarted the interface it sits on, which dropped that interface for a moment. Only the connections that actually changed are restarted now.

### Under the hood
- `static/page/terminal.js`: a `contextmenu` handler and `term.attachCustomKeyEventHandler()` for Ctrl+Shift+C / V. Pasting goes through `term.paste()`.
- `dnfquery.py`: `QUICK` (25 s) limits reading dnf's cache, and `why_failed()` turns dnf's "no cache" and a timeout into the pages' words. `cache_age()` also reads `repodata/*` and `solv/*`.
- `adminpanel-net`: `wg-key` has a `forget` operation, which deletes only a key nothing uses; Quick VPN calls it when turning on fails. `nm_apply()` leaves a running connection alone when its keyfile does not change.
- Tests: `test_terminal_paste.py`, `test_dnf_updates.py`, `test_vpn_easy.py` and `test_fedora_nm.py` gained checks for each of these.
