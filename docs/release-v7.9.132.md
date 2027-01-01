**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.132_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Share a file by link

In the File manager, select a file and press **Share…** (or right-click, **Share by link…**). Anyone who has the link can download that file, without a panel account.

- **You choose** how long it works (1 hour to 30 days), how many downloads (1, 5, 20 or no limit) and a password if you want one.
- **It shares a copy** of the file as it is now, kept in the panel's own data. Nobody with the link reaches your files, the Linux account or the panel, and later changes to the file are not shared.
- **The link is shown once.** The panel keeps only a fingerprint of it, so copy it then. **New link** makes another for the same file, and the old one stops.
- **Shared now**, in the same window, lists every link with its downloads, when it ends and who made it. **Cancel it** stops one at once and deletes the copy. A link also ends by itself: at its time, at its last download, or when the person who made it is no longer an administrator.
- **Ten wrong passwords in a row** stop the link for 15 minutes. Each link made, download, wrong password and cancel is in the audit log, with the address it came from.
- **A download counts when it starts,** so one that breaks off uses one up. Looking at the page does not.
- **Who can reach it:** only someone who can reach the panel's address: on a home or office network, or over your VPN. If the panel has a list of allowed addresses, it holds for shared links too. With the panel's own certificate, their browser warns first, as yours did.
- **Limits:** one file (compress a folder first), up to 500 MB, 50 links at a time, and 1 GB of disk stays free. Only administrators can share.
- **Packages:** nothing new to install.
- New module: sharelink.py. New routes: `GET` and `POST /api/fs/links`, `POST /api/fs/links/{id}/renew`, `DELETE /api/fs/links/{id}`, and without a sign-in `POST /api/share/open`, `POST /api/share/start` and `GET /api/share/get/…`. New page: share.html. New test: tests/test_file_links.py.
