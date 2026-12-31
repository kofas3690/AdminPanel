**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.125_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Sign in to GitHub, and clone, in the Git window

- **GitHub…** at the top of the Git window sets up an SSH key for the connected account, so Fetch, Pull and Push work with GitHub without a password.
  1. **Make a key**, when the account has none that can be used here. It never replaces a key. One with a passphrase can't be used, because no one can type it here; it is left as it is, a second key is made for GitHub, and `~/.ssh/config` names it.
  2. **Copy the public key** and add it on GitHub. Only the public half is shown; the private half never leaves the server.
  3. **Test the connection** says the name GitHub knows the key by, or why it did not work.
  4. **Change origin to SSH**, when the repository uses a `https://github.com` address, which does not use the key. A token inside the old address is removed with it.
- **Who can use it:** the key has no passphrase, so anyone who can use the server account can push as you. To limit it to one repository, add it there as a deploy key instead.
- **GitHub's own key is checked** from the first connection: the one GitHub publishes is added to `known_hosts` when there is none for github.com. An entry that is there is never changed, and a server with a different key is refused.
- **Clone:** opening Git… in a folder that is not in a repository offers to clone one into it. It makes a new folder, never writes over anything, and leaves nothing behind when it fails. It takes `https://` and SSH addresses, without a password in them, and stops after 13 minutes.
- All of it runs as the connected account, never as root, even while sudo is on, and is in the audit log.
- Clearer reasons when a remote refuses a key or a repository is not found.
- **Packages:** nothing new to install; `openssh-client` and `git` were there already. The self-check now looks for `ssh-keygen` too.
- New module: gitsignin.py. New routes: `GET /api/fs/git/signin`, and `POST /api/fs/git/signin/key`, `/signin/test`, `/signin/remote` and `/clone`. New test: tests/test_fs_gitsignin.py (its real SSH and git part runs only as root with ADMINPANEL_SUDO_TEST=1).
