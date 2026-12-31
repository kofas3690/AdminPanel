**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.130_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## A Deploys page

**Tools, Deploys** lists every repository on this server that deploys by itself, in one place.

- **Each one shows** how it is (working, failed, failed and undone, can't pull, can't reach the remote, running, off), the last commit and when, why it failed, the service it restarts, and when it looks for new commits next.
- **Buttons:** Look now, Run again, Deploy it anyway (when a commit is held), Turn off or on, and Runs, with each run's output and **Go back to it**. **Settings** opens the repository's Deploy tab.
- **Connecting:** the list needs no connection. The buttons, the output and the next look need you to be connected as that Linux account; the page has a button for it, and the connection is shared with the File manager. A page left open does not keep a connection from ending.
- **Turn off and on** keep the other settings, so a deploy can be paused without setting it up again.
- **A deploy whose folder is gone** says so and can be removed here.
- **Alerts** about deploys now lead to this page. For administrators only.
- **Not in the list?** The panel knows the deploys it set up or showed. One from 7.9.126 that was never opened since shows after you connect as its account once.
- **Packages:** nothing new to install.
- The page has a short tour, and the File manager's tour mentions Use sudo.
- New page: static/deploys.html. New routes: `GET /api/fs/git/deploy/all` and `POST /api/fs/git/deploy/switch`.
