**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.46.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the Lightsail browser SSH warning had no link
The Security check page only keeps links from a fixed list, so a bad helper reply can never put an arbitrary link on the page. 6.46.0's new warning, "Lightsail browser SSH", points to the SSH server page (`/sshd.html`), which wasn't on that list. The warning appeared, but without its link. It is on the list now. Nothing else changed.

### Under the hood
- `seccheck.py`: `/sshd.html` added to `LINKS`.
- `tests/test_cloud_ssh.py` checks that the link is kept.
