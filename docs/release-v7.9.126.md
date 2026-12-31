**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.126_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Deploy on push, in the Git window

**Deploy** is a new tab for a repository. When someone pushes to the branch it follows, the server pulls it, runs a command you chose, and can then restart a service.

- **It looks for itself:** every few minutes (you choose, 1 to 1440) the server asks the remote for new commits. GitHub never has to reach the server, so it works on a home or office network, with nothing to open in the firewall.
- **The command** runs in the repository as the account, never as root, with a time limit. `DEPLOY_OLD` and `DEPLOY_NEW` hold the two commits. Without a command it only pulls.
- **The service** is optional, and choosing one needs Use sudo to be on. It adds one sudo rule, `/etc/sudoers.d/adminpanel-deploy-…`, that lets this account restart that one service and nothing else. After the restart it checks that the service is still running 5 seconds later.
- **The last 20 runs** are listed with their commit, result and output. **Look now** checks at once; **Run again** repeats the command and restart for the commit that is there. Each result is also in the journal, under `adminpanel-deploy`.
- **When it can't pull** (another branch is checked out, a merge is unfinished, uncommitted changes are in the way, or both sides have new commits) it changes nothing, says why once, and tries again at the next look.
- **When the command fails** it is not repeated until there is another commit or you press Run again. The new files stay; it does not go back to the old commit. A run cut off by a restart of the server runs again.
- **Who can start it:** anyone who can push to that branch can run anything the account may, so use it only for a branch whose writers you trust.
- **How it runs:** one line in the account's own crontab. It goes on while the panel is stopped, and also if the panel is removed, so remove a deploy first if you don't want it any more. **Remove…** takes away the line, the history and the sudo rule.
- **Packages:** nothing new to install; `cron`, `python3` and `git` were there already.
- New modules: deploys.py and deployer.py. New routes: `GET` and `POST /api/fs/git/deploy`, `GET /api/fs/git/deploy/log`, and `POST /api/fs/git/deploy/run` and `/remove`. New test: tests/test_fs_deploy.py (its real SSH, git, cron and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).
