**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.128_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Undo a deploy

- **Go back by itself:** a new switch in the Deploy settings, off until you turn it on. When the command or the service restart fails, the server goes back to the last commit that worked, then runs the command and the restart again for that one. The run's output shows both.
- **Go back when you ask:** open an earlier run that worked and press **Go back to this commit…**.
- **The newer commit is held.** It stays on the remote and is not pulled again until someone pushes another one. **Deploy it anyway** tries the held one again.
- **Nothing of yours is lost.** Changes you have not committed are never touched: if one is in the way, it does not go back and says so. It also refuses when there are commits here that are not on the remote.
- **What it can't undo:** anything the command changed outside the repository, such as a database. If the command changes files that Git tracks, those changes can be in the way of going back too.
- **The alert** then says that the deploy failed and was undone, and to which commit. It clears when a later run works.
- A run cut off by a restart of the server while it goes back is finished at the next look.
- **Packages:** nothing new to install. `POST /api/fs/git/deploy` takes `undo`, and `/run` takes `back` and `release`.
