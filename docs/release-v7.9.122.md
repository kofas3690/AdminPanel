**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.122_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Git in the File manager

**Git…** beside Space opens the repository the current folder is in.

- **At the top:** the repository, its branch, and how many commits there are to push or pull (as of the last fetch or pull).
- **Changes:** every changed file (changed, new, deleted, renamed, or in conflict) with what changed in it, line by line. Tick the files to commit, write a message, and **Commit**. Only the ticked files go in, whole, as they are on disk; everything else, staged or not, stays as it is. Brand-new files start unticked, so a `.env` or a key is not committed by accident.
- **Your name:** if the account has no Git name and email yet, they are asked for once and kept for that repository.
- **History:** the branch's commits, newest first, each with its message and what it changed. A merge is compared with its first parent.
- **Pull** only ever moves the branch forward. It never writes over changes you have not committed. When both sides have new commits it changes nothing and says a merge or rebase is needed, in the Terminal. A remote that wants a password is refused with what to do, because no one can type it here.
- **Never as root:** Git runs as the connected account, even while sudo is on, because a repository's hooks and settings can start programs. Looking at a repository starts none of them. A repository that belongs to another account is not opened.
- In the middle of a merge, rebase, cherry-pick or revert, commit and pull wait until it is finished or aborted in the Terminal. Pushing, branches and merging stay in the Terminal too.
- Every commit and pull is in the audit log.
- **Packages:** the .deb and .rpm now recommend `git`, and the self-check looks for it.
- New module: gitrepo.py. New routes: `GET /api/fs/git`, `/diff`, `/log` and `/show`, and `POST /api/fs/git/commit` and `/pull`. New test: tests/test_fs_git.py (its real SSH and git part runs only as root with ADMINPANEL_SUDO_TEST=1).
