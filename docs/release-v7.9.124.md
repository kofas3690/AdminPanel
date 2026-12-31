**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.124_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Push, fetch, branches and discard in the Git window

- **Fetch** looks at the remote for new commits. No file and no branch here changes; the line at the top then says how many there are to pull.
- **Push…** sends the current branch's commits, after asking and showing where they go. A branch that is not on the remote yet is made there and followed from then on. It never forces: when the remote has commits this branch lacks, nothing is sent and it says to pull first. Tags are not sent.
- **Signing in to the remote:** it uses what the account already has, an SSH key without a passphrase or a token kept by a Git credential helper. No one can type a password here. A password or token inside a remote's address is never shown.
- **Branches** is a new tab: this repository's branches and those that are only on the remote. **Switch to it**, make a branch here that follows a remote one, or create a new branch from where you are. A switch that would write over changes you have not committed is refused.
- **Discard changes…** above a file's changes puts it back as in the last commit. What was there is never lost: the text it had is kept in the file's versions (**History** in the editor), and a new file goes to the account's recycle bin. If it can't be kept, the file is left as it is. **Bring it back** does the same for a deleted file.
- All of it runs as the connected account, never as root, even while sudo is on, waits while a merge or rebase is unfinished (Fetch does not have to), and is in the audit log.
- **Fixed:** an action on very many files with long paths could fail, because Linux limits how long one command may be. Such a command now goes to the server another way.
- Merging, rebasing, deleting branches and changing remotes stay in the Terminal.
- New routes: `GET /api/fs/git/branches`, and `POST /api/fs/git/fetch`, `/push`, `/switch` and `/discard`. New test: tests/test_fs_gitpush.py (its real SSH and git part runs only as root with ADMINPANEL_SUDO_TEST=1). No new packages.
