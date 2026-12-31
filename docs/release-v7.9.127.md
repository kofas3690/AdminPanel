**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.127_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Alerts for deploys on push

- **A failed deploy is an alert** on the Alerts page, and goes to email, Telegram, WhatsApp and the phone like the others. That is a command or a service restart that failed, or new commits that could not be pulled. It says why and where the repository is.
- **It clears** when a later run works, when what was in the way of pulling is gone (for example, after you pulled by hand), or when the deploy is switched off or removed. If a second push fails while the alert is still there, no new message is sent.
- **A remote that can't be reached for an hour** is an alert too, for example after its key was removed from GitHub. It clears when the remote answers again.
- **How the panel knows:** the account's deploy program writes each result to the journal, and the panel reads it there about once a minute. It only believes lines written by the account whose deploy it is. It needs no password, no open connection and no root for this.
- **Deploys set up in 7.9.126:** open the repository's Deploy tab once after updating. That brings its program up to date and tells the panel about it; before that it makes no alerts.
- **A deploy whose folder is gone** can be removed now: open Git… in a folder that is not in a repository, and it is listed below Clone.
- **Packages:** nothing new to install.
- New route: `GET /api/fs/git/deploy/gone`. New phone event types: `deploy_failed` and `deploy_remote_away`.
