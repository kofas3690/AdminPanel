# Release notes

Install guide: [docs/INSTALL.md](docs/INSTALL.md). Upgrading from any earlier version: `sudo apt install ./adminpanel_VERSION_all.deb` then `sudo adminpanel-selfcheck`. Accounts, certificate, port and settings are kept.

---

## v7.9.134: Compare two files (2027-01-01)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.134_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Compare two files

In the File manager, select two files and press **Compare…** to see them side by side, and copy changes from one to the other. For files in different folders, select the first and press **Compare…**, then do the same with the second.

- **Only the places that differ are shown,** with three lines around each. In a changed line, the part that differs is marked.
- **Arrows copy one change** to the left or to the right. The other side shows at once how it will be. **Copy all** takes every change.
- **Nothing is written until you press Save.** A file is then saved once, whatever the number of changes, and its old version is kept first (History in the editor). A file that changed since you compared is left alone.
- **Undo** puts both files back as they were before the save.
- **Ignore spaces** hides lines that differ only in spaces and tabs.
- **Line endings are told apart from the text.** A Windows file and a Linux file with the same text say so, and copied lines get the endings of the file they go to.
- **System files are checked,** with sudo on, as in the editor: when nginx -t, say, finds a problem, the old text is put back. A service that needs it can be reloaded from the same window.
- **Limits:** UTF-8 text files up to 256 KB. Not Git's own files or kept versions.
- **Packages:** nothing new to install.
- New module: comparer.py. New routes: `POST /api/fs/compare` and `/compare/save`; Undo is the one of Replace in files. New test: tests/test_fs_compare.py (its real SSH, sudo and nginx part runs only as root with ADMINPANEL_SUDO_TEST=1).

---

## v7.9.133: Messages about shared links (2027-01-01)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.133_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Messages about shared links

The panel can tell you when a file you shared by link is downloaded, and it tells you when someone keeps guessing a link's password. Messages go through the channels you already set up on the Alerts page: email, Telegram, WhatsApp or ntfy.

- **When it is downloaded:** tick **Send me a message when it is downloaded** as you make the link. In **Shared now**, **Message me** turns it on or off for a link at any time. The message names the file, when and from which address, and how many downloads there have been. It also says when that was the last one allowed.
- **Not a flood:** the first download is told at once. More within ten minutes come together in one message.
- **Wrong passwords:** ten in a row pause a link for 15 minutes, as before, and now you get a message with the address they came from. This is on for every link with a password, at most once every six hours for each.
- **Never in a message:** the link itself or its password.
- **A download never waits for a message.** If a channel does not take one, the audit log says so (`share_link_message_failed`).
- Links made with 7.9.132 keep working, with download messages off until you turn them on. Restarting the panel drops download messages still waiting for their ten minutes; the downloads are in the audit log all the same.
- **Packages:** nothing new to install.
- New route: `PUT /api/fs/links/{id}`. New test: tests/test_link_alerts.py.

---

## v7.9.132: Share a file by link (2026-12-31)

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

---

## v7.9.131: Replace in files (2026-12-31)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.131_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Replace in files

In the File manager's **Find**, search with **Containing**. Below the result, type the new text and press **Preview…**.

- **Nothing changes until you say so.** The preview shows every place, file by file, the old text struck out and the new one beside it. Untick files to leave them out, then press **Replace in N files**.
- **The text is taken as it is,** never as a pattern. It follows the search's Match case, and **Whole words** leaves longer words alone. An empty new text takes the old one out.
- **Every file's old version is kept first,** in its versions (History in the editor). A file whose old version can't be kept is not changed. One that changed after the preview is left alone too.
- **Undo** puts the old text back in all of them, except files changed again since.
- **System files are checked,** with sudo on, as in the editor. Files checked together (all of nginx's, Apache's or sshd's included files) are changed together and checked once, so a name used in several of them can be changed; when the check fails, all of them are put back. You can go on anyway, but never with a sudoers file. A service that needs it can be reloaded from the same window.
- **Limits:** UTF-8 text files up to 256 KB, 200 files in one go. Left out, with the reason: larger and other files, Git's own files and kept versions.
- **Packages:** nothing new to install.
- New module: replacer.py. New routes: `POST /api/fs/replace`, `/replace/preview` and `/replace/undo`. New test: tests/test_fs_replace.py (its real SSH, sudo and nginx part runs only as root with ADMINPANEL_SUDO_TEST=1).

---

## v7.9.130: A Deploys page (2026-12-31)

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

---

## v7.9.129: The File manager on the phone (2026-12-31)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.129_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The File manager on the phone

Needs the phone app 0.76.26. The panel's part:

- **Off until you turn it on:** File manager, **Phone app**, at the foot of the page. Only an administrator's full phone can use it, never a read-only one.
- **What the phone can do:** look through folders, view and edit text files up to 256 KB, see the end of larger ones, make and rename files and folders, see a file's earlier versions and put one back, and move things to the recycle bin and back. Deleting for good, moving, copying, uploading, permissions and owners stay on the web.
- **The same rules as the web:** the phone connects as a Linux account with that account's password and reaches only what that account may. sudo is a second step, for 30 minutes at most. Saving keeps the old version, and system files are checked before they count.
- **A connection belongs to one phone.** It ends after 15 minutes without use, when the phone is unpaired, when the person is no longer an administrator, and at once when the switch is turned off.
- **Passwords** are not stored by the panel and are in no log. Every line in the audit log names the phone.
- **Fixed:** when a sudoers file did not pass its check, the editor said so without the reason. It shows visudo's own words now, on the web too.
- **Packages:** nothing new to install.
- New module: mobilefiles.py. Contract section 60, `features.files`, capability `files`. New routes: `GET` and `PUT /api/fs/phones`, and `/api/mobile/v1/files/…`. New test: tests/test_phone_files.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).

---

## v7.9.128: Undo a deploy (2026-12-31)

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

---

## v7.9.127: Alerts for deploys on push (2026-12-31)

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

---

## v7.9.126: Deploy on push (2026-12-31)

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

---

## v7.9.125: Sign in to GitHub, and clone, in the File manager (2026-12-31)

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

---

## v7.9.124: Git push, branches and discard in the File manager (2026-12-30)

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

---

## v7.9.123: Recycle bin in the File manager (2026-12-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.123_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Recycle bin in the File manager

**Delete** no longer has to be final. It asks whether to **Move to recycle bin** or **Delete for good**.

- **Undo** appears in the status bar right after something is moved to the bin.
- **Bin…** (in the toolbar, and under Places) lists what was deleted, where it was, when, how big it is and how long it is still kept. **Put back** returns an item to where it was, with its owner and permissions. If its folder is gone, the folder is made again.
- **Never written over:** when something is in the old place now, it asks whether to put the item back beside it, with "(restored)" in the name.
- **30 days:** items older than that are removed for good the next time the bin or the Space window is opened. Until then they still use disk space. **Empty it…** does it at once, and **Ways to free space** shows how much the bin holds.
- **Whose bin:** without sudo, your account's own (`~/.local/share/Trash`, the same one a desktop on the server uses, so items deleted there show too and are never removed by the 30 days). With sudo on, root's, which is listed and used only while sudo is on.
- **Other disks:** items are moved, never copied, so each disk has its own bin. Where your account may not have one, it says so and offers to delete for good.
- The folders Delete never takes (7.9.115) are never moved to the bin either.
- Deleting from the Space window is still for good, because its purpose is to free space.
- Moving to the bin, putting back and emptying are in the audit log.
- New modules: recyclebin.py and binstore.py (run by the server's own python3, which the panel already needs, so there are no new packages). New routes: `GET /api/fs/bin` and `POST /api/fs/bin/put`, `/restore` and `/purge`. New test: tests/test_fs_bin.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).

---

## v7.9.122: Git in the File manager (2026-12-30)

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

---

## v7.9.121: A new server name shows at once (2026-12-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.121_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## A new server name shows at once

After **Change hostname** on the Date & time page, the server had its new name, but the panel went on showing the old one after a page reload, until the panel was restarted.

- **Why:** the panel's service had `ProtectHostname=yes`, which gives it its own copy of the server's name, taken when it starts. Every page, email and alert used that copy, and so did the sudo helpers the panel starts.
- **Fixed:** the setting is gone, so the new name shows everywhere at once. The panel's account has no right to change the name itself; only its rename helper does, through sudo. The rest of the service's hardening stays. Servers with systemd older than 254 already ran without the setting.
- **Renaming twice in a row** now keeps `/etc/hosts` right. Before, the second rename left the first new name there, and sudo could say "unable to resolve host".
- **Self-check:** says so if the panel still has its own copy of the name (for example from a change of your own to the service).
- Updating restarts the panel, which is all this needs.
- New test: tests/test_rename_shows.py.

---

## v7.9.120: Versions of every file (2026-12-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.120_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Versions of every file

Before, only system files saved with sudo kept their earlier versions (7.9.112 and 7.9.113). Now every file saved in the File manager's editor does.

- **Every save keeps the old version:**
  - **without sudo:** in your account's own `~/.local/share/adminpanel-versions`, a folder only your account can read (0700). You can list, compare and restore them yourself, and other accounts can't see them;
  - **with sudo:** in `/var/backups/adminpanel-edits` as before, root's only.
  The last 10 versions of each file are kept in each place.
- **History** (in the editor) and the new **Versions…** (right-click a file) list them newest first. Versions saved with sudo are marked, and are shown only while sudo is on.
- **Compare with:** a version can be compared with the file now, or with another kept version.
- **Restore this version** saves it back as an ordinary save, so it is checked like any save (for config files) and the version it replaces is kept too.
- A kept version is never itself kept again.
- Messages from checks no longer start with sudo's own `[sudo] password for …:` prompt.
- New test: tests/test_fs_versions.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1). `GET /api/fs/history/diff` takes `against` (another version). Version ids now start with `p` (yours) or `s` (with sudo).

---

## v7.9.119: Compress and extract (2026-12-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.119_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Compress and extract

The File manager can now make and open archives.

- **Compress…** (toolbar or right-click) makes a `.zip` or `.tar.gz` of the selected files and folders, in the same folder. It never writes over an existing file. A `.zip` opens anywhere but can't hold links, so those are left out and the message says how many. A `.tar.gz` keeps links and permissions.
- **Extract…** (for `.zip`, `.tar`, `.tar.gz`, `.tgz`, `.tar.xz` and `.tar.bz2`) first shows what is inside: how many files and folders, how big once extracted, and the names at the top. It then always extracts **into a new folder** next to the archive, named after it by default, so nothing is ever written over.
- **Refused, and said so before anything is written:**
  - entries that would land outside that folder (`../` or absolute names);
  - device files;
  - links pointing out of the folder;
  - more than 200,000 entries;
  - an archive that would not fit in the free space;
  - a file that is not a zip or tar.
  Set-user-id bits are dropped.
- **How it runs:** on the server, by its own python3, as the account, or as root with sudo. The files belong to whoever extracted them. No zip or unzip program is needed.
- Every compress and extract is in the audit log.
- New module: archiver.py, packaged in the .deb (it needs only python3, which the panel already needs). New routes: `GET /api/fs/archive`, `POST /api/fs/extract` and `POST /api/fs/compress`. New test: tests/test_fs_archive.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).

---

## v7.9.118: Search inside files (2026-12-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.118_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Search inside files

Find (7.9.114) can now look for text inside files.

- **Containing** searches the contents of the files below the folder. It looks for the text exactly as typed, so characters such as `.`, `*`, `$` and quotes are just characters, not a pattern. It ignores upper and lower case unless **Match case** is ticked.
- **Results** are grouped by file: its name and folder, then its matching lines with their line numbers and the text found highlighted. At most 5 lines per file and 500 files are shown.
- **Open** (or clicking a line) opens the file in the editor at that line.
- It combines with the other filters (name, size, when changed, hidden, other disks).
- It searches files only, skipping binary files and files over 10 MB, and the message says so. Like Find, it stops after a minute. Folders the account may not read are counted; turn on sudo to search them too.
- The audit log records each search, but only the length of the text searched for, never the text itself.
- The editor can now go to a given line for other features too (`goLine`). New test: tests/test_fs_grep.py, with the real find, xargs and grep (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).

---

## v7.9.117: Ways to free space (2026-12-29)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.117_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Ways to free space

The File manager's **Space…** dialog (7.9.115) now starts with **Ways to free space**: what can be cleaned safely, with how much each would free, biggest first. Only those worth 1 MB or more are shown.

- **Each one uses the panel's own tool for it**, the same careful way as on its page:
  - **Package cache:** downloaded packages already installed (Free up space's *Empty the package cache*).
  - **Packages nothing needs:** usually old kernels. The running kernel and the newest stay.
  - **System journal:** keep the last two weeks (the Journal page's vacuum).
  - **Update kit folders, crash reports and old snap versions** (Free up space).
  - **Unused Docker images and build cache:** **Open** goes to the Docker clean-up page, because choosing what goes is done there.
- **New: old rotated logs in /var/log.** These are the copies logrotate already set aside (`.gz`, `.xz`, `.bz2`, `.zst`, `syslog.1`, `.old`). The logs being written are never touched. Measuring works as the account; removing needs sudo, and the dialog says so.
- Every button asks first, and the list and the folder sizes are measured again afterwards. Docker can take a while to measure, so it is added when it comes, without holding up the rest.
- Every clean-up is in the audit log, as on its own page.
- New routes: `GET /api/fs/rotated` and `POST /api/fs/rotated/clean`. New test: tests/test_fs_rotated.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).

---

## v7.9.116: Reload after a safe save (2026-12-29)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.116_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Reload after a safe save

A checked save (7.9.112) of a service's settings now offers to make the service use them, without leaving the editor.

- **Reload nginx now** (or Apache, or SSH) appears after a checked save with sudo on. It runs the check once more (a file saved with Save anyway is not reloaded while its check fails), then `systemctl reload`. It never restarts, so connections stay. Then it watches the service for a few seconds.
- **It says how it went:**
  - reloaded and running with the new settings;
  - the reload failed but the service is still running with its old settings;
  - the service is not running after the reload.
  When it did not go well, it shows the service's own last log lines (for example nginx's `cannot load certificate ...`).
- **SSH:** where SSH starts for each new connection (ssh.socket, as on newer Ubuntu), it says new connections already use the new settings. Fedora's `sshd.service` is found too.
- **fstab:** **Tell systemd (daemon-reload)** makes systemd read the new mounts. Nothing is mounted or unmounted.
- A service that is not running is not reloaded; start it on the Services page. Every reload is in the audit log.
- New route: `POST /api/fs/reload`. New test: tests/test_fs_reload.py. It uses the real nginx -t and sudo, with stand-ins for systemctl and journalctl, and runs only as root with ADMINPANEL_SUDO_TEST=1.

---

## v7.9.115: What is using space (2026-12-29)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.115_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## What is using space

The File manager can now show what is filling a disk.

- **Space…** beside Find shows the current folder's contents, files and folders and hidden ones, biggest first. Each has a bar, its size and its share of the folder.
- **The disk:** above the list, a bar shows the disk the folder is on (used, size and free). It turns red at 90%.
- **Drill down:** click a folder's name to see inside it, and the path at the top to go back up.
- **From a row:** **Show** goes to it in the file list, **Find…** searches in that folder (7.9.114), and **Delete** deletes it for good, after saying how much it frees.
- **Like Find:** it stays on the folder's own disk unless **Other disks too** is ticked, never follows links, and stops after two minutes (then it shows what it measured so far and says so). Folders the account may not read are counted; turn on sudo to measure them.
- **Delete never takes a folder the server needs, even with sudo.** That means the system folders themselves (`/etc`, `/usr`, `/var/lib` and the like) and any folder right inside `/`, `/etc`, `/usr`, `/var`, `/var/lib`, `/boot` and similar (for example `/etc/ssh`, `/var/cache` or `/var/lib/dpkg`). Their contents, and files there, can still be deleted. The same rule now applies to Delete in the file list.
- Every measurement is in the audit log.
- New route: `GET /api/fs/usage`. New test: tests/test_fs_usage.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).

---

## v7.9.114: Find files in the File manager (2026-12-29)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.114_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Find files

The File manager can now search below a folder, not just filter the one you are in.

- **Find…** beside the filter box (or Ctrl+Shift+F) searches below the current folder:
  - **by name:** a part of it (`log`), or a pattern (`*.conf`), in any case;
  - **by kind:** files, folders, or both;
  - **by size:** empty, under 100 KB, over 1 MB, 100 MB or 1 GB;
  - **by when it changed:** in the last day, 7 days or 30 days, or not for 30 days or a year.
- **Results** show the name, folder, size, date and owner. **Show** goes to the item's folder and selects it, and **Open**, **Download** and **Properties** do what they do in the list. Double-click opens it.
- **Careful by default:**
  - it stays on the folder's own disk unless **Other disks too** is ticked, and never looks in `/proc`, `/sys`, `/dev` or `/run`;
  - it skips hidden files and folders unless **Hidden too** is ticked;
  - it never follows links, so a link that loops is fine;
  - it stops after a minute and shows the first 1,000 matches, and says when either happens.
- **What it can't see:** folders the account may not read are counted ("14 folders could not be read"). Turn on sudo to look in them too.
- Names with spaces, tabs, line breaks or other alphabets come back whole. Every search is in the audit log.
- New route: `POST /api/fs/find`. New test: tests/test_fs_find.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).

---

## v7.9.113: Earlier versions of a system file (2026-12-29)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.113_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Earlier versions of a system file

7.9.112 keeps a copy of a system file's old version each time it is saved with sudo. The editor can now show those copies and put one back.

- **History** in the editor (for a system file, with sudo on) lists the kept versions, newest first, with their date and size. They are the last 10 saves with sudo, kept in `/var/backups/adminpanel-edits`.
- **Side by side:** picking a version compares it with the file as it is now. Changed lines are red on the left (that version) and green on the right (now), with line numbers and three lines of context around each change, and a count of the lines that differ.
- **Restore this version** puts it in the editor and saves it, after asking. That is an ordinary save: it is checked like any other (visudo, sshd -t, nginx -t and the rest), and the version it replaces is kept too, so a restore can itself be undone.
- Reading a kept version is in the audit log. Without sudo, History says to turn sudo on, because the copies are root's only.
- New routes: `GET /api/fs/history`, `/api/fs/history/diff` and `/api/fs/history/copy`. New test: tests/test_fs_history.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).

---

## v7.9.112: Editing as root, safely (2026-12-28)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.112_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Editing as root, safely

With sudo on (7.9.110), the File manager's editor now protects the files a mistake in which can lock you out or stop a service.

- **A copy of the old version first:** saving a file that is not your own account's (a system file) first copies the old version to `/var/backups/adminpanel-edits`. The folder is root's only, the last 10 copies of each file are kept, and they sit outside the config folders so that nginx's `sites-enabled/*` or cron never load a copy. The editor says where the copy went.
- **Checked before it counts:**
  - `/etc/sudoers` and `/etc/sudoers.d/*` with `visudo -c`, `/etc/ssh/sshd_config` with `sshd -t`, and `/etc/fstab` with `findmnt --verify`: the new text is checked as a file of its own before it replaces the old one. A broken one is not saved, and the file stays as it was.
  - nginx (`/etc/nginx/`), Apache (`/etc/apache2/`, `/etc/httpd/`) and `sshd_config.d`: the program checks its whole configuration with the new text in place. If that fails, the old text is put back at once. The service is not reloaded, so it never sees a broken file.
- **What you see:** opening such a file says how it will be checked and that a copy is kept. A failed check shows the checker's own words (for example `invalid number of arguments in "index" directive ... :5`) with **Back to the text** and **Save anyway**.
- **Save anyway** saves without the check, after asking, and the audit log records it. It is never offered for sudoers, because a mistake there can take away sudo.
- **Fair to files that were already broken:** if the check already failed before your change, it does not stop the save, and the editor says so. For fstab, only new errors stop it.
- A checker that is not installed is skipped, and the editor says so.
- Without sudo, saving works as before.
- New test: tests/test_fs_safe_edit.py. It runs the real visudo, nginx -t, sshd -t and findmnt --verify, only as root with ADMINPANEL_SUDO_TEST=1.

---

## v7.9.111: Owner, group and permissions in the File manager (2026-12-28)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.111_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Owner, group and permissions in the File manager

A file's or folder's **Properties** now changes its owner and group as well as its permissions, for one item or for a folder and everything in it.

- **Owner and group:** type or pick from this server's users and groups (people and root first). **Change owner** runs `chown`, or `chgrp` when only the group changes. Giving a file to another account needs sudo (7.9.110). Without sudo you can still change the group to one of your own groups, and the page says so.
- **And everything inside** (folders): before anything changes, it shows how many files, folders and links are inside and who owns them now (for example "1,245 items. Now: 1,190 kofas:kofas, 55 root:root"), then asks. Links are changed themselves, never what they point to.
- **Permissions for everything inside:** folders get one mode and files another (for example 755 and 644), so files don't become executable. Links are left alone.
- **Refused:** the whole content of a system folder (`/`, `/etc`, `/usr`, `/var`, `/home` and the like), because that would break the server. A folder inside one is fine. The owner of `/` itself is not changed here either.
- **Audit log:** every change, with "(sudo)" when sudo did it.
- New routes: `GET /api/fs/owners`, `GET /api/fs/ownership`, `POST /api/fs/chown`; `POST /api/fs/chmod` takes `recursive` and `file_mode`. New test: tests/test_fs_ownership.py (its real SSH and sudo part runs only as root with ADMINPANEL_SUDO_TEST=1).

---

## v7.9.110: sudo in the File manager (2026-12-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.110_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## sudo in the File manager

The File manager can now open and change files that need root, such as configuration in `/etc` or files in `/root`. You stay connected as your own account and turn on **sudo**.

- **Use sudo…** beside the account asks for the account's own password, which sudo checks on the server. An account allowed sudo without a password can leave it empty. An account that may not use sudo is told so, and the panel gives it nothing more.
- **How it works:** with sudo on, the file manager's SFTP sessions and its copy, move and delete commands run through `sudo` on the server. The account's own sudo rules decide what is allowed, and the panel itself never runs anything as root for this.
- **For 30 minutes at most.** An orange **sudo** badge shows the minutes left, and a bar reminds you that you are working as root and that new files and folders belong to root. **Stop sudo** turns it off sooner.
- **The password:** kept only in the panel's memory, for that one connection. It is never written to disk, a log or a command line: it goes to sudo on its standard input. Stopping sudo, disconnecting, signing out or the connection going idle forgets it. If the password changes or the account loses sudo, sudo turns itself off and says so.
- **Wrong passwords count** like wrong sign-in passwords (tries left, then a wait).
- **Audit log:** every file action done with sudo names the account as "kofas (sudo)", and turning sudo on or off is logged too.
- **Packages:** the .deb now names `openssh-sftp-server` itself (it came with openssh-server before). The self-check says whether sudo can be used in the File manager.
- Administrators only, like the File manager itself. The root account still can't sign in here.
- The File manager's dialogs (the editor, Properties, sudo) now have a solid background in the Liquid themes.
- New test: tests/test_fs_sudo.py. It runs against a real SSH server and the real sudo, but only as root with ADMINPANEL_SUDO_TEST=1, because it adds throwaway accounts.

---

## v7.9.109: Update all on the Installed tab (2026-12-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.109_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Update all on the Installed tab

The app store's Installed tab can now update every app that has an update in one go. It is the automatic update's Update all (the one the phone has had since 7.9.33), with the newer fix versions of 7.9.107 added.

- **Update all…** shows when any app has an update. It first lists what each app will get, and what is left out and why, then asks.
- **What each app gets:**
  - a newer build of its own tag (for example `latest`) is updated as the automatic update does it. The new container is watched for the Automatic updates wait (90 seconds unless changed). If it does not stay up, the old one is put back and that update is held.
  - a stack with a newer image is updated as a stack.
  - a newer **fix** version (1.29.3 to 1.29.4) is changed to, as Change version does.
- **Left out, with why:** what the automatic update leaves out (a stopped container, one in the middle of its scheduled run, an update held after a rollback); an app whose only newer version is a minor or major one, since that can change how it works (use Change version on its page, after reading its notes); and a stack's container with only a newer version (change it in the stack's file).
- **One at a time, never beside another update:** it shares the automatic update's lock, so it never runs at the same time as the daily automatic update or the phone's Update all. A failed app does not stop the others, and the result says which ones failed and why. It shows in the automatic update's progress and history on the Containers page, and the maintenance window (when switched on) covers it.
- **Followed live** like any other container job, and picked up again if you leave the page.
- **Who:** administrators on the web; on the phone, a full phone of an account allowed templates and Recreate (app 0.76.25, **Update all** on the App store's Installed tab).
- The panel now never drops a running container job from its list of recent jobs.
- New module: updateall.py. New phone routes: `GET` and `POST /api/mobile/v1/templates/update-all` and `GET /api/mobile/v1/templates/update-all/{job}` (feature `store_update_all`, contract section 59). New test: tests/test_update_all.py.

---

## v7.9.108: Installed apps in the app store (2026-12-26)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.108_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Installed apps in the app store

The app store showed what you could install but not what you already had. It now has an **Installed** tab.

- **Every container, as the store shows it:** each one is matched to the store by its image, so apps installed before this version are shown too. A panel template or a LinuxServer.io app shows its title and what it is; any other Docker Hub image shows its name; an image from another registry shows as it is.
- **On each card:** Running, Stopped or Unhealthy; **Open** buttons for its web ports; **New version** when a newer version is known, or a note when its tag has a newer build; and **Manage**, which opens the container's page (logs, settings, Recreate, Change version, Remove).
- **Grouped:** apps first, then each stack's containers. The sidebar filters by Running, Stopped, With an update, and where each came from (panel templates, LinuxServer.io, Docker Hub, other images). The search box searches what is installed.
- **Nothing is downloaded and Docker Hub is not asked:** newer versions show here once the Containers page has looked for them (kept for six hours).
- **Who:** administrators on the web; on the phone, a full phone of an account allowed templates (app 0.76.24, its App store's new **Installed** tab).
- New module: storeinstalled.py. New phone route: `GET /api/mobile/v1/templates/installed` (feature `store_installed`, contract section 58). New test: tests/test_store_installed.py.

---

## v7.9.107: Newer versions of a container image (2026-12-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.107_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Newer versions of a container's image

Since 6.80.0 the panel says when a container's own tag has a newer build (Update available, then Recreate). It could not see newer *versions*: a container on nginx:1.29.3 was never told that 1.29.4 was out. Now it is.

- **Containers page:** a container whose image has a newer version shows **New version 1.29.4**. Clicking it lists the newest **fix** (1.29.4, the same version), **newer minor version** (1.30.0) and **new major version** (2.0.1), each with its date and a **Change to** button.
- **Change version** makes the container again on that version with the same settings (ports, folders, variables, limits...), watches it for a minute and puts the old one back if it stops, restarts or fails its health check. Its volumes and folders are kept. A major version asks you to read its release notes and have a backup first.
- **Which images:** Docker Hub's and LinuxServer.io's (lscr.io/linuxserver), with a version tag such as 1.29.3, 1.29, v2.1.0 or 1.29.3-alpine. Newer versions keep the same shape and ending: 1.29.3-alpine only moves to -alpine tags, and a release candidate (-rc1) is never offered for a plain version. LinuxServer.io build numbers (-ls123) count. Only versions built for this server's processor are offered. A container on latest is covered by Update available, as before.
- **Not changed here:** a container of a stack (change its version in the stack's file), a container service (Podman), or an image pinned to one build.
- **Who:** administrators, on the web and on a full phone (app 0.76.23). Docker Hub is asked at most once in six hours per image; Check now asks again.
- New helper command: `adminpanel-docker version ID BY TAG` (sudo rule added). New module: containerversions.py. Contract section 57. New test: tests/test_container_versions.py.

---

## v7.9.106: Remove the Not secure warning (2026-12-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.106_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Remove the "Not secure" warning

The panel makes its own certificate when it is set up, so browsers say **Not secure** until a device trusts it. This makes trusting it easy.

- **Certificates page:** a new **Remove the "Not secure" warning** card with **Download this certificate**, the names and addresses it covers, when it expires, and its SHA-256 fingerprint to check the file.
- **Steps for each device:** Windows (Chrome, Edge, Brave, with the one-line PowerShell way too), Mac, Linux (Fedora, Ubuntu, Debian, and Chrome's own list), Firefox, Android and iPhone/iPad.
- **Sign-in page:** a small "Browser says Not secure?" link to the download, so you can do it before signing in.
- **What is downloaded:** the certificate exactly as the panel sends it to browsers (read from the panel's own port), never its key. A certificate is public, so the download needs no sign-in; what it covers needs one.
- With a certificate from a real authority (Let's Encrypt), the card says browsers trust it already.
- New module: panelcert.py. New test: tests/test_panel_cert.py.

---

## v7.9.105: The app store on the phone (2026-12-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.105_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The app store on the phone

The phone app's templates (6.90.0) become an app store like the web's (7.9.102, 7.9.103), with Docker Hub beside the panel's templates and LinuxServer.io. Needs app 0.76.21.

- **Docker Hub on the phone:** the most pulled images of Docker and well-known publishers, Docker Hub's search, and each image's versions with the processors each is built for (one this server cannot run is not offered).
- **Get:** downloads the chosen version, then reads the ports and folders the image itself declares and offers them in a short form: the name, each port's number on this server and who can reach it (all addresses, this machine only, or VPN only), the folders to keep (under /srv/apps/NAME), and any variables. Start goes through the web's New container checks, and both steps are followed live.
- **Who:** administrators on a full phone, as for templates. Each download and start is in the audit log with the phone.
- For the app: contract section 56, `features.app_store`. New module: mobilehub.py. New test: tests/test_mobile_hub.py, which records the app's fixtures.

---

## v7.9.104: The server logo and name on a fresh Fedora or RHEL install (2026-12-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.104_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The server's logo and name on a fresh Fedora or RHEL install

A fresh Fedora server showed an empty space where the logo goes, and the name localhost.localdomain.

- **No logo, no empty space:** when the system has no logo file, the header shows the panel's own mark. It leads to the Date & time page.
- **Install the logo:** Date & time has a **Server name and logo** card. On Fedora, AlmaLinux, Rocky Linux, RHEL and CentOS Stream it says which package has the logo (fedora-logos and so on) with an **Install** button for an administrator; the logo shows as soon as it is installed. (A minimal or cloud install, or a dnf set not to install recommended packages, often leaves it out.) On Ubuntu and Debian the logo comes with desktop packages, so you can put your own .svg or .png in /etc/adminpanel/logos instead.
- **Name this server:** a server still called localhost or localhost.localdomain shows a **Name this server** reminder in the header for administrators, leading to the same card, where **Change hostname** renames it (and updates /etc/hosts, as it always did). The header shows the new name at once.
- **Self-check:** on the Fedora and RHEL family it notes a missing logo package, with the command to install it.
- New test: tests/test_server_identity.py.

---

## v7.9.103: Docker Hub shows images from every publisher (2026-12-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.103_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Docker Hub shows images from every publisher

The Docker Hub tab of the app store (7.9.102) opened with Docker's own images only. Now it opens like Docker Hub's front page, with images from every publisher.

- **Three sections:** Most pulled images (every publisher), Docker Official Images, and Popular apps from other publishers (Bitnami, LinuxServer.io, Grafana, Portainer, Nginx Proxy Manager, Uptime Kuma, Vaultwarden, n8n, Ollama and more). Each shows 9, with **View all** for the rest (48 at a time, Show more).
- **Sidebar:** Trusted content (all images or only Docker Official Images), Categories, and a new **Publishers** list, each with how many images it has.
- **Where they come from:** Docker Hub has no public list of its most pulled images across publishers, so the panel asks Docker and 36 well-known publishers for their most pulled images (Docker's 100, 25 of each other), all at once, and puts them together. Private, inactive and never-downloaded images are left out. Answers are kept 10 minutes; a publisher that does not answer is left out for two minutes and the page says so.
- **Search** still finds any public image on Docker Hub.
- Other publishers' cards say who made them; check before you run one.

---

## v7.9.102: An app store for containers, with Docker Hub (2026-12-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.102_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## An app store, with Docker Hub

**Find an app** on the Containers page (it was From a template) is now an app store, laid out like Docker Hub's own Explore page. It looks in three places: the panel's own templates, the LinuxServer.io catalog, and now any public image on Docker Hub.

- **Sources as tabs:** All templates, LinuxServer.io, The panel's own, Docker Hub. A sidebar on the left lists the categories, with how many apps each has.
- **App cards:** what it is (template, LinuxServer.io, stack, image), logo and name, who made it, what it does, and a **Get** button. Get fills in the New container form, as a template always did; an app with its database says **Stack**.
- **Docker Hub, before you search:** the most pulled Docker Official Images, with Docker Hub's categories (Databases & storage, Web servers...) in the sidebar. Each card shows when it was updated, its downloads and its stars.
- **Docker Hub search:** type a name and press Enter. The sidebar's **Trusted content** shows all images or only Docker Official Images. Other publishers' images say who made them.
- **An image's page:** its stars, downloads, this server's processor and how many versions; **Get latest** and **Download only**; and its **Versions** (tags), newest first, with their size and the processors each is built for. A version not built for this server's processor cannot be chosen. Back returns to the list.
- **Get** fills in the New container form with that version (as `docker.io/...`, so it works with Docker and Podman). An image from Docker Hub brings no settings, so the form offers **Download it and fill in its ports and folders**: after the download, the ports and folders the image itself declares are filled in (folders under /srv/apps/NAME).
- **Who:** only administrators can search Docker Hub, as only they can start containers. Each search is a request from this server to hub.docker.com, without an account; answers are kept 10 minutes.
- No new programs are needed. New module: dockerhub.py. New test: tests/test_docker_hub.py.

---

## v7.9.101: An alert at once when someone has the password (2026-12-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.101_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## An alert at once when someone has the password

When someone types the right password but a wrong two-step code, the code stopped them, but they have the password. Since 7.9.99 that shows in the account's failed attempts and the weekly report. Now it is also told at once.

- **On the phones:** a critical alert, "Someone has the password of <account>", with the address and the browser. Tapping it opens that account's sign-ins and failed attempts (needs app 0.76.20; an older app shows the alert's text).
- **By email and chat:** when the sign-in notices are on (Alerts page), a message on every channel. It never contains the password.
- **Not too often:** at most one alert per account and address in ten minutes.
- **Who sees it:** administrators, and the account itself. Other accounts do not, since it names an account and an address.
- **The switch:** Alerts page, Sign-in notices, "Tell me at once when the right password comes with a wrong code". On by default.
- A wrong password alone still tells nothing at once (it is in the failed attempts and the weekly report).
- New test: tests/test_signin_guess.py.

---

## v7.9.100: The panel own journal lines are for administrators (2026-12-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.100_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The panel's own journal lines are for administrators

The panel keeps a copy of its audit log in the system journal (as adminpanel-audit), and its own service's lines (adminpanel.service) name the address of every request. Together they say who signed in to the panel and from where. Since 7.9.97 that is each account's own, but the Logs page, its chart and the phone's journal still showed these lines to viewers and operators. 7.9.98's new check found it on a real server.

- **Logs page and the phone:** viewers and operators see every other entry, but not the panel's own. Their list reads three times as many entries, so hiding these still leaves about as many as asked for. An opened entry, the count chart and the Source list leave them out too.
- **Services page:** the log of adminpanel.service is for administrators.
- **Administrators** see everything, as before.
- **The check:** tests/test_role_reach.py now uses a stand-in journal holding these lines, so it finds this on any machine, not only on one whose journal already has them. New test: tests/test_journal_private.py.

No phone app update is needed.

---

## v7.9.99: Failed sign-in attempts in the history (2026-12-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.99_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Failed sign-in attempts in the history

**Panel access** now has **Failed attempts** under Recent sign-ins: each failed sign-in to the account in the last 90 days, newest first. You can see a guessing attack there before it locks anyone out.

- Each row shows when, the address, the browser, and what was wrong. Tries from the same address and browser within an hour are one row, with how many tries.
- **Right password, wrong code** (in red) means someone has the password: change it. A row that caused a lock-out says so.
- Only accounts that exist are recorded, not made-up names. At most 300 per account are kept.
- Administrators see anyone's with the account picker; others see their own.
- The weekly report's **Sign-ins** part now also counts failed attempts, and how many had the right password.
- AdminPanel Mobile 0.76.19 shows them on the phone.

## Under the hood
- `auth.login` notes whether the password was right, without checking it a second time. `signin_hooks.remember_failure()` and `failed()`. The answers of `GET /api/signinnotice/known` and `GET /api/mobile/v1/signins/known` gain `failed` (contract section 54, feature `signin_failed`).
- New test `tests/test_signin_failed.py`, which also records the answer the app's test uses.

---

## v7.9.98: A check of what other accounts can reach (2026-12-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.98_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## A check of what other accounts can reach

7.9.97 found that any account could sign out an administrator. This release checks the whole panel for the same kind of hole. Nothing else was found, and there is no change to how the panel works. What was checked:

- **What other accounts can read.** With a mail password, chat tokens, an administrator's two-step secret and recovery codes, a phone and a session in place, a viewer and an operator called every readable route: 192 answered. None held a secret, another account's session, a phone's token, or an administrator's sign-in address.
- **What a viewer can change (77 routes).** Each was read. They keep to the person's own account (password, two-step, sessions, phones, known sign-ins, tours), or ask for a capability. Two are read-only lookups that every role may use.
- **Every change from the phone.** Each one asks for a capability, except five that only touch the asking phone or account: its notification settings, its device, what it has read, and its certificate proof.

All of this is now a test that runs on every release check. It fails when a new route gives away a secret, when a viewer can reach a change no one has looked at, or when a phone change does not ask for a capability. Putting back the bug fixed in 7.9.97 makes it fail.

## Under the hood
- New test `tests/test_role_reach.py`.

---

## v7.9.97: Security fix for sessions, and End it in the sign-in history (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.97_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Security fix: other accounts' sessions

Until now, any account, even a viewer, could see every account's sessions on the Security page (address and browser), and could sign out an administrator. **Sign out everywhere else** also signed out every other account. Now:

- An administrator still sees and can end every account's sessions. Their **Sign out everywhere else** still covers every account.
- Everyone else sees and ends only their own sessions, and sees only their own sign-in activity there.
- The audit row of **Sign out everywhere else** now says whether it covered every account or just their own.

## End a session from the recent sign-ins

**Recent sign-ins** (Panel access) now has **End it** on each sign-in that is still signed in. That browser is signed out at once. Anyone can do it for their own account, and administrators can do it for the account they picked. It is refused for the session you are using (use Log out), and for a session that is not that account's. AdminPanel Mobile 0.76.18 has it too.

## Under the hood
- `security.is_admin()`. `GET /api/security/status` now lists every session for administrators only, and gains `all_accounts`. `revoke` and `revoke-others` keep to the account for others.
- `signin_hooks.end_session()` ends only a session in that account's history. `recent` gives an active row its `id`. `POST /api/signinnotice/known/end {id, account?}` and `POST /api/mobile/v1/signins/end` (Idempotency-Key; contract section 54, feature `signin_end_session`) are both recorded as `session_revoked`.
- New tests `tests/test_session_scope.py` and `tests/test_signin_end.py`. The latter also records the answer the app's test uses.

---

## v7.9.96: Choose the weekly report parts (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.96_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Choose the weekly report's parts

**Alerts, Weekly report** now has a tick box for each part. Choose any of them; all seven are on to start with, also for settings saved before this version:

- **Disk**, **Services by memory**, **Alerts**, **Backups** and **Restart**, as in 7.9.93.
- **Updates** (new): how many are waiting, how many are security fixes and which, and whether the package list is old.
- **Sign-ins** (new): the last 7 days' sign-ins per account, and how many were from a new address or browser or used a recovery code. It gives account names and counts only, never addresses, since the report may go to a chat.

**Show what it would say** previews the boxes as ticked, before you save. AdminPanel Mobile 0.76.17 has the same choice, for administrators on a full phone.

## Under the hood
- `weeklyreport.PARTS`, `settle()` and `compose(parts=)`. The settings gain `parts`, and the answers gain `part_names`. `GET /api/weeklyreport/preview?parts=` previews a choice. An unknown part is a 422. The phone's `PUT /api/mobile/v1/weeklyreport` takes `parts` too (contract section 55, feature `weekly_report_parts`). The audit row lists the parts.
- New test `tests/test_weekly_report_parts.py`, which also records the answer the app's test uses.

---

## v7.9.95: Sign-in history per account (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.95_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Sign-in history per account

The panel now keeps each account's sign-ins for 90 days (at most 200 per account). **Panel access**, under the known addresses and browsers, has **Recent sign-ins**: each sign-in, newest first.

- Each shows when, the address, the browser, and what was new about it (new address, new browser, a recovery code, or the very first sign-in). Unusual ones are in the warning color.
- It also says whether that session is **still signed in**, **ended**, or is **this one**.
- Administrators see anyone's history with the account picker from 7.9.92. Others see only their own.
- AdminPanel Mobile 0.76.16 shows the last 30 on the phone.
- The history starts with this version, so earlier sign-ins are not in it.

## Under the hood
- `signin_hooks.remember()` runs on each sign-in. `recent()` adds each session's state from the live session list. The answers of `GET /api/signinnotice/known` and `GET /api/mobile/v1/signins/known` gain `recent` (contract section 54, feature `signin_history`).
- New test `tests/test_signin_history.py`, which also records the answer the app's test uses.

---

## v7.9.94: The weekly report on the phone (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.94_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The weekly report on the phone

AdminPanel Mobile 0.76.15 adds **More, Weekly report**. It shows the report's settings, its channels, when it was last sent, and what it would say now. Administrators on a full phone can also switch it on, choose the day and hour, and send it now, as on the Alerts page.

## Under the hood
- New `mobileweekly.py` (in MODULES): `GET /api/mobile/v1/weeklyreport`, `PUT /api/mobile/v1/weeklyreport` and `POST /api/mobile/v1/weeklyreport/send`, the last two with an Idempotency-Key (contract section 55). Capability `weekly_report_manage` (administrators on a full phone), feature `weekly_report`. Changes are recorded in the audit log as on the web, with the phone.
- New test `tests/test_weekly_report_v1.py`, which also records the answers the app's test uses.

---

## v7.9.93: The weekly report (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.93_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The weekly report

One message a week on the alert channels you already use (email, Telegram, WhatsApp, ntfy). It covers what moves too slowly for an alert:

- **Disk:** how full it is, and when it would be full at last week's rate.
- **Services by memory:** the five biggest, each with its share, and any that keep growing like a leak.
- **Alerts:** how many are open, and which. Muted ones are left out.
- **Backups:** when the last one ran, and whether it succeeded.
- **Restart:** whether one is waiting, and for what.

It is off until an administrator switches it on under **Alerts, Weekly report**, choosing the day and hour (server time; Monday 08:00 to start with). It is never sent twice within 6 days. **Send now** sends it at once, and **Show what it would say** previews it. Every role can read the settings and the preview; only administrators can change or send. A part that can't be read says so, and the rest still goes. Nothing secret goes in it.

## Under the hood
- New `weeklyreport.py` (in MODULES), started with the panel. It checks every 10 minutes whether the report is due. `GET`/`PUT /api/weeklyreport`, `GET /api/weeklyreport/preview` and `POST /api/weeklyreport/send` (administrators change and send; `ADMIN_WRITE`). Recorded in the audit log as `weekly_report_settings` and `weekly_report_sent`.
- New test `tests/test_weekly_report.py`.

---

## v7.9.92: Administrators manage others known sign-ins (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.92_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Administrators manage others' known sign-ins

7.9.89 let each account see and forget the addresses and browsers it has signed in from. Now an administrator can do it for anyone, for example after a person lost a laptop:

- **Panel access, Where I have signed in from** has an **Account** picker for administrators. Choose a person to see their lists, with first and last seen, and **Forget** one for them. The next sign-in from it gets a notice again, and nothing is signed out.
- AdminPanel Mobile 0.76.14 does the same for administrators on a full phone.
- Others still see only their own account. A look-only phone, even an administrator's, also sees only its own.
- The audit log row (`signin_known_forgotten`) now names the account as well as who did it.

## Under the hood
- `?account=` on `GET /api/signinnotice/known` and `GET /api/mobile/v1/signins/known`, and `account` in the body of both `forget` calls. Administrators' answers carry `accounts`, the names of every account. Others get 403, and an unknown account is 404 (contract section 54, capability `signin_known_any`).
- New test `tests/test_signin_known_any.py`, which also records the answer the app's test uses.

---

## v7.9.91: The disk forecast on the phone Home and widget (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.91_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The disk forecast on the phone's Home and widget

The phone's summary now also says when the main disk would be full at last week's rate (7.9.90). With it, AdminPanel Mobile 0.76.12 shows "full in ~12 days" under its Home disk gauge, and on the home-screen widget, once that is within a month.

## Under the hood
- `GET /api/mobile/summary` gains `disk_forecast: {state, days_left, full_at}`, from `diskforecast.brief()`. It is worked out at most every 10 minutes, since the summary is asked for every few seconds. It is null when it cannot be told, and a failure never affects the rest of the summary (contract section 21).
- `tests/test_disk_forecast.py` covers it, and records the summary the app's test uses.

---

## v7.9.90: When the disk would be full (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.90_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## When the disk would be full

7.9.81 raises an alert when the main disk would be full within 3 days. Now **Free up space** shows the trend every day, well before that, under **Where it is heading**:

- "At the rate of the last week (about 2.5 GB a day), the disk would be full in about 43 days." It is shown in the warning color within two weeks.
- "Not filling up", "The disk is emptying", or "Too early to tell" when there are fewer than 12 hours of readings.
- A small chart of the last week, with a dashed line at full.
- AdminPanel Mobile 0.76.11 shows the same at the top of its Free up space screen, with the date it would be full.

The rate is a straight line through the last 7 days of readings, as the alert uses, but without its minimum rise, so any steady rise counts. A rate that would take more than a year counts as not filling up.

## Under the hood
- New `diskforecast.py` (in MODULES). `GET /api/freespace/forecast` and `GET /api/mobile/v1/freespace/forecast` both return `{percent, total, per_day, days_left, full_at, state, text, span, points}` (contract section 21, feature `freespace_forecast`). Every role and every phone can read it.
- New test `tests/test_disk_forecast.py`, which also records the answers the app's test uses.

---

## v7.9.89: Known sign-in places and browsers (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.89_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Known sign-in places and browsers

The panel remembers the addresses and browsers each account signs in from. A sign-in from one it doesn't know gets a notice, and paired phones get **Not me**. Until now you could only forget all of them at once, and only an administrator could. Now:

- **Panel access** has **Where I have signed in from**. It lists your account's addresses and browsers (such as "Firefox on Windows"), each with when it was first and last seen, and marks the one you are using now.
- **Forget** one you no longer use, such as a lost laptop or an old office. The next sign-in from it gets a notice again. Nothing is signed out.
- Every role can do this for their own account, because it only makes the notices more watchful. The notice settings stay for administrators.
- AdminPanel Mobile 0.76.6 has it too: **More, Safety, Where I signed in from**.
- Lists from before this version keep working. They gain a "last seen" time from the next sign-in.

## Under the hood
- `signin_hooks`: entries are now `[value, first, last]`, written by `_learn()`. Also `known_list()` and `forget_one()`.
- `GET /api/signinnotice/known` and `POST /api/signinnotice/known/forget {kind, value}`, both open to every role for their own account (roles `ANY_ROLE`).
- Phone: `GET /api/mobile/v1/signins/known` and `POST /api/mobile/v1/signins/known/forget` (contract section 54, feature `signin_known`). Recorded in the audit log as `signin_known_forgotten`.
- New test `tests/test_signin_known.py`, which also records the answers the app's test uses.

---

## v7.9.88: Service memory on the Services page (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.88_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Service memory on the Services page

7.9.87 started reading each system service's own memory every 10 minutes for its alerts. Now those readings show on the Services page too:

- **Services** (System) has a **Memory** column: the size, the share of the memory, and "growing" when it rises like a leak. It is in the warning color at a quarter of the memory or more, or when growing. Click the column heading to list the biggest first. Only services of 32 MB or more are listed.
- A service's page has **Memory, last 24 hours**: what it holds now, the rise when it is growing, and a small chart. A gap in the line means the service or the panel was stopped. **Restart** is at the top of the page.
- The Details table's memory figure is now labelled **Memory, with file cache**, since systemd counts the files it caches for the service.
- AdminPanel Mobile 0.76.5 shows the same thing on the phone's Services screen, with **Biggest memory first** and the chart in each service's sheet.

## Under the hood
- `GET /api/units/memory` returns `{total, every, services: [{unit, bytes, share, growing}]}`, biggest first. `GET /api/units/memory/history?name=` returns `{unit, total, every, points, growing, first, last}` for the last 24 hours. Both are readable by every role and by phones. Phones are told by the feature `service_memory`.
- `servicemem.history()`. New test `tests/test_service_memory_view.py`, which also records the answers the app's test uses.

---

## v7.9.87: A service using too much memory (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.87_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## A service using too much memory

On one RHEL 10 server, polkitd grew to 6 GB (82% of the memory) over 11 days before anyone noticed. The old "memory is 90% used" alert comes late and doesn't say which program is to blame. Now the panel looks at each system service on its own, every 10 minutes:

- **Big:** a service holds a quarter of the memory or more, and at least 512 MB. That is a warning; half or more is critical. Example: "polkit.service uses 6.1 GB of memory (76%)".
- **Growing:** over the last 24 hours (at least 12 hours of readings), it rose by 256 MB or more, at least doubled, and rose in most readings, as a leak does. That is a warning, with when it would fill the memory at that rate. Example: "leaky.service keeps growing: 120 MB to 1.0 GB in 24 hours".

The alerts are on the **Alerts** page, and **Open** goes to the service, where **Restart** usually frees the memory at once. **Mute** works by service name, as it does for failed services. The phone gets them too (AdminPanel Mobile 0.76.4): the alert opens that service, and a calm "back to a normal size" follows when it clears.

The panel measures each service's own memory from its control group (cgroup v2 `memory.stat`, `anon`). That leaves out the file cache, so a busy file server is not flagged. Without cgroup v2 it adds up the service's processes instead. Containers have their own alerts and user sessions are left out. Readings are kept for 36 hours in `data/service-memory.json`, and a service that stops is forgotten.

## Under the hood
- New `servicemem.py` (in MODULES), started with the panel. `alerts.service_memory_alerts`. `mobileevents.classify` adds `service_memory_high`, and `service_memory_normal` when it clears (contract, events).
- New test `tests/test_service_memory.py`, which also records the events the app's test uses.

---

## v7.9.86: Fix: the release check temporary folders (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.86_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Fix: the release check's temporary folders

7.9.85 gave each test its own temporary folder, but the tests that run side by side were not told where the release check keeps its files. Run as a normal user, every one of them printed `mktemp: Permission denied ... "/run.XXXXXX"` and fell back to /tmp. `test_release_parallel.py` caught it as a failure.

- The folder is now made inside the release check's own test folder, which every test run is given. If it cannot be made, the test runs as before, without a message.
- `tests/test_release_parallel.py` checks where the folder is, and that mktemp says nothing. It passes as a normal user as well as root.

---

## v7.9.85: The firewall is read less often (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.85_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The firewall is read far less often (polkitd memory)

On Fedora, RHEL, AlmaLinux and Rocky, the panel reads the firewall through firewalld. Each reading is many `firewall-cmd` runs, and firewalld asks polkit for permission on each one. polkitd's memory grows a little with every question. On one RHEL 10 server it reached 6 GB (82% of the memory) after 11 days, with about 3 questions a second. The Quick VPN page (every 10 seconds while open), the VPN alerts (every minute) and the Blocked addresses page each read it.

- A firewall reading is now reused for up to 2 minutes and shared by everyone asking at the same moment. A reading that failed is never kept.
- Anything that changes the firewall forgets the readings at once, so the next look is fresh. That covers a rule added or removed, an address blocked or unblocked, VPN-only, network settings applied, VPN ports, and moving the panel's port.
- The **Firewall** page still reads afresh each time it opens. Live connections (stale connections) are always read afresh.
- The firewall helper reads the rules once per run instead of up to four times.

**If polkitd has grown already:** `sudo systemctl restart polkit` frees the memory at once. It is safe and touches neither the panel nor SSH.

## The release check cleans up after its tests

Tests leave temporary files behind. Over many release checks they filled /tmp until every test failed with "Disk quota exceeded" (on newer systems /tmp is a memory disk with a limit for each user).

- Each test now gets a temporary folder of its own, removed as soon as it ends.
- Before the tests, the release check makes sure there is room: it writes a 300 MB file. If it cannot, it gives one clear FAIL instead of a hundred failed tests, with the command that clears what earlier runs left: `find /tmp -maxdepth 1 -user $USER -name 'tmp*' -mmin +60 -exec rm -rf {} +`
- More than 20 such leftover folders give a WARN with the same command.

## Under the hood
- `firewall.run` reuses the readings `status`, `added`, `blocks` and `vpnonly-status` for `READ_FOR` (120 s). `firewall.forget()` is called after any other firewall command, and by `network.run` (apply, confirm, revert), `vpnports.run` (add, remove) and `panelport.helper`. Blocked addresses reads through `firewall.run`.
- `adminpanel-ufw`: `fw_rules()` is kept for the run and dropped by `fw_change()`.
- New test `tests/test_firewall_reads.py`; `tests/test_firewalld.py` counts the firewall-cmd runs of one reading.
- `tools/release-check.sh`: `run_one` gives each test its own `TMPDIR`; `tmp_room` checks for room first. `tests/test_release_parallel.py` covers both.

---

## v7.9.84: Who still uses the old port (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.84_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Who still uses the old port

After the panel moves to another port, the old port keeps answering for 14 days. Now the panel notes what still comes in on it, so you can see what would be cut off before you close it.

- **Panel access, The panel's port** has a new list, **Still using the old port**. It shows each phone (by its name), each browser (such as "Firefox on Windows") with whose it is, and each other AdminPanel server whose Fleet entry or Quick VPN link still has the old port. For each one it shows the address it came from (marked VPN for the Quick VPN's networks), when it was last seen and how many times.
- **Close the old port now** says how many of them used it in the last 24 hours before it asks.
- AdminPanel Mobile 0.76.3 shows the same list in **More, Connection**.
- Only administrators see the list, because it shows addresses and other people's names.
- The list is forgotten when the old port closes (by hand or after the 14 days) or when the panel moves again. At most 50 entries are kept, in `data/panelport-old-users.json`, readable by the panel only.

## Under the hood
- `panelport.note()` is called by the roles middleware for every `/api/` request. It does nothing unless the request came in on the old port (nginx's X-Panel-Port header). The old port is looked up at most every 10 seconds, and the file is written at most every 30 seconds.
- `GET /api/panelport` and `GET /api/mobile/v1/panelport` gain `old_users` for administrators (contract section 53).
- New test `tests/test_panel_port_users.py`.

---

## v7.9.83: The panel port on the phone (2026-12-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.83_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The panel's port on the phone

AdminPanel Mobile 0.76.2 shows the panel's port in **Connection** (More), as the web's Panel access page does: the port the panel listens on and, after a move, the old port that still answers, with until when.

- **Close the old port now** is there too, for administrators on a full phone, after fingerprint or PIN. On the web it is admin-only too, with password and code.
- It is refused while that phone itself still uses the old port, so it cannot cut itself off. The phone moves to the new port by itself when Home loads (7.9.76).
- Moving the panel to another port stays on the web panel.
- Recorded in the audit log as `panel_port_close_old`, with the phone.

## Under the hood
- New `mobilepanelport.py`: `GET /api/mobile/v1/panelport` and `POST /api/mobile/v1/panelport/close-old` (contract section 53). New capability `panelport_close` and feature `panel_port`.
- New test `tests/test_panel_port_v1.py`, which also records the answers the app's tests use.

---

## v7.9.82: A faster release check that shows it is still moving (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.82_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## A faster release check that shows it is still moving

- **Tests run several at a time.** As many as the machine has cores (at least 2), as long as there is about 200 MB of free memory for each (a test peaks near 155 MB), and at most 4. On a 2-core machine the tests took 308 seconds instead of 488. On a single core they take as long as before, since the tests need the processor, not waiting. `RELEASE_JOBS=N tools/release.sh` sets the number, and `RELEASE_JOBS=1` runs them one at a time, as before.
- **Progress every 20 seconds**, such as `... 120 of 189 tests done (141 s)`, and the total time at the end.
- **The tests that build packages or run the release tools** (9 of them), and the one that uses the repo's own data folder, run alone after the others, so nothing they do collides.
- **A test that fails while others run beside it is run once more on its own.** If it passes then, it is a WARN naming it ("it may depend on timing"), not a FAIL, so a slow moment does not stop a release. A test that fails on its own too is still a FAIL, with its FAIL lines.
- The results are listed in name order, as before. Nothing changes on a server.

## Under the hood
- `tools/release-check.sh`: the Tests part (`run_one`, `xargs -P`, the must-run-alone list).
- New test `tests/test_release_parallel.py`: it runs that part on small tests of its own, one of each kind.

---

## v7.9.81: Disk space warnings and safe clean-ups (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.81_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Disk space warnings, and safe clean-ups on the web and the phone

**New warnings** (on the web's alerts, by email and chat when set up, and on the phone):
- **Too little room, whatever the percentage.** On disks of 8 GB or more, less than 1 GB free is a warning, and less than 500 MB critical, because backups and updates stop below that. This matters when the percentage limits were raised: a 20 GB disk at 96% still has only 800 MB.
- **"/ is filling up: full in about N".** When the main disk grew by at least 2 points over the last day and would be full within 3 days at that rate. It is critical when less than 12 hours are left. It needs 12 hours of samples first, and says how fast it grows, such as "about 2.5 GB a day". It links to Disk usage, to see what is growing.
- The disk warnings for / now link to **Free up space**.

**Free up space has three more safe clean-ups:**
- **Unpacked update kits**: AdminPanel's own, in each person's `~/.cache/adminpanel-kits`. `tools/apply-kit.sh` unpacks each kit there and unpacks it again whenever needed. On a build machine like the test VM, these add up.
- **Crash reports** in `/var/crash`.
- **Old snap versions**: the previous version snapd keeps of each snap. The versions in use stay.

Symbolic links are never followed: a folder reached through a link is left alone, and a link inside a kit folder is removed as a link, not what it points to.

**On the phone** (AdminPanel Mobile 0.75.8): Free space lists the new ones, and administrators on a full phone can clean the safe ones with one tap: the package cache, the unpacked kits and the crash reports. Removing packages, old snaps and growing the volume stay on the web panel.

## Under the hood
- `adminpanel-freespace`: `kits-clean`, `crash-clean` and `snap-old`, and their sizes in `status`; the sudo rule allows exactly these.
- `freespace.py`: their web calls. `alerts.py`: the low-room limit and `fill_alerts()` (from the Overview graphs' samples).
- `mobilefreespace.py`: the new ideas, `cleanable`, and `POST /api/mobile/v1/freespace/clean` (contract section 21); capability and feature `freespace_clean`.
- New test `tests/test_disk_space.py`.

---

## v7.9.80: The release check passes on a nearly full disk (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.80_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The release check passes on a nearly full disk

Five tests needed free space on the machine running them, not only the code they test:

- **The backup tests** (`test_backup_exclude.py`, `test_backup_helper.py`, `test_backup_skip.py`, `test_container_backups.py`) failed when the temporary folder had less than 500 MB free. The backup helper rightly refuses to write a backup then.
- **`test_offsite_restore.py`** needed 256 MB free to bring a backup back.

Each now lowers that limit to 1 MB in its own copy of the helper, since free space is not what it tests. The whole release check was run with only 150 MB free in the temporary folder, and passes.

Nothing changes on a server. The real limits stay as they were: a backup needs 500 MB free, a restore 200 MB more than it puts back, and bringing back an off-site backup 256 MB. That last one now has a name in `adminpanel-offsite` (`FETCH_HEADROOM`), with the same value.

---

## v7.9.79: Phones keep their pairing through a new certificate (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.79_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Phones keep their pairing through a new certificate

A phone trusts exactly the certificate it saw when it paired. When the panel made a new one, every phone stopped connecting and had to pair again. `adminpanel-setup tls` makes a new certificate when the old one is about to expire, or lacks an address the server has now: a Quick VPN joined later, a new network card.

Now a phone with AdminPanel Mobile 0.75.6 asks the panel to prove the new certificate is its own, and keeps its pairing when it does:

- **The proof uses a secret only the phone and the panel have**: the hash of the phone's sign-in, which the panel already stores. The phone never sends its sign-in on that connection.
- **The proof names the exact certificate**, and the phone checks it against the one it actually sees. Someone in between, with a certificate of their own, cannot make a proof for it, and replaying or relaying the panel's own proof does not help them.
- **Unknown phones get nothing**: an unpaired, revoked or long-unused phone gets no proof, and guessing phone ids is slowed down.
- **Each proof is in the audit log** (`phone_cert_proof`), with the phone and the start of the new fingerprint.

The note `adminpanel-setup` prints after making a new certificate says so. Phones with an older app still need Re-pair.

## Fix for the release check
- **`test_remote_updates.py` could fail on a slow machine.** When a remote update ends, the panel marks the job finished and then, a moment later, records its alert. The test looked for the alert as soon as the job was finished. Now it waits for the alert, as it already waits for the job. The panel itself was not affected.

## Under the hood
- New `mobilecert.py`: `POST /api/mobile/v1/cert/proof` (contract section 52), feature `cert_proof`.
- New test `tests/test_cert_proof.py`, with the same test numbers as the app's own test, so both sides are checked to compute the same proof.
- `tests/test_remote_updates.py`: `wait_event()`.

---

## v7.9.78: Fixes for the release check (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.78_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Fixes for the release check

- **`test_panel_port.py` failed when run as a normal user.** It runs `adminpanel-setup` in a temporary folder, but one step that may make a new certificate still pointed at `/etc/ssl`, which only root may write. Now every path it uses is inside the temporary folder. The panel itself was not affected.
- **A failing test now shows its FAIL lines.** Before, the release check showed only a failing test's last four lines, and those were often checks that passed. Now it shows the first lines that failed, and the test's last line.

Nothing changes on a server: this release touches only the tests and the release check.

---

## v7.9.77: New sign-in alerts on the phone (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.77_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## New sign-in alerts on the phone

When someone signs in to the web panel from an address or a browser that the account has not used before, paired phones are told at once: a warning in their Activity and a push notification. A sign-in with a recovery code counts too.

- **Not me.** The alert has a **Not me** button (AdminPanel Mobile 0.75.5). It signs that session out at once, and says to change the password and recovery codes on the web panel. The account's own phones can use it, even a look-only one, since it only takes access away. An administrator on a full phone can use it for any account. Other sessions are not touched.
- **New browsers count, not only new addresses.** The panel learns each account's browsers by name, such as "Firefox on Windows", without versions, so a browser update is not a new device. An account's first browser is learned without an alert. The email and chat sign-in notices name a new browser too.
- **Others' sign-ins are for administrators only.** An administrator's phone sees every account's; anyone else's phone sees only its own: in the list, the unread count and the push.
- **Switch:** Alerts page, Sign-in notices, "Tell paired phones about new sign-ins" (on by default). **Forget my known addresses** forgets the browsers too.

## Under the hood
- `signin_hooks.py`: `device_of()` and the known browsers; the `signin_new` event carries the session's short id (as on the Security page), never the session.
- `auth.py` passes the session's short id to the sign-in hook.
- `mobileevents.py`: `visible()`, applied to the list, the unread count and (in `mobilewake.py`) the push.
- New `mobilesignin.py`: `POST /api/mobile/v1/signins/not-me` (contract section 51); capability `signin_end_any`, feature `signin_alerts`.
- `signinnotice.py`, `static/alerts.html`, `static/page/alerts.js`: the phone switch and the browser count.
- New test `tests/test_signin_alerts.py`.

---

## v7.9.76: Change the panel port from the web (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.76_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Change the panel's port from the web

**Panel access** has a new part, **The panel's port** (administrators, with your password and code). Type the new port and press **Move the panel**.

- **The old port keeps working for 14 days.** Nobody is locked out if the new port cannot be reached from outside: a cloud provider's firewall, or a router that forwards only the old port. You can check the new address while the old one still works.
- **Browsers follow.** A page opened on the old address says "This panel moved to port N", with a button to open the new address.
- **Phones follow by themselves** (AdminPanel Mobile 0.75.4). A phone on the old port is told the new one, checks that the same panel answers there with the certificate it trusts, and switches. No new pairing code is needed.
- **Close the old port** when you are done, from the new address, or leave it: the panel closes it once the 14 days are over.
- **Who may reach the panel stays the same.** The firewall's rules are made again for the new port, and the old port's rules go when it closes. A panel open only to the Quick VPN stays that way.
- **The same checks as the terminal.** The move runs `adminpanel-setup`, the same code as `sudo adminpanel-setup tls --port N`. The port must be free, also of other websites in nginx, and nginx must accept the new site, or nothing changes. Ports 22, 80 and 8000 are refused. The certificate is kept.
- **In a terminal too:** `sudo adminpanel-setup tls --port N` now also keeps the old port for 14 days. `--close-old` closes it at once, and `sudo adminpanel-setup tls-close-old` closes it later.

## Under the hood
- New root helper `adminpanel-panelport` (`status`, `move N`, `close-old`) with its sudo rule. It is in the self-check, and removing the package removes the rule.
- `adminpanel-setup`: the old port is kept in `/var/lib/adminpanel/port-old` (port and end time) and in the site (a second `listen`). New commands: `panel-port N` and `tls-close-old`; new options: `--keep-cert` and `--close-old`. It also refuses a port that another website in nginx uses.
- The panel's nginx site passes the port a request came in on to the panel (`X-Panel-Port`).
- New `panelport.py`: `GET /api/panelport` (anyone signed in), `POST /api/panelport/move` and `/close-old` (administrators, password and code, recorded in the audit log). It also takes an hourly look that closes an old port whose time is over.
- The phone summary has `moved` (contract section 50); feature `panel_moved`.
- New test `tests/test_panel_port.py`. It runs adminpanel-setup for real, in a sandbox.

---

## v7.9.75: A server panel port on the Quick VPN and on phones (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.75_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## A server's panel port, on the Quick VPN and on phones

When a server that joined a Quick VPN moved its panel to another port (`sudo adminpanel-setup tls --port N`), the VPN server still linked it at the old one, in the web page and on phones, so its panel could not be reached from there.

- **Each joined server has its own panel port** on the VPN server's Quick VPN page: under Servers, each server shows its port, with a **Panel port** button to change it. Until you set one, it uses the VPN server's own port, as before. This changes only the link; the port itself is set on that server.
- **The VPN server checks that a panel answers there.** It checks over the VPN, in the background, at most once a minute per server. When nothing answers, or something else does, the row says so. The phone's VPN screen shows the same (AdminPanel Mobile 0.75.3).
- **The joined server's setup tells you.** When `adminpanel-setup tls --port N` moves the panel on a server that joined a Quick VPN, it says to set the new port on the VPN server. Its own Quick VPN page says the same when its port is not 8443.
- **Phones follow without pairing again.** In AdminPanel Mobile 0.75.3, Manage servers, Edit has an Address box: type the new port. The phone checks that the same panel answers there, with the certificate it trusts, and keeps its pairing. The setup's note for phones says so.

## Under the hood
- New `vpnpanels.py`: each server's port, by its public key, and the background check (`fleet.ask`, GET /api/health).
- `packaging/build.sh`: `vpnpanels` in the module list.
- `network.py`: `panel_port` and `panel` on each server in the Quick VPN status; `POST /api/network/vpn/easy/server-port` (administrators, recorded in the audit log as `vpn_easy_server_port`).
- `mobilevpn.py`: a server's `panel_url` uses its own port, and the new `panel` field (contract section 25).
- `static/page/vpneasy.js`, `packaging/files/usr/sbin/adminpanel-setup`.
- New test `tests/test_vpn_server_port.py`.

---

## v7.9.74: Fix the clock from the phone (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.74_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Fix the clock from the phone

The web panel offers to fix a clock that is far off (7.9.70), from the browser's clock. Now the phone app can too, from the phone's own clock (AdminPanel Mobile 0.75.2).

- New call `POST /api/mobile/v1/clock/set {now}`. It does what the web's Fix the clock does: the helper checks the time again (2024 to 2100), sets it, turns network time on where a time service is installed, and saves it to the hardware clock.
- Administrators on a full phone only (capability `clock_set`), as on the web, where it is admin-only. An Idempotency-Key is needed, as for every change from a phone. Closer than a minute it changes nothing (409).
- Recorded in the audit log as `clock_fix`, with the phone and how far the clock moved.
- The app compares the summary's `time` with the phone's clock, and shows the warning on Home past 2 minutes.

## Under the hood
- `mobileclock.py`: `POST /clock/set`; `mobileapi.py`: capability and feature `clock_set`.
- Contract section 34 in `docs/mobile-api-v1.md`.
- New test `tests/test_clock_set_v1.py`; `tests/test_mobilev1.py` knows the new feature.

---

## v7.9.73: The release check never asks for a password (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.73_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The release check no longer asks for a password

In 7.9.72 one firewall test started the real firewalld through `systemctl`. Run as a normal user in a terminal, systemd then asked for your password ("AUTHENTICATING FOR org.freedesktop.systemd1.manage-unit-files"), and Ctrl+C could not leave the prompt.

- The test now uses a stand-in `systemctl`, and checks that it can never reach the real one.
- The release check runs every test with its input from `/dev/null`, so no test can ever stop at a password prompt again (polkit and sudo only ask on a terminal).
- A new test, `test_no_password_prompt.py`, keeps both in place.

Nothing on the server was changed by the prompt. If you typed your password at it, firewalld was started, with SSH and the panel's port allowed first.

---

## v7.9.72: The firewall never locks you out (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.72_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The firewall never locks you out
A test server's firewall (ufw) was on with only port 9090 allowed, so the browser could not reach the panel: it only said "took too long to respond", which does not point at the firewall. Now:

- **Turning the firewall on** (Firewall page) first allows SSH and this panel's own port when no rule lets them in yet, then turns it on, and says what it allowed. SSH means every port the SSH server listens on (22 when that cannot be told). Before, it refused to turn on without an SSH rule, and never looked at the panel's port. A rule that only lets the panel in from the VPN (Only through the VPN) counts, so nothing is opened wider than you chose.
- **The last rule that lets the panel in** cannot be removed while the firewall is on. To reach the panel only through the VPN, use Only through the VPN.
- **If the firewall was turned on elsewhere** (in a terminal) without the panel's port, the message shown when you sign in to the server says so, with the command that fixes it (`sudo ufw allow PORT/tcp`, or the firewalld one). `sudo adminpanel-selfcheck` says it too.

## Under the hood
- `packaging/live/sbin/adminpanel-ufw`: `enable` allows SSH (`ssh_ports()`, from `ss`) and the panel's port (`rules_for_port()`) first and prints each one added; `delete` refuses the last rule for the panel's port while the firewall is on. On Fedora the same commands go to firewalld, as before.
- `firewall.py`: `POST /api/firewall/enable` returns `added`, and writes it to the audit log; `static/page/firewall.js` shows it.
- `packaging/files/etc/update-motd.d/90-adminpanel`: the warning; `packaging/files/usr/sbin/adminpanel-selfcheck`: the ufw check (firewalld was checked already).
- Test `tests/test_firewall_guard.py`; `tests/test_firewalld.py`: no SSH rule now means SSH is allowed first, not a refusal.

---

## v7.9.71: A test that depended on the machine (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.71_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Fix
- **The release check could fail on a small server** ("FAIL test_meters.py", "1 failed"). One of its checks counted the reasons behind the health score, and used the machine's real memory and disk: on a test server with little memory, under the load of the release check itself, memory reached 95%, and "Memory 96% used" outranked the warning the check looked for. That part of the test now uses fixed readings, so the machine it runs on no longer matters. The panel itself is unchanged.

## Under the hood
- `tests/test_meters.py`: fixed memory, disk and CPU readings for the health checks.

---

## v7.9.70: Fix the clock (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.70_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Fix the clock
A server whose clock was almost 6 hours slow could not install updates (apt: "Release file is not valid yet"). Network time can miss this: when no time service is installed, or the hardware clock is wrong too (common on a virtual machine). Your browser's clock is usually right, so now:

- **Every page** compares this computer's clock with the server's. When they differ by more than 2 minutes, a banner at the top says by how much ("This server's clock is 5 h 43 min slow"), both times, and what breaks while it is wrong.
- **Fix the clock** (administrators) sets the server's clock to this computer's time, turns network time on, and saves the time to the hardware clock, so a restart keeps it. It says by how much it moved the clock, and whether network time is on.
- **No time service installed?** It says so and offers **Install chrony** (with the command beside it), since the clock would drift again.
- **Not now** hides the banner until the browser tab is closed. Other roles see the banner and are told an administrator can fix it.
- Only use it if your computer's clock is right: the banner says so too. A difference under a minute changes nothing.

## For the phone app
- The phone's summary now names the web page for each alert under "Needs attention" (`link` in `alerts.top`), so the app (0.74.3) opens the screen where it is dealt with when it is tapped. Nothing else in the summary changed.

## Under the hood
- `packaging/live/sbin/adminpanel-time`: `fix SECONDS`: checks the time is plausible (2024 to 2100), sets it with `date` through a systemd job of its own (the panel runs with ProtectClock=yes, as for "Set the clock from the hardware clock"), then `timedatectl set-ntp true` and, with chrony, `chronyc makestep`, then `hwclock --systohc` (also as a job). The sudoers file allows `fix *`.
- `clock.py`: `POST /api/clock/fix` with the browser's time; administrators only (`roles.ADMIN_WRITE`); written to the audit log with how far the clock was moved.
- `static/shell.js`: measures the difference on every page (the middle of the `/api/system` request, so the trip does not count) and loads `static/clockfix.js` only past 2 minutes.
- `static/clockfix.js`, `static/app.css` (the "7.9.70" block).
- `mobile.py`: `link` in the summary's `alerts.top`.
- Tests `tests/test_clock_fix.py` and `tests/test_summary_links.py`.

---

## v7.9.69: Liquid glass (2026-12-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.69_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Liquid glass
The web panel's glass is now clear, like the liquid glass of iOS and the phone app 0.74.1, instead of frosted:

- **The top bar and the side menu** are almost clear: only a light blur, with the colours under them made a little stronger, so what scrolls under the top bar stays visible. Their words have a soft halo, so they stay readable.
- **A bright rim** catches the light on the top left and bottom right edges of the bars, buttons and cards.
- **Cards** are a little clearer.
- Unchanged: the Session menu and the page tours stay nearly solid (7.9.68), and on a phone the side menu is solid, because it slides over the page.

Not copied: iOS also bends the picture at the glass's edges, which a web page can only do with heavy filters.

All 63 pages were checked again in the light theme with axe: every text still reads at 4.5:1 or better.

## Under the hood
- `static/app.css`: the "7.9.69: liquid glass" block: `--liquid`, `--rim`, `--halo`, a clearer `--panel` and `--glass-edge`.
- `tests/test_web_look.py`: the liquid glass checks.

---

## v7.9.68: Meters on the Overview page (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.68_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Meters on the Overview page
Under the CPU, memory, disk and network cards (which stay, with their small graphs, as do the History graphs below), the Overview page has four new meters in the style of the new look:

- **Capacity:** every real filesystem (up to four, `/` first, then the biggest; the rest are counted and listed on Storage) with its used and total size and a segmented bar, purple, turning amber at 85% and red at 95%. The total of all of them, with a small bar, at the top.
- **Health:** an upright segmented meter (red at the bottom, amber, then teal) with the health score, a word for it (Good, Fair or Poor) and what lowered it. It is the same score as in the phone app, worked out by the same rules.
- **Temperature:** the hottest sensor on a ruler that slides under a fixed pointer, coloured from cool to hot, with a word (Cool, Normal, Warm or Hot) and the sensor's name. Virtual machines usually have no sensors, and the card says so.
- **Disk speed:** two needle dials, Read and Write, in MB/s, measured every 5 seconds. The scale grows with the fastest speed seen (10, 25, 50 ... MB/s). Under them, the total read and written since the machine started.

Every role can see them. They refresh every 5 seconds while the page is open, and not while it is in a hidden tab.

## The light theme, checked
Every page was opened in Chrome in the light theme and checked with axe, an automatic accessibility checker, for text that is hard to read:

- Red, amber and green text was just under the 4.5:1 contrast that text needs on the light panels (on 38 of 63 pages, mostly error lines and failed events). These three colours are now a shade darker, and all 63 pages pass.
- The Kernel page's "Different" pill had black text on amber; it is white now.
- The main purple buttons ran to a pale purple that white text could not be read on; the purple is deeper now.
- The Session menu and the page tours were so see-through that the page under them showed through their words. Pop-ups are now nearly solid (in both themes).

## Fixes
- `tests/test_selfupdate_phone.py` could fail on a slower machine ("FAIL installing", seen in a release check): it looked for the install step the moment the install started, but the step is recorded a moment later. It now waits for the record, and its waits allow more time.

## Under the hood
- `meters.py`: `GET /api/meters` (any signed-in role): `health` (kept 15 seconds), `disks` and `more_disks`, `temp`, and `io` (bytes read and written; the page works out the speed). `score()` is the phone app's health rules.
- `static/page/meters.js`: draws the meters with DOM and SVG nodes and text only.
- `static/index.html`: the meters' place; `static/app.css`: their styles (the "7.9.68" block).
- `packaging/build.sh`: `meters` in `MODULES`.
- Test `tests/test_meters.py`.

---

## v7.9.67: The new look on the web panel (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.67_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The new look on the web panel
The web panel now looks like the phone app's new look (app 0.73.0), in both the dark and the light theme:

- **Colours:** purple is the main colour, with teal and an ember orange beside it. The dark theme is near-black charcoal, and the light theme a soft off-white.
- **Glass:** cards, tables, graphs and forms are see-through with a light edge, over three soft coloured lights behind every page.
- **Bars and menus:** the top bar, the menu at the side, the Session menu, the page tours and the sign-in box are frosted glass. They are the only parts that blur what is behind them, so scrolling stays smooth on slower machines. On a phone the side menu is solid, so the page under it does not show through.
- **Buttons:** rounder; the main button on each page is purple with a soft glow, and so is the open page in the menu and the chosen time range on the Dashboard.
- **Dials and bars:** teal to purple, with a purple glow in the dark theme.
- The server's logo in the top bar sits on a small glass tile.

All 63 pages were checked in Chrome at desktop and phone width, in both themes: no errors, and nothing wider than a phone screen.

## Under the hood
- `static/app.css`: one new block at the end, "7.9.67: the new look". It sets the colours for both themes (`--panel` is see-through, `--panel2` stays solid for menus, tips and sticky headers), adds `--panel-solid`, `--btn-bg`, `--bar-bg`, `--primary`, the three lights (`body::before`), and the glass rules.
- Test `tests/test_web_look.py`.

---

## v7.9.66: The setup checklist on the phone (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.66_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### The setup checklist on the phone (app 0.72.0)
The phone app 0.72.0 helps new users too:
- three welcome slides the first time it opens;
- a short tip the first time you open its main screens;
- **Set up this server** on its home screen.

This version gives the app the list: `GET /api/mobile/v1/setup`, the same items as the web panel's Overview (7.9.65), each with the app's own screen for it (backups, updates, Hang guard, Uptime, VPN) or the web panel's page. Asked from a phone, "Pair the phone app" is done. Anyone who may view can read it.

`features.setup`, contract section 49. Older apps simply do not show it.

---

## v7.9.65: Page tours and a setup checklist (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.65_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Help for new users: page tours and a setup checklist
**A short tour of each page.** The first time you open one of the 22 main pages, a few cards show what it is for and point at its main parts, one after another: **Next**, **Back**, **Skip**, or the arrow keys and Escape. On a phone they sit at the bottom of the screen.
- A step whose part is not on the page then is left out. For example, a viewer is not shown buttons that only administrators have.
- The first time, it asks once: **Show tours** or **No thanks**.

**"Set up this server" on the Overview.** The few things worth doing on a new server, each ticked when done, with **Set up** to open its page:
- alerts by email or chat;
- a scheduled backup;
- automatic security updates;
- the firewall;
- the Hang guard.

Also useful: the phone app, Uptime monitors and the Quick VPN. Each says why it matters, or what is set up. A check that cannot tell shows "?" rather than guessing. When everything is done the list folds into one line. **Hide this list** removes it.

**Your choice, for your account.**
- The **Session** menu has **Tour of this page**, **Turn off tours and setup list** (or on), and **Show all tours again**. Every tour also has **Turn off tours**.
- What you have seen and your choice are kept for your panel account, so they follow you to any browser.
- Every role may use these: they change only what you see, nothing on the server.

For scripts: `GET`, `PUT /api/firstrun`; `POST /api/firstrun/seen`, `/reset` and `/asked`; `PUT /api/firstrun/setup`; `GET /api/setup`.

---

## v7.9.64: Terminal sessions that keep running (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.64_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Terminal sessions that keep running
The Terminal page's login ran inside the panel's own service, so restarting the panel (every update does) ended the shell and whatever ran in it, an `apt` included. Now, with **Keep it running** (on by default), the login runs in **tmux**: when the connection drops, the shell goes on.

- **The panel restarts** (an update): the page says "the panel is restarting… the session keeps running", waits for the panel to answer again, and joins the same session. SSH asks for the password again; with an SSH key, choose the key and press Connect. Nothing that ran in it stopped.
- **Disconnect, or 15 minutes without typing:** the session goes on, and **Connect** joins it again from the same browser, for the same Linux account.
- **`exit` in it ends it.** A failed sign-in ends as before, without trying again.
- The mouse wheel scrolls back through the output (tmux's mouse mode). Hold **Shift** to select text to copy.

Tried by hand on a real server: a loop counted on, without a break, through the panel's service being stopped (SIGTERM, then SIGKILL, as systemd does) and started again, and the page joined it again by itself.

How it works:
- The page keeps a session name for each Linux account in the browser (`adminpanel-` and 12 letters and digits).
- The panel adds `tmux new-session -A -s NAME` to the SSH login, which starts that session or joins it when it is still there.
- The panel tells the page whether the session is kept, and why the connection ended (`exit`, `lost`, `ended`, `idle`, `signedout`), so the page joins a lost one again and leaves an ended one alone.

**tmux** is now among the packages the panel recommends (.deb and .rpm), and the self-check names it. Ubuntu servers have it already. Without it, the page says so and the session works as before. Every Terminal opening in the audit log says whether it was kept.

---

## v7.9.63: needrestart ignores the panel (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.63_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: needrestart still asked about the panel, and apt waited
7.9.60 told needrestart not to restart the panel. That works where needrestart decides by itself. Where it asks, with its blue box "Daemons using outdated libraries: Which services should be restarted?", it still listed `adminpanel.service`, unticked. apt waited for an answer, and every other apt waited behind it ("Could not get lock /var/lib/dpkg/lock-frontend").

The update itself had finished by then. Pressing Tab, then Enter on <Ok>, or stopping needrestart, let apt end.

Now the panel is on needrestart's ignore list (`blacklist_rc`) in `/etc/needrestart/conf.d/adminpanel.conf`. needrestart never restarts, lists or asks about it, in any mode. Other services are listed as before. The panel restarts once, after apt has finished (7.9.56).

`tests/test_needrestart.py` reads the rule with perl, as needrestart does.

**This update itself** still comes with the 7.9.60 rule. If its install shows that box, leave adminpanel unticked and press Tab, then Enter on <Ok>. From then on it does not appear.

---

## v7.9.62: The web panel on a phone (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.62_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### The web panel on a phone
Every page was loaded at phone width (390 px) in Chrome, signed in to a real panel, and measured. What was wrong, and what changed:

- **Pages scrolled sideways** (8 pages: Storage, Network, Hardware, Services, Software updates, the Overview, VPN and Alerts). A wide table now sits in a box of its own that scrolls sideways, and the page stays still. Tables a page draws later are boxed as they appear.
- **Tab rows ran off the screen** (Storage's Overview to iSCSI target, Services' tabs): they wrap onto a second line on a narrow screen.
- **iPhone Safari zoomed in on every text box**, because they were 14 px; below 16 px it zooms on each tap. On a narrow screen every text box, list and code box is now 16 px, including the Terminal's typing box and the SSH key, YAML and file editors.
- **Buttons and checkboxes were small for a finger.** On a touch screen, buttons, lists and text boxes are at least 40 px high and checkboxes 20 px, and the menu's links have more room.
- **The Alerts page's forms** (maintenance, email, chat) were wider than the screen: their labels now sit above their fields.
- **The Overview's four dials** were one to a row, four screens tall: now two to a row on a phone.
- **The menu:** the page behind the open menu is dimmed, and a tap on it closes the menu.

After the change no page is wider than the screen, none of them has a text box under 16 px, and none has a button under 32 px.

Nothing changes on a computer screen. `tests/test_phone_layout.py` keeps these rules in place.

---

## v7.9.61: Container alert limits from the Dashboard (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.61_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Container alert limits from the Dashboard
Since 6.84.0, a container that uses a lot of CPU or memory for a while raises an alert, with one limit for all of them (Alerts page: 90% of the server's CPU for 10 minutes, 90% of its memory for 5). A database that is always busy and a small web app that should never be are different, so now each container can have limits of its own, or none.

On the **Dashboard**, click a container in the legend under **Containers: CPU** or **Containers: memory**:
- It is drawn bold and the others faded.
- Its alert limit is drawn as a dashed line, "alert over ...", in each graph's units: CPU as % of one processor, memory in bytes of its own memory limit, or of the server's memory. A limit far above its readings is given in words instead, so the graph keeps its scale.
- Under the CPU graph it says when it raises an alert, and whether those are its own limits or the defaults.
- Administrators set them there: **CPU over** and **Memory over** (10 to 100%; empty is the default), or **No CPU or memory alerts for it**. **Use the defaults** removes its own.
- Click it again, or **Show all containers**, to see them all alike.

The CPU and memory alerts:
- use the container's own limits, and say so ("over its own limit of 40%");
- open the Dashboard focused on that container over the last 6 hours, instead of its page.

The focused container is always in the graphs, even when it is not among the 12 busiest. The phone's alerts are unchanged.

Every change is in the audit log. For scripts: `GET /api/containers/health/limits`; `PUT` and `DELETE /api/containers/health/limits/{name}` (administrators); `GET /api/metrics/containers?focus=NAME`.

---

## v7.9.60: needrestart leaves the panel alone (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.60_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: Ubuntu's needrestart still closed the Terminal page during an update
7.9.56 made the package restart the panel only after apt has finished. But on Ubuntu, apt then runs **needrestart** ("Scanning processes..."). needrestart saw the panel's new Python files and restarted the panel at once, which closed the Terminal page while apt was still running.

The update itself had finished by then, so nothing was left half-installed. Only needrestart's own run was cut off.

The package now carries `/etc/needrestart/conf.d/adminpanel.conf`, which tells needrestart not to restart the panel. needrestart still restarts everything else it finds. The panel restarts once, after apt has finished, as 7.9.56 meant.

It is a conffile, so a change you make to it is kept. It is not in the RPM, because Fedora has no needrestart.

`tests/test_needrestart.py` reads the rule with perl, the way needrestart does.

**This update itself** comes with the old rules, so its own install can still close the Terminal page at "Scanning processes". Install it from **Software updates**, plain SSH or `tmux`. After that, updates from the Terminal page are safe.

---

## v7.9.59: Maintenance during updates on the phone (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.59_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Maintenance during updates, on the phone (app 0.71.0)
The phone app's **Maintenance** screen gains **During updates**: the same three switches as the Alerts page's (7.9.58). Each says when a window is on for it now. A window started by an update says so.

Anyone who may view can read them. Administrators on a full phone change them, and every change is in the audit log with the phone's name.

For the app: `GET` and `POST /api/mobile/v1/maintenance/auto` (Idempotency-Key, capability `maintenance`), `features.maintenance_auto`, contract section 48. Older apps simply do not show it.

---

## v7.9.58: Maintenance during updates (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.58_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Maintenance during updates
Updates now start a maintenance window by themselves. While containers are recreated or packages upgraded, services restart, uptime monitors fail for a minute and alerts fire, then clear. Now those minutes are a maintenance window, as if an administrator had started one by hand:
- alerts are held (still recorded and shown, but no email, chat message or phone notification);
- every uptime monitor is paused;
- anything still wrong when the window ends is sent then.

**Alerts, Maintenance, During updates** has a switch for each kind of update:
- **Container and stack automatic updates** (on): the daily run, when it has something to update. The window is planned for the run's length and ends 2 minutes after it.
- **Automatic system updates** (on): unattended-upgrades (`apt-daily-upgrade.service`), or on Fedora and the RHEL family the panel's own `adminpanel-autoupdate.service`. It starts once the update has been running for 30 seconds, so a run with nothing to install starts nothing. It ends 2 minutes after the update finishes, and an update still running near its window's end gets 30 minutes more, up to a day.
- **Updates started by an administrator** (off, since you are watching): **Update all** on the phone, and **Upgrade** on Software updates.

The rules:
- No window is started while another one is on.
- A window never runs into a planned one: it stops where the planned one starts, and is not started if less than 5 minutes would be left.
- These windows are listed with the others, "by system", and can be ended early like any other.
- Every start, extension and end is in the audit log.
- If a window cannot be started, the update still runs.

The phone shows these windows like any other. Its maintenance overview also lists which updates start one (`auto`).

---

## v7.9.57: Hang guard on the phone (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.57_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Hang guard on the phone (app 0.70.0)
The phone app gets the Hang guard: **More, Hang guard**.

At the top it says how the last boot ended. After a boot that ended without shutting down, it shows when it stopped, what the log shows (out of memory, a processor stuck, a kernel error, disk errors) with the newest signs, and a button that opens **Logs** at the last minutes before it stopped.

Below that are the three protections with their switches:
- **Free memory before the server freezes** (earlyoom);
- **Restart by itself after a kernel crash**;
- **Keep the log across restarts**.

**Turn on everything recommended** turns on all three. Memory, swap and the hardware watchdog are shown too.

Anyone who may view can read it. The switches are for an administrator on a full phone, as on the web, and every change is in the audit log with the phone's name.

For the app: `GET /api/mobile/v1/hangguard`, `POST /hangguard/{id}` and `POST /hangguard/recommended`; `features.hangguard`, capability `hangguard_manage`; contract section 47. Older apps simply do not show it.

---

## v7.9.56: Updates from the Terminal page finish (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.56_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: updating from the panel's Terminal page cut the update off
The Terminal page reaches the server over SSH from inside the panel's own service. Near the end of an update, the package restarted the panel. That ended the Terminal's connection, and the server hung up the shell that was running `apt` or `dnf`, so the update could stop halfway with the panel down.

Now the install script does not restart the panel itself. It starts a small job of its own (`restart-after-install.py`, in a separate systemd unit) and returns. The job waits until apt, dpkg or rpm has let go of its lock, so the install is complete, and then restarts the panel. It gives up waiting after 30 minutes and restarts anyway.

The install prints: `the panel restarts once this install has finished. An open Terminal page closes then; open it again.` If systemd-run is not available, the panel restarts directly, as before.

The **Software updates** page already ran updates outside the panel and is unchanged.

`tests/test_restart_after_install.py` holds a real package-manager lock from another process and checks the wait.

**This update itself:** the fix is in the new version's install script, but this update is run by the old one. So install 7.9.56 from **Software updates** or plain SSH, or from the Terminal inside `tmux`. Updates after that are safe from the Terminal.

---

## v7.9.55: Hang guard helper and the certificate on port changes (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.55_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: changing the panel's port broke the phone app
`adminpanel-setup tls --port N` made a new certificate every time on servers that have an IPv6 address. Every paired phone then refused the panel with "Certificate check failed".

The cause: the script checks whether the certificate still covers the server's addresses before it makes a new one. openssl writes IPv6 addresses in capitals and in full, so the text match never found them. The addresses are now compared as addresses, so the existing certificate is kept.

After a port change, or when a new certificate really is made, the script now reminds you to re-pair phones: in the app, More, Servers, the server, Re-pair, then scan a new code from the panel's Mobile page. Phones remember the port as well as the certificate.

`tests/test_tls_keep_cert.py` checks this with a real certificate.

### Fixed: the Hang guard page said "command not found"
7.9.48 added the Hang guard's root helper and its sudo rule, but not the helper to the package's list of helpers, so it was never installed and the page showed `sudo: '/usr/local/sbin/adminpanel-hangguard': command not found`.

This update installs it. The page then works without anything else to do, and so does its alert after a boot that ended without shutting down.

The self-check now:
- looks for the helper and runs it once (`hang guard helper answers`);
- also checks the owner and permissions of the Docker clean-up and off-site backup helpers, which it had skipped.

Removing the package (.deb or .rpm) also removes the Hang guard's sudo rule.

**So this cannot happen again**, a new test (`tests/test_packaging_helpers.py`) fails the build when:
- a sudo rule names a helper that the package does not install;
- the self-check misses a helper or a sudo rule;
- removing the package would leave a sudo rule behind.

---

## v7.9.54: Disks and containers on the phone (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.54_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: disks and containers on the phone (with app 0.69.0)
The Dashboard's newest graphs (7.9.53) come to the phone's **Performance** screen:
- **Disk reads and writes**, as two lines.
- **Containers: CPU** and **Containers: memory**, a line for each of the 8 busiest containers, with a legend.

They share the touch line and double-tap zoom with the other graphs. Older apps ignore the new values.

### Under the hood
- `mobilemetrics.py`: `dr` and `dw` in `/api/mobile/v1/metrics/history`; new `GET /api/mobile/v1/metrics/containers` (a range or a window, the 8 busiest, each point `[t, cpu, mem]`), for anyone who may view.
- `features.metrics_containers`; contract section 46.
- New test: `tests/test_mobile_containers.py`, which also records the app's fixtures.

---

## v7.9.53: Dashboard: disks and containers (2026-12-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.53_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on the Dashboard: disks and containers
Three more graphs on the Dashboard. They share its time range, crosshair and drag-to-zoom.

**Disk reads and writes:** bytes a second read from and written to the disks, as two lines. Only whole disks are counted: not their partitions, loop devices (snaps), RAM disks, RAID or LVM volumes, which would count the same work twice. They are recorded from this version on.

**Containers: CPU** and **Containers: memory:** a line for each container, the 12 busiest in the time shown. Each line has its own colour and a legend with its value now, or at the crosshair. CPU is in % of one processor core, so a container using two cores shows 200 %.

**What the panel does:**
- Once a minute, the panel takes one `docker stats` reading through the Docker helper, as the Containers page does, and keeps it 30 days like the other graphs.
- On a machine without Docker or Podman it only checks every ten minutes whether one has appeared.
- A failing helper is asked every five minutes.

### Under the hood
- `metrics.py`: the columns `dr` and `dw` (bytes a second), read with `psutil.disk_io_counters(perdisk=True)` from whole disks only (`_disk_bytes()`); in `/api/metrics`.
- New `ctrmetrics.py`: the table `ctr_metrics` (time, name, CPU, memory), the sampler, and `GET /api/metrics/containers` (a range or a window, as `/api/metrics`).
- `adminpanel-docker stats` also gives each container's name.
- `static/page/dashboard.js`: the three graphs. New test: `tests/test_ctrmetrics.py`.

---

## v7.9.52: Maintenance on the web (2026-12-19)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.52_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: whole-server maintenance on the web
The whole-server maintenance (6.8.0) could only be started from the phone. Now the **Alerts** page has a **Maintenance** section:
- **Start maintenance** now or at a time (up to 30 days ahead), for 15 minutes to a day, with a reason. **Hold alerts** is on by default and pauses the uptime monitors too (7.9.51).
- The window that is on, with when it ends and how many alerts it has held so far, and **End now**.
- Planned windows, with **Cancel**.
- **Recent windows**, with how many alerts each held.

They are the same windows as on the phone: one started on the web shows on the phone, and the other way round, with the same rules (no overlaps, at most 20 planned) and the same audit log entries. Everyone can see them; administrators start, end and cancel.

**A blue chip, "Maintenance until 23:54",** shows in the top bar of every page while a window is on, and opens the section.

### Fixed: email and chat did not hold alerts
"Holds alerts" only held them on phones. Email, Telegram and WhatsApp still sent every alert during a maintenance window, so a planned reboot still woke people up. Now nothing is sent on any channel while a window holds alerts. When it ends, anything still wrong is sent once, and anything that cleared up during it is not.

### Under the hood
- `mobilemaint.py`: `overview_data()`, `do_start()` and `do_end()`, shared by the phone's routes and the new web routes `GET /api/maintenance`, `POST /api/maintenance`, `POST /api/maintenance/{id}/end` (administrators; `roles.py`).
- `alerts.py`: `notify_once()` sends nothing while `mobilemaint.muting()`; `GET /api/alerts` has `maintenance` (the window that is on).
- `static/alerts.html`, `static/page/alerts.js`, `static/shell.js`. New test: `tests/test_maintenance_web.py`.

---

## v7.9.51: The two maintenances joined (2026-12-19)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.51_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### The two maintenances, joined
The panel had two kinds of maintenance window:
- **Whole-server maintenance** (6.8.0, started from the phone's Maintenance screen) holds every alert. They are still recorded, but nobody is notified.
- **Uptime maintenance** (7.9.49) stops chosen monitors from being checked.

They did not know about each other: during a whole-server maintenance, for a reboot say, the uptime monitors kept checking from a server that was restarting, and filled their history with false failures.

Now a whole-server window that holds alerts **puts every uptime monitor in maintenance** while it is on:
- the monitors are not checked;
- they show Maintenance;
- they raise no down alert;
- the time does not count against their uptime, and their history shows it as a blue band.

On the **Uptime** page (and in the phone app's Uptime list) the window is listed as **Whole server**, with its reason. Administrators can **End now**, or **Cancel** a planned one, from there too. It is still made, and changed, on the phone. A whole-server window that does not hold alerts leaves the monitors alone.

### Under the hood
- `uptimemaint.py`: `server_active()`, `_server_rows()`, `server_view()` and `end_server()` read and end `mobilemaint`'s windows. `active_for()` and `periods()` count them. They are listed with the id `fffff` and the window's number in 7 hex digits, so that app 0.68.0 can show and end them. New uptime windows never get such an id (`new_id()`).
- `mobileuptime.py`: the phone's list marks them (`server: true`). Ending one from the phone also needs the `maintenance` capability.
- Contract section 45 has a note; new test `tests/test_uptime_server_maint.py`.

---

## v7.9.50: Maintenance on the phone (2026-12-19)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.50_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: maintenance windows on the phone (with app 0.68.0)
The Uptime maintenance windows of 7.9.49 come to the phone's **More, Uptime**:
- A monitor in a window shows **Maintenance**, with the window's name and when it ends.
- The windows that are on now or planned are listed above the monitors.
- Administrators on a full phone can **start maintenance now**, for 15 minutes to a day, for all monitors or chosen ones (also from a monitor's own screen), and **end** a window early.

Planned and weekly windows are made on the web. Older apps keep seeing such a monitor as Paused, with the reason in its message.

### Under the hood
- `mobileuptime.py`: every monitor carries `maintenance` (`{id, title, until}` or null). `GET /api/mobile/v1/uptime/maintenance` lists the windows. `POST /api/mobile/v1/uptime/maintenance` starts one now, and `POST /api/mobile/v1/uptime/maintenance/{id}/end` ends one early; both need `uptime_manage` and an Idempotency-Key, and are audited with the phone.
- `features.uptime_maintenance`; contract section 45.
- New test: `tests/test_mobile_uptime_maint.py`, which also records the app's fixtures.

---

## v7.9.49: Uptime maintenance windows (2026-12-19)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.49_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: maintenance windows for the Uptime monitors
As in Uptime Kuma. An update, a reboot or a move takes a website down on purpose, and that should not page anyone or count against its uptime. On the **Uptime** page, **Schedule maintenance**:
- **Now, for a while:** 15 minutes to a day, from now.
- **Once:** from a start to an end (up to 30 days long, starting within a year).
- **Every week:** on chosen days, at a time of day on this server's clock (daylight saving time is followed), for up to a day. A window past midnight carries on into the next day.

It covers chosen monitors, or **all monitors**, which includes those added later.

**During a window** its monitors:
- are not checked;
- show **Maintenance** (blue), with the window's name and when it ends;
- raise no "is down" alert. Certificate expiry warnings still come.

No heartbeats are recorded, so the time does not count against their uptime, and the response-time chart shows it as a blue band. **After it**, they start afresh: checked at once, with their failures from before the window forgotten.

The **Maintenance** card lists each window: on now and until when, planned and when next, or over. Administrators can **End now** (for a weekly window, only this time) and **Remove**. Everyone may look. Windows that ended more than 30 days ago are cleared away; at most 50 windows.

**The phone:** apps before the next one know no "maintenance" status, so a monitor in a window shows as **Paused**, with a message naming the window and when it ends.

### Under the hood
- New `uptimemaint.py`: `GET /api/uptime/maintenance`, `POST /api/uptime/maintenance` (`now`, `once` or `weekly`), `POST /api/uptime/maintenance/{id}/end`, `DELETE /api/uptime/maintenance/{id}`; `active_for()`, `periods()`.
- `uptime.py`: `due()` skips monitors in a window and resets them after it; the status `maintenance` with the window; the down alert is held back; the history and the Dashboard's series carry the windows (`maintenance`: `[[start, end]]`).
- `mobileuptime.py`: maintenance is shown to the phone as paused, with the reason, and counted with the paused ones.
- New test: `tests/test_uptime_maintenance.py`.

---

## v7.9.48: Hang guard (2026-12-19)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.48_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Hang guard (System, Hang guard)
A small server that runs out of memory can stop answering altogether: no SSH, no panel, and a failed "instance status check" at the cloud provider, until someone restarts it by hand. The new page keeps that from happening, or makes the server restart by itself, and keeps the log so that you can see why afterwards.

**How the last boot ended.** At the top: shut down cleanly, or **stopped without shutting down**, with when it stopped, when it started again, and the signs in that boot's log: out of memory (the kernel's or earlyoom's), a processor stuck in the kernel, a blocked task, a kernel error, disk errors. **Logs for the last minutes before it stopped** opens the Logs explorer at that moment. An alert says the same for a week after such a restart.

**The protections, each with a switch:**
- **Free memory before the server freezes (earlyoom):** when memory and swap are almost full, it ends the program using the most memory instead of letting everything slow to a stop. It never chooses SSH, systemd, nginx, the panel and its helpers, the VPN or the container engines. This is the most useful one on a small server.
- **Restart by itself after a kernel crash:** `kernel.panic = 10`, `kernel.panic_on_oops = 1` and `kernel.softlockup_panic = 1`, set and saved through the Kernel settings page's helper. The three settings are also on that page now.
- **Keep the log across restarts:** the journal is kept on disk (at most 300 MB) instead of in memory only, where a restart loses it, with the reason it froze. Turning it off deletes only the folder this page made.
- **Swap** and the **hardware watchdog** are shown, with a link to the Swap page.

**Turn on everything recommended** does all three at once. The page is also a tab beside Kernel settings, and the menu's search finds it by "frozen", "oom", "crash", "instance status check" and the like.

**Installs:** earlyoom is now recommended by the package (Debian and Ubuntu: `earlyoom`; Fedora: `earlyoom`; the RHEL family: from EPEL), so new installs bring it along, and the self-check names it when it is missing. On an existing server: `sudo apt install earlyoom`, then turn it on here.

### Under the hood
- New root helper `adminpanel-hangguard`: `status`, `journal on|off`, `earlyoom on|off` and nothing else (its own sudo rule, no wildcards). It writes `/etc/systemd/journald.conf.d/90-adminpanel.conf`, `/etc/systemd/system/earlyoom.service.d/90-adminpanel.conf` and `/var/lib/adminpanel/hangguard.json`.
- New `hangguard.py` (`GET /api/hangguard`, `POST /api/hangguard/{journal|earlyoom|restart}`, administrators only), `hang_alerts` in `alerts.py`, `static/hangguard.html`, `static/page/hangguard.js`.
- `adminpanel-sysctl`: `kernel.panic`, `kernel.panic_on_oops`, `kernel.softlockup_panic`.
- New test: `tests/test_hangguard.py`.

---

## v7.9.47: Firewall follows the port (2026-12-18)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.47_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: changing the panel's port left the VPN behind
`sudo adminpanel-setup tls --port N` moved the panel to the new port, but the firewall's rules stayed on the old one. With Quick VPN, the rule that lets the VPN reach the panel was still for the old port, so the VPN could not reach the new one, and the only hint was to open the new port to everyone (`sudo ufw allow N/tcp`). A panel that was **only through the VPN** was no longer only through the VPN once you followed it.

Now the rules follow the panel. Every rule that let something reach the old port is made again for the new one (open to everyone, the Quick VPN's network, or one address, with its comment and `limit`), then the old one is removed, and each is listed:

    moved the firewall's rule for 10.77.0.0/24 from port 8443 to port 9443

So who may reach the panel stays the same: only through the VPN stays only through the VPN.
- If another program still listens on the old port (a website on 443, say), its rule is kept and the new port is opened too.
- If a change to "Only through the VPN" is still waiting to be kept or undone, nothing is moved, and it says so.
- Only when nothing lets anyone reach the new port does it say how to allow it, now with the Quick VPN's own rule to copy, such as `sudo ufw allow proto tcp from 10.77.0.0/24 to any port 9443`.
- The same on Fedora and the RHEL family (firewalld): the open port and the VPN's rich rule move. When its rules were moved, the new port is not also opened to everyone there.
- Running `sudo adminpanel-setup tls` again on the same port changes nothing, and says who may reach it.

### Under the hood
- `adminpanel-ufw panel-port-move OLD NEW`: root only, called by `adminpanel-setup tls`; not in the panel's sudo rules. Port 22 is refused.
- New test: `tests/test_panel_port_move.py`; `tests/test_firewalld.py` checks the move with firewalld.

---

## v7.9.46: Logs on the phone (2026-12-18)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.46_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Logs explorer on the phone (with app 0.67.0)
The web's Logs explorer (7.9.44) comes to the phone, under **More, Logs**, read only:
- **The chart** of matching entries over time, errors, warnings and the rest stacked; tap a bar to see just that time.
- **Filters:** a range (1 hour to 7 days, or this boot), a priority, a source and a search.
- **The newest entries,** updated every 10 seconds; tap one for its details, **Everything around this time** or **Only** its source.
- **From Uptime:** a monitor's screen opens the logs around its last failure.

Anyone who may view may read it, as on the web. The same chosen list of fields as on the web: never a process's command line or environment.

### Under the hood
- New `mobilejournal.py`: `GET /api/mobile/v1/journal` (a range or a window, `after` a cursor for new entries; 50 to 500 lines), `/journal/volume` (buckets `[t, errors, warnings, other]`), `/journal/entry`, `/journal/sources`. It calls the same code as the web page (`journal.py`).
- `features.journal`; contract section 44.
- New test: `tests/test_mobile_journal.py`, which also records the app's fixtures.

---

## v7.9.45: Dashboard on the phone (2026-12-17)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.45_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Dashboard on the phone (with app 0.66.0)
The phone's Performance screen becomes the Dashboard (7.9.43) in your pocket:
- **30 days** next to 1 hour, 6 hours, 24 hours and 7 days.
- **Network** down and up on one chart.
- **The Uptime monitors' response times** (websites, TCP ports, ping), with failed checks in red, one chart each.
- **Double-tap to zoom:** all the charts zoom into that stretch; **Zoom out** and **Back** return. Touching a chart still shows every chart at that moment.

Older apps keep working as before: they ask for the four ranges and ignore the network values they do not know.

### Under the hood
- `mobilemetrics.py`: `GET /api/mobile/v1/metrics/history` takes `range=30d`, and `start` and `end` for a window of 10 minutes to 30 days (`range: "window"` in the answer), and gives `rx` and `tx` (bytes a second); new `GET /api/mobile/v1/metrics/monitors` (each monitor's points as `[t, ok, ms]`), for anyone who may view.
- `features.metrics_dashboard`; contract section 43.
- New test: `tests/test_mobile_dashboard.py`, which also records the app's fixtures.

---

## v7.9.44: Logs explorer (2026-12-17)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.44_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Logs explorer (System, Logs)
The Journal page becomes an explorer in the manner of Grafana's log view.
- **Entries over time:** a bar chart above the list shows how many entries match the filters over the time range, with errors, warnings and the rest stacked in their colours, and the totals. A burst of errors stands out at a glance.
- **Zoom:** drag across the chart, or click a bar, and the list and the chart show just that stretch (a minute or more). **Zoom out** doubles it; **Back to the range**, or Escape, returns. Live updates are off while zoomed. The address keeps the window, so it can be bookmarked or shared.
- **Details:** click an entry to open its fields: unit, identifier, process, user, host, transport, container, code location and so on. A chosen list only: the command line and environment are never shown, as they can hold passwords.
- **Show everything around this time:** from an open entry, five minutes either side, from every source, at every priority: what else happened then.
- **Show only this source:** click an entry's source (on the right) to filter by it.
- **From the Dashboard:** **Logs for this time** opens the journal for the time the graphs show, zoomed or not: a spike in a graph, then what the logs said.

Counting reads only each entry's time and priority, and stops at 500,000 entries or 20 seconds; the chart then says so, and zooming in gives an exact count. Nothing new is installed: it uses journalctl, as the page always did.

### Under the hood
- `journal.py`: `window()` (a range or a start and end), `filters()`, `GET /api/journal/volume`, `GET /api/journal/entry?cursor=` (only the fields in `FIELDS`); `GET /api/journal` takes `start` and `end`, and each entry carries its cursor (`c`).
- `static/logs.html`, `static/page/logs.js`: the chart, the zoom, the details. `static/dashboard.html` and `static/page/dashboard.js`: Logs for this time.
- New test: `tests/test_logs_explorer.py`.

---

## v7.9.43: Dashboard of graphs (2026-12-17)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.43_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Dashboard (System, Dashboard)
In the manner of Grafana: one page of graphs on one time range.
- **The graphs:** CPU, memory, disk (/), load (1 minute), temperature, network (down and up), and the response times of the Uptime monitors (websites, TCP ports, ping), one line each, with the stretches where one failed in red.
- **The time range:** 1 hour, 6 hours, 24 hours, 7 days or 30 days; the page remembers your choice. It refreshes every minute, which can be switched off.
- **Read them together:** hover any graph, and every graph shows its value at that moment, with a line across all of them.
- **Zoom:** drag across any graph to zoom all of them into that stretch (10 minutes or more). **Zoom out** doubles it; **Back to the range**, or Escape, returns.
- **Each graph says:** the latest value, and the lowest, average and highest in the window. Over a long range each point is an average (over 30 days, of 3 hours), so a short peak looks lower than it was. The graph says so; zoom in to see it.
- **Alert levels:** memory and disk show their alert levels from the Alerts page's settings as dashed lines.

**Readings are kept 30 days**, no longer 7: the Overview's graphs gain a 30-day range on the Dashboard. That is one small row a minute, about 2 MB a month in the panel's database.

### Under the hood
- `metrics.py`: keeps 30 days; `series_between()` and `window()`; `GET /api/metrics` takes `start` and `end` (a window of 10 minutes to 30 days) and gives `load1` and `temp`, and the range `30d`.
- `uptime.py`: `history_between()`; `GET /api/uptime/series` (every monitor with a response time, over a range or a window); `/api/uptime/{id}/history` takes a window and `6h`.
- The phone's ranges stay as they were (`mobilemetrics.py`, `mobileuptime.py`); `retention_seconds` now says 30 days.
- New page: `static/dashboard.html`, `static/page/dashboard.js`. New test: `tests/test_dashboard.py`.

---

## v7.9.42: Uptime on the phone (2026-12-17)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.42_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Uptime on the phone (app 0.65.0)
The Uptime page's monitors (7.9.41) are on the phone, under **More, Uptime**:
- **The list:** how many are up, down, failing and paused; each monitor's status, uptime over 24 hours, last response time and its last 60 heartbeats as a bar.
- **A monitor's screen:** its last check and why it failed, its uptime over 24 hours, 7 and 30 days, its average response time, its certificate's days left, and a response-time chart over 1 hour to 30 days, with failed stretches in red.
- **For an administrator on a full phone:** **Check now**, and **Pause** or **Resume**. Adding, editing and removing monitors stay on the web.
- **Notifications:** a monitor that goes down, or a certificate that expires soon, opens that monitor's screen.

### Under the hood
- `mobileuptime.py`: `GET /api/mobile/v1/uptime`, `/uptime/{id}` and `/uptime/{id}/history`; `POST /uptime/{id}/pause` and `/uptime/{id}/check` (capability `uptime_manage`, Idempotency-Key, audited with the phone). Feature `uptime`. Contract section 42.
- `mobileevents.py`: the alerts become the events `uptime_down` and `uptime_certificate`, with the screen `uptime` and the monitor's id.
- New test: `tests/test_mobile_uptime.py`, which records the app's fixtures.

---

## v7.9.41: Uptime monitors (2026-12-17)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.41_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Uptime monitors (System, Uptime)
In the manner of Uptime Kuma: monitors that check, every so often, that something is up, and keep each check (a heartbeat) for 30 days.

**What a monitor can check:**
- **A website (HTTP or HTTPS):** it answers with a status below 400, after redirects. It can also be told a keyword the page must contain. For https the certificate is checked, and its expiry date is read (every 6 hours). A self-signed certificate can be accepted, and then its expiry is not watched.
- **A TCP port:** something accepts a connection on host:port (a database, SSH, a game server).
- **Ping:** a host answers ping, with its round-trip time.
- **A container on this server:** it runs and is not unhealthy.
- **A service on this server:** the systemd service is active.

**The page:**
- **The list:** for each monitor, its uptime over 24 hours, whether it is up, and a heartbeat bar of its last 30 checks (hover one for its time, response time and why it failed).
- **A monitor's details:** its uptime over 24 hours, 7 and 30 days, its average response time, the certificate's days left, and a response-time chart over 1 hour to 30 days, with failed stretches in red.
- **Who can do what:** everyone may look. Administrators add, edit, pause, check now and remove monitors.

**Down and alerts.** A monitor is **failing** after a failed check and **down** after as many failures in a row as it allows (2 by default). A monitor that is down is a **critical alert**: the Alerts page, email, chat and the phone's alerts, like any other. A certificate that expires within its warning days (14 by default) is a warning, and critical in its last 3 days.

**Where the checks run.** Checks run in the panel, from this server, as the panel account, up to 8 at a time. Each check may take 1 to 30 seconds, and a monitor is checked every 20 seconds to an hour (60 by default). Up to 50 monitors. No user name or password may be put in a web address, because it would be stored and shown. Redirects are followed only to http and https.

No new program is needed: ping (iputils-ping, or iputils) is already installed with the panel.

### Under the hood
- `uptime.py`: the monitors (kept in the panel database), the checks, the heartbeats (the `uptime_beats` table, kept 30 days), the loop (every 5 seconds it starts what is due), and `/api/uptime` (GET for everyone; POST, PUT and DELETE for administrators, audited as `uptime_add`, `uptime_change`, `uptime_pause`, `uptime_resume` and `uptime_remove`).
- `alerts.py`: `uptime_alerts()`. `roles.py`: `/api/uptime` in ADMIN_WRITE. The menu has Uptime under System.
- Next: Uptime on the phone, then a Dashboard of graphs (with the monitors' response times) and a Logs explorer.
- New test: `tests/test_uptime.py`, with real checks against a small web server here.

---

## v7.9.40: A failed job output in the alert email (2026-12-17)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.40_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a failed job's output in the alert email
Since 7.9.29 a container job on a schedule whose run fails (or, since 7.9.34, takes longer than its time limit) is an alert, and the panel already sends every new alert by email: one message when it fails, one when a later run ends well. Now that email also shows **the last 20 lines the run wrote**, under the alert, so you can see why without opening the panel:

```
New problems on testserver1:
  [WARNING] The job nightly failed its last run (code 2) - Its run at ... did not end well. ...

    The last lines it wrote:
    | copying part 29
    | ERROR: disk full
```

The lines are the ones the Runs tab shows: what the container wrote, or systemd's own lines when it wrote nothing, without terminal colours. If they cannot be read, the email goes as before.

**Email only.** Telegram, WhatsApp and ntfy keep the one-line alert: they pass through other companies' servers, and a job's output can hold things you would not post there.

### Under the hood
- `containerhealth.py`: `job_output()` (the helper's `runs` and `runlog`, as the Runs tab uses), and the job alert carries `job_id`.
- `alerts.py`: `compose()` and `deliver()` take `lines_for`, which only the email channel is given; the lines are read once per check.
- New test: `tests/test_job_failure_email.py`.

---

## v7.9.39: Recreate carries devices over (2026-12-16)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.39_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Recreate carries devices over (hardware transcoding)
Jellyfin, Plex and Emby use the server's graphics chip to convert video (hardware transcoding), run with `--device /dev/dri:/dev/dri` and often `--group-add render`. Until now **Recreate** refused such a container ("because it has devices"), so it could not be updated from the panel, from the phone, by Update all or by automatic updates.

Now Recreate (and **Make it a service**) carries a container's devices and extra groups over to the new container, as they were. Since 7.9.38 the page says before you press Recreate if anything still blocks it.

What stays as it was:
- **A new container** from the Run form still cannot ask for a device or an extra group. Only a container that has them already keeps them; the helper refuses them in a new description.
- **A device must be under /dev** on this machine, with r, w and m permissions or none said. Anything else is refused by name, with nothing changed.
- **GPUs given with --gpus** (Docker's device requests, such as NVIDIA's) are still refused.

### Under the hood
- `adminpanel-docker`: `devices_of()`, `groups_of()` and `device_ok()`; `build_run` takes `devices` and `group_add` (checked again there) and passes `--device` and `--group-add`; `cmd_run` refuses both in a new description. Devices and GroupAdd are off the list of what Recreate refuses.
- A service's unit file (Podman) carries them in PodmanArgs.
- New test: `tests/test_recreate_devices.py`. `tests/test_container_page.py` and `tests/test_recreate_blocked.py` now use other examples of what blocks Recreate.

---

## v7.9.38: Recreate says what blocks it first (2026-12-16)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.38_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Recreate says what blocks it before it is pressed
Found from the phone on testserver1: code-server showed **Recreate with the newer image**, and only after pressing it said it could not be recreated ("because it has ulimits", fixed in 7.9.37).

Now a container's page runs the same check Recreate runs, when it opens:
- **Web:** when something cannot be carried over (such as devices, or the host's processes), **Recreate** is greyed out with the reason, and the note under the name says it: "It cannot be recreated from the panel, because it has devices. Recreate it on the command line (or with Compose) instead."
- **Phone (app 0.64.0):** the same note in place of the Recreate button.

A service (made from its own file) and a Compose container (its stack is updated instead) are never blocked. If the check itself cannot run, nothing is blocked; Recreate still checks when pressed.

### Under the hood
- `adminpanel-docker`: `recreate_blocked()` runs `spec_from`, Recreate's own check, and `inspect` gives `recreate_blocked`.
- `GET /api/mobile/v1/containers/{id}` gives `recreate_blocked` too (contract section 35).
- New test: `tests/test_recreate_blocked.py`, which records the app's fixture.

---

## v7.9.37: A job time limit and retries on the phone (2026-12-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.37_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a job's time limit and retries on the phone (app 0.63.0)
A container on a schedule shows its **time limit and retries** (7.9.34) on the phone, in its Schedule section:
- **Time limit:** how long a run may take, or none. When the last run took too long, it says **Timed out** (stopped: it took too long), in the Schedule section and in its Runs.
- **Retries:** how many tries after a failed run, and how far apart. When a retry is booked, it says when it starts.
- **Time limit and retries** button: an administrator on a full phone can change them (the same choices as the web), or set both to none. The phone asks first.

### Fixed: Recreate refused a container with ulimits
Found from the phone on testserver1: **Recreate** (and Update all, automatic updates and Make it a service) refused code-server with "This container cannot be recreated from the panel, because it has ulimits". Ulimits (such as `--ulimit nofile=1024:524288`, open files or processes) are now carried over to the new container as they were. Podman's names (`RLIMIT_NOFILE`) and unlimited (`-1`) are understood. A ulimit the panel does not know is still refused by name, with nothing changed.

### Under the hood
- `mobilecontainers.py`: the `schedule` on list rows and details also has `timeout`, `retries`, `retry_wait`, `timed_out` and `retry_at`; `POST /api/mobile/v1/containers/{id}/joblimits` `{timeout, retries, retry_wait}` (capability `container_schedule`, Idempotency-Key, audited with the phone) answers `{schedule, container}`. A container not on a schedule is a 400.
- Feature `container_joblimits`. Contract section 35.
- `adminpanel-docker`: `ulimits_of()` and the `ulimits` setting of `build_run` (checked again there), so a service gets them too.
- New tests: `tests/test_mobile_job_limits.py`, which records the app's fixtures, and `tests/test_recreate_ulimits.py`.

---

## v7.9.36: Time servers on the phone (2026-12-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.36_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Time servers on the phone (app 0.62.0)
The phone's Clock screen (More, Clock) now has the **Time servers** of the Date & time page (7.9.35):
- **chrony's servers** with how each is doing (in use, usable, not reached, seems wrong), for anyone who may view.
- **Add pool.ntp.org** (or names of your own, up to 5) to be used beside the system's own, and **Back to the system's own**, for an administrator on a full phone. The phone asks first, and says whether a new server answered.

So a server whose clock cannot synchronize because its network blocks NTS (TCP port 4460) can be fixed from the phone, without signing in to the web panel, which may itself refuse codes while the clock is wrong.

### Under the hood
- `mobileclock.py`: `GET /api/mobile/v1/clock` also gives `servers` and `chrony`; `POST /api/mobile/v1/clock/servers` `{servers}` (Idempotency-Key, audited with the phone) answers `{servers, reached, clock}`.
- Capability `clock_servers` (administrators on a full phone) and feature `clock_servers`. Contract section 34.
- `tests/test_clock_v1.py` covers it and records the app's fixtures.

---

## v7.9.35: Time servers on the Date and time page (2026-12-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.35_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Time servers on the Date & time page
**The problem:** Ubuntu's chrony (from 25.10) uses NTS time servers only. NTS needs TCP port 4460 out, and where a network blocks it, the clock never synchronizes. testserver1 was like this: `System clock synchronized: no`, with every server `^?`.

The panel already warned about this (6.65.0), but the fix was a command to type. Now the Date & time page has a **Time servers** part:
- **The servers in use:** chrony's time servers, each with how it is doing: in use, usable, not reached, seems wrong.
- **Use these too:** up to 5 time servers of your own, such as `pool.ntp.org`, used **beside** the system's own with plain NTP (UDP port 123). The panel waits a few seconds for an answer, then steps the clock once one answers.
- **Back to the system's own:** removes only what the panel added.

When chrony reaches none of its servers, the warning at the top has a one-click **Add plain NTP servers (pool.ntp.org)**. Time servers are for administrators.

**Where the panel keeps them,** always in a place of its own:
- **chrony with a sourcedir under /etc (Debian, Ubuntu):** `/etc/chrony/sources.d/adminpanel.sources`, then `chronyc reload sources` (no restart).
- **chrony with a confdir:** its `adminpanel.conf`, then a restart.
- **chrony otherwise (Fedora, RHEL):** a marked block at the end of `chrony.conf`. The file as it was is kept beside it as `chrony.conf.adminpanel-orig`.
- **systemd-timesyncd:** `/etc/systemd/timesyncd.conf.d/50-adminpanel.conf`.

### Under the hood
- `adminpanel-time`: `servers set NAME...`, `servers clear` and `servers show` (added to its sudo rule). Every name is checked as a host name or an address.
- `clock.py`: `POST /api/clock/servers` (administrators, audited), and the status gives `servers` and `chrony`. `clockhealth.py`: `chrony_list()`, and the warning points to the fix.
- Packages: the .deb recommends `chrony | systemd-timesyncd` and the rpm `chrony`; the self-check says when neither is there.
- New test: `tests/test_time_servers.py`.

---

## v7.9.34: A time limit and retries for jobs (2026-12-14)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.34_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a time limit and retries for containers on a schedule
A container that runs on a schedule (7.9.24) can now have:
- **A time limit:** a run that takes longer is stopped and counts as failed. The Runs tab shows it as **Timed out**.
- **Retries:** a failed or stopped run is tried again 1 to 3 times, 1 to 120 minutes apart.

**Where to set them:** in the Run form's **When** section, under the schedule. On the job's page, **Time limit and retries** changes them (administrators). The Overview shows them, and says when it tries again.

**How a retry shows:**
- Each try is a run of its own in the Runs tab.
- Each run's log says what happened next: "Attempt 1 of 3 failed; trying again in 5 minutes (attempt 2)", or "Attempt 3 of 3 failed; no more tries until its next time".
- While a retry is booked, the job is not reported as failed. The alert **The job NAME failed its last run** comes after the last try, saying how many tries it had, and whether it was stopped by its time limit.

**How it works, the same for Docker and Podman and on every systemd** (including RHEL 8's 239):
- **The drop-in:** a drop-in of the job's service, `ap-NAME.service.d/50-adminpanel-job.conf`, sets the limit and runs the helper's `jobend` after every run.
  - Docker uses `TimeoutStartSec`, with `TimeoutStopSec=20s` so a container that ignores the stop signal is not left running.
  - Podman uses `RuntimeMaxSec`.
- **After a run:** `jobend` stops a Docker container whose run was cut off. After a failure with tries left, it books the next start with `systemd-run` (a timer called `ap-NAME-retry`), and counts tries in `/run/adminpanel-jobs`.
- **Why not systemd's own `Restart=`:** a oneshot unit refuses it before systemd 244, and its start limit could block the next scheduled run.
- **Removal:** ending the schedule, or removing the container, removes the drop-in, a booked retry and the count.

### Under the hood
- `adminpanel-docker`: `job_limits_set()`, `cmd_jobend()`, the verb `joblimits ID MIN RETRIES WAIT` (added to its sudo rule; `jobend` is run by systemd as root, never through sudo), and `sched_info()` gives `timeout`, `retries`, `retry_wait`, `timed_out` and `retry_at`.
- `containers.py`: `RunSpec.timeout`, `retries` and `retry_wait`, and `POST /api/containers/joblimits` (administrators, audited).
- `containerhealth.py`: the alert waits for a booked retry.
- `tools/apcheck.py`: tests both on a real server. A run of 5 minutes is stopped after 1 and tried again once. It checks there is no alert while the retry waits, and that the alert comes after the last try.
- New test: `tests/test_job_limits.py`.

---

## v7.9.33: Update all from the phone (2026-12-14)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.33_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Update all from the phone
The phone app (0.61.0) has **Update all** on its Containers screen, for administrators on a full phone (capability `container_update_all`). It updates every container and stack with a newer image, one after another, in the same safe way as the daily automatic update (6.88.0).

**How each one is updated:**
- It gets the newest image.
- The new one is watched for a while (the web's Automatic updates setting, 90 seconds unless changed).
- If it stops, restarts or turns unhealthy, the old one is put back as it was. That update is then held, and is an alert until the registry has yet another version.

**What is skipped**, each with the reason:
- a stopped container;
- a scheduled job in the middle of its run (a job waiting for its next run is made again without being started, 7.9.26);
- an update that was rolled back before.

**Rules:**
- It shares the lock with the daily run, so the two never overlap.
- It does not count as the day's run.
- It uses the last check for newer images. With no recent check it says to check first.

**The phone endpoints:** `POST /api/mobile/v1/containers/update-all` starts it, with an Idempotency-Key. `GET /api/mobile/v1/containers/update-all` gives its progress, readable by anyone who may view: what is being updated now, of how many, each result with why, and what was skipped. The daily run shows there too.

**Records:** the audit log has `phone_container_update_all` (with the phone) for the start, and `container_update_all` for each update. Each success is the `container_auto_updated` event ("NAME was updated").

### Under the hood
- `autoupdate.py`: `run_once(all_now=True)`, `everything()` and `progress()`.
- `mobilecontainers.py`: `update_all()` and `update_all_progress()`. `mobileapi.py`: the feature and capability. The contract, section 35.
- New test: `tests/test_mobile_update_all.py`. It runs the real automatic-update loop with stand-ins for the helpers, and records the app's fixtures (`*_7933`).

---

## v7.9.32: A new schedule does not take over an old last run (2026-12-13)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.32_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: a new schedule no longer takes over an old one's last run
systemd remembers when a timer last fired (the panel's timers use `Persistent=true`, so a run missed while the server was off still happens). It keeps that in a file of its own, `/var/lib/systemd/timers/stamp-ap-NAME.timer`, which stays when the timer is removed.

So after you removed a container on a schedule and made a new one with the same name, the new one showed the old one's **last run** before it had ever run. Its result came from the new service, so a job that had never run could show an old date marked as ended well.

Now the stamp is removed with the schedule, and also before a new timer is made, which clears one left by an older panel. The file is removed directly, which works on every systemd version, including RHEL 8's 239, where `systemctl clean` does not exist.

The second run of `tools/apcheck.py` on the test server found this: its new `apcheck-job` showed the last run of the one removed an hour before. The check now tests that a new job has no last run.

### Under the hood
- `adminpanel-docker`: `stamp_drop()`, called by `sched_drop()` and `sched_run()`.
- `tests/test_sched_last_run.py`: the stamp.

---

## v7.9.31: A run started by hand counts, and the real-server check (2026-12-13)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.31_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: a run started by hand now counts as the last run
For a container on a schedule, the panel only counted runs started by its **timer**. A run started by **Start** (on the web, or **Run once now** on the phone) was ignored. Two things went wrong after such a run:
- the list and the phone showed no last run;
- if it failed, the alert **The job NAME failed its last run** (7.9.29) never came.

Now the last run is the service's last start, however it was started. A run going on is not judged until it ends. An older systemd without the service's start time still uses the timer's, as before.

`tools/apcheck.py`, run on a real Ubuntu 26.04 server with systemd 259, found this. Runs and their logs, Recreate of a waiting job and Change schedule all passed there.

### New: `tools/apcheck.py`, the real-server check
A check you run as root on a server with the panel installed: `sudo python3 tools/apcheck.py`. It tests what was built with stand-ins, for real, through the panel's own helper and code:
- a container on a schedule and its timer;
- a run that fails and one that ends well, their runs and logs from the journal;
- the failed-run alert, judged by the panel's own alert code with the panel's own Python;
- Recreate while waiting, and Change schedule;
- with Podman, a container as a systemd service;
- that History records running containers.

It touches only containers, a timer and a folder named `apcheck…`, removes them at the end, and writes `apcheck-report.txt`. If an earlier check was interrupted, `--clean` removes what it left. It stops at once on a panel older than 7.9.29.

### Under the hood
- `adminpanel-docker`: `sched_info()` reads the service's `ExecMainStartTimestamp`.
- New test: `tests/test_sched_last_run.py`.

---

## v7.9.30: Job runs on the phone (2026-12-13)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.30_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a job's runs on the phone
The phone app (0.60.0) shows the runs of a container on a schedule, as the web's Runs tab does (7.9.29). This release gives it what it needs.

- **The list:** `GET /api/mobile/v1/containers/{id}/runs` gives the last 50 runs in 31 days: when each began and ended, how it ended (`running`, `ok`, `failed` with its exit code, signal or systemd's reason, or `unknown`), and how many lines it wrote.
- **One run:** `GET /api/mobile/v1/containers/{id}/runs/{run}` gives what that run wrote, with systemd's own lines marked. A phone gets the last 500 lines, each at most 500 characters, and how many were left out. The web shows more and can download it.

Anyone who may view can read both. They come from the job's systemd journal, through the same helper verbs as the web's Runs tab; nothing new is stored. In the app, the notification of a failed run (7.9.29) now opens the job's own screen.

### Under the hood
- `mobilecontainers.py`: `job_runs()` and `job_runlog()`. `mobileapi.py`: the feature `container_runs`. The contract (`docs/mobile-api-v1.md`, section 35) describes both.
- New test: `tests/test_mobile_job_runs.py`. It also records the answers the app's tests read (`*_7930`).

---

## v7.9.29: Runs of containers on a schedule (2026-12-13)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.29_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a Runs tab for containers on a schedule
A container that runs on a schedule (7.9.24) now has a **Runs** tab on its page, listing its runs of the last 31 days (the newest 50):
- **Each row is one run:** when it started, how long it took, how it ended (ended well, failed with its exit code or the signal that stopped it, running now, or not known), and how many lines it wrote.
- **View** shows what that run wrote, with systemd's own lines about starting and ending it marked `[systemd]`. **Download** saves it as a text file.

The runs come from the job's systemd journal, where each start is its own invocation. They work the same for Docker and Podman, and with older systemd versions (such as RHEL 8's) that describe a run only in words. Nothing new is stored.

### Better: one clear alert when a run fails
Before, a failed run showed up wrongly: as "stopped with an error", as "is down: its service failed" (Podman), and on the Alerts page as a failed systemd unit (`ap-NAME.service has failed`).

Now it is **one** alert: **The job NAME failed its last run (code N)**, with when it runs next, linked straight to its Runs tab.
- It stays until a run ends well, and it is not raised while a run is going on.
- A job stopped between runs is normal, and no longer raises anything.
- It can be muted like any container alert.
- Email, chat and the phone hear it as `container_job_failed` (warning, Containers screen). The phone app shows it with its title; no app update is needed.

### Under the hood
- `adminpanel-docker`: the read-only verbs `runs ID` and `runlog ID RUN` (added to its sudo rule), and `health` now lists the jobs with how their last run ended.
- `containers.py`: `GET /api/containers/runs` and `/api/containers/runlog`, for anyone who may look.
- `containerhealth.py`: the job alert, and `job_units()`, which `alerts.py` uses to leave out the failed-unit alert. `mobileevents.py`: `container_job_failed`.
- `static/page/container.js`: the Runs tab.
- New test: `tests/test_job_runs.py`.

---

## v7.9.28: Recreate from the phone (2026-12-13)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.28_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Recreate from the phone
The phone app (0.59.0) can now **Recreate** a container with the newest version of its image, as the web panel's Recreate does. Before, it could only show that a newer image was waiting.

- **Who:** administrators on a full phone (capability `container_recreate`), as on the web, where Recreate is for administrators only.
- **Starting it:** `POST /api/mobile/v1/containers/{id}/recreate` starts the web's own Recreate job. It needs an Idempotency-Key, so a retry after a dropped connection does not start a second one.
- **Following it:** the phone follows the job at `GET /api/mobile/v1/containers/jobs/{job}`: its last 40 lines, then the new container's id, or `unchanged` when there was no newer image.
- **Stack containers:** a container of a Compose stack gets a 409 that names its stack, since the stack's Update is how it gets a new image. Nothing is started.
- **Audit:** the audit log records `phone_container_recreate` with the phone, as well as the job's own `container_recreate` entry.

Everything 7.9.26 added for containers on a schedule applies here too: a waiting job is made again without being started, and one in the middle of its run is refused.

### Under the hood
- `mobilecontainers.py`: `recreate()` and `recreate_job()`. `mobileapi.py`: the feature and capability `container_recreate`. The contract (`docs/mobile-api-v1.md`, section 35) describes both.
- New test: `tests/test_mobile_container_recreate.py`. It runs the real Recreate worker with a stand-in for the helper, and records the answers the app's tests read (`*_7928`).

---

## v7.9.27: History and schedules on the phone (2026-12-13)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.27_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: history and schedules on the phone
The phone app (0.58.0) shows a container's **History** and its **schedule**. This release gives it what it needs.

**History:** `GET /api/mobile/v1/containers/{id}/history?rng=1h|6h|24h|7d` answers with what the web's History tab draws (7.9.23):
- CPU (a share of the whole server), memory and network in and out, one reading a minute, averaged for the longer ranges;
- the memory limit, and the highest CPU and memory in that time;
- gaps as nulls, so the app draws a break and never makes up a value.

Anyone who may view can read it.

**Schedules:** the container list and a container's details give `schedule` for a container that runs on a schedule (7.9.24): when it runs, its next run, its last run and how it ended, and whether it is running now. The phone shows such a container as **Waiting** between runs, not as stopped.

**Change or end a schedule from the phone:** `POST /api/mobile/v1/containers/{id}/schedule`, the web's **Change schedule**. It is for administrators on a full phone (capability `container_schedule`), needs an Idempotency-Key, and is recorded in the audit log with the phone. systemd checks the time; a time it does not understand comes back in its own words.

The contract (`docs/mobile-api-v1.md`, section 35) describes all three, and the 7.9.25 `open` field too.

### Under the hood
- `mobilecontainers.py`: `_sched()`, `history()` and `set_schedule()`. `mobileapi.py`: the features `container_history` and `container_schedule`, and the capability `container_schedule`.
- New test: `tests/test_mobile_container_history.py`, with real phone tokens. It also records the answers the app's tests read (`*_7927`).

---

## v7.9.26: Updates for containers on a schedule (2026-12-13)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.26_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: updates for containers on a schedule
Containers that run on a schedule (7.9.24) now work with **Recreate** and **automatic updates**.

**Before:** Recreate made a waiting job again with `docker run`, then stopped it, so the job ran for a moment outside its schedule. Recreate during a job's run cut the run off. Automatic updates skipped every job each day as "not running".

**Now:**
- **A job waiting for its next run** is made again from the newer image without being started. Its schedule stays as it was, and the next run uses the new image. Automatic updates do not watch it, as there is nothing running to watch.
- **A job in the middle of its run** is left alone. Recreate says so, and nothing is downloaded or changed. An automatic update skips it that day, with the reason in its history.
- **Podman:** a job on a schedule is a service, and it is never restarted for an update. The new image is downloaded, and its next run uses it.
- **Any stopped container** (not only a job) is made again with `docker create`, so Recreate no longer starts its command for a moment.

On the Containers page, the automatic-updates form marks jobs "(on a schedule: updated between its runs)". The Recreate prompt on a job's page says what happens to it.

### Under the hood
- `adminpanel-docker`: `recreate` and `autoupdate` know containers on a schedule; a stopped container is made with `create`; new `sched_name()` (also used by `schedule`).
- `autoupdate.py`: `plan()` takes a job between runs and skips one during a run.
- `static/page/container.js` and `static/page/containers.js`: the prompt and the form label.
- New test: `tests/test_schedule_updates.py`. `tests/test_container_page.py` now expects `create` for a stopped container.

---

## v7.9.25: Open buttons in the phone app (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.25_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Open buttons in the phone app
The phone app (0.57.0) gets the same **Open** buttons for containers as the web panel's Containers page. The panel works out the buttons, so the web and the phone always agree.

**What the panel sends:** the container list and a container's details now give `open` for each running container: one `{port, host, scheme, vpn}` for each published TCP port.
- **A port on all addresses:** `host` is empty, and the phone opens it at the address it reaches the panel at.
- **A port on the Quick VPN only:** it opens at the VPN address, marked (VPN).
- **A port on 127.0.0.1 only:** it has no button, because the phone cannot reach it.
- **https or http:** https for container ports 443, 8443 and 9443 (not code-server's 8443), else http.

A stopped container has no buttons. An older app ignores the new field.

### Under the hood
- `mobilecontainers.py`: `open_links()` (the same rules as `theme.js` `apOpenLinks`), in `GET /api/mobile/v1/containers` and `GET /api/mobile/v1/containers/{id}`.
- New test: `tests/test_mobile_open_links.py`. It also wrote the answer that the app's own test uses (`containers_list_7925`).

---

## v7.9.24: Containers on a schedule (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.24_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: containers that run on a schedule
The Run form on the Containers page has a new **When** choice, for jobs such as a backup, a cleanup or a report. It can stay **Start now, and keep it running** (as before), or run on a schedule:
- every hour;
- every day at a time;
- every week on a day, at a time;
- any systemd calendar time, such as `Mon..Fri *-*-* 18:00:00`.

**How a scheduled container runs:**
- **Not started now:** the container is made, but not started. A systemd timer, `ap-NAME.timer`, starts it at those times, and it runs until it finishes.
- **Missed runs:** a run missed while the server was off happens when it is back.
- **Never restarted:** its restart policy is Never, because a job that finished should not start again.
- **One unit per engine:**
  - With **Docker**, the timer starts a small unit (`ap-NAME.service`) that runs `docker start -a NAME`, so the run's exit code is the unit's.
  - With **Podman**, the timer starts the container's own Quadlet service (7.9.17), which is not started at boot.

**In the list** such a container is **Waiting** between runs, with a **Scheduled** tag, the time of the next run, and how the last one ended (ok, or failed with its exit code). **Start** runs it once at once.

**On its details page** the schedule is shown. Administrators can **Change schedule**, or type `off` to end it; the container stays, and Start still runs it.

**Remove** also removes its timer and unit.

**Checks:** systemd checks every schedule (`systemd-analyze calendar`), and it is saved in systemd's own words. A time systemd does not understand is refused before anything is made.

### Under the hood
- `adminpanel-docker`: `run` takes `"schedule"`. The new command `schedule ID TIME|off` changes or ends one. `list` and `inspect` give each container's `schedule` (calendar, next, last, last_ok, exit code).
- `containers.py`: `RunSpec.schedule` and `POST /api/containers/schedule` (administrators only, audited). The sudo rule allows it.
- New test: `tests/test_container_schedule.py`. The Podman path also ran against real Podman 4.9.3 with Quadlet's own generated unit: made, not started, run once by Start, changed, refused, removed.

---

## v7.9.23: Container resource history (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.23_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a container's resource history
A container's details page has a new tab, **History**, with graphs of the container's last hour, 6 hours, 24 hours or 7 days:
- **CPU**, as a share of the whole machine;
- **Memory**, drawn against the container's memory limit when it has one;
- **Network**, in and out.

Next to the range it shows the highest memory and CPU use in that time. A container without a memory limit gets a suggested limit (half as much again as its highest use), to set on its Settings tab.

**How it is recorded:**
- **Once a minute:** the container alerts already look at every running container once a minute. That same sample is now also kept, so there is no extra `docker stats`. It is taken even when the container alerts are off.
- **Seven days:** each running container gets a row a minute in the panel database, kept for seven days.
- **By name:** a container that is recreated, updated, or restarted by its service goes on in the same graphs.
- **Real gaps:** while a container or the panel is stopped, nothing is recorded, and the graphs show a gap.
- **No negative rates:** network is recorded as the container's running totals, and the graphs show the rate between two samples. A container that started again (its totals back to zero) starts a new line, never a negative rate.

The graphs are the Overview's own graphs, so they look and behave the same: hover for values, and the same ranges.

### Under the hood
- New module `containerhistory.py` (`/api/containers/history?name=&rng=`), table `container_metrics`. `containerhealth.sample()` writes to it, and now samples always; its alerts still follow their own switch.
- `static/page/history.js` became `window.apHistory({...})`, used by the Overview (unchanged) and the container's History tab. Its styles moved to `app.css`.
- New test: `tests/test_container_history.py`.

---

## v7.9.22: Approvals in the web panel (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.22_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Approvals in the web panel
Some actions asked for from the phone app run only when a second administrator agrees: a reboot or shutdown, and, if an administrator chooses, installing updates or running a backup. Until now that second administrator could approve only in their own phone app, so a request could wait unseen until it expired. Accounts now has an **Approvals** tab, also linked from Panel access under Phones. It has the same rules as the phone app.

- **Waiting:** each request shows what it is, who asked, their note and the time left.
  - A second administrator can **Approve** it, which runs it at once under their name, or **Reject** it.
  - The person who asked can **Cancel** it. Nobody can approve their own request, and the page says so.
  - The page refreshes every few seconds while something is waiting.
- **Policy:** whether installing updates and running a backup from a phone need an approval. Only administrators can change it.
- **Recent:** the last requests and how each ended.

**An alert too:** a waiting request is now also an alert, "Reboot NAME waits for a second administrator", with a link to the page. If email or chat alerts are set up, the second administrator hears of it while the request is still valid.

Actions done in the web panel itself still never need an approval.

### Fixed: Open buttons for container ports on the Quick VPN
A container whose port is on the VPN only, such as code-server on RHEL, had no Open button. Its port is published on 127.0.0.1, and the panel's VPN forwarder passes it on, but the Open buttons (7.9.15) skipped every 127.0.0.1 port, because the browser cannot reach it there.
- **The VPN address:** the Containers page now knows which ports the Quick VPN passes on, so such a port gets **Open PORT (VPN)**, which opens at the VPN address.
- **http for code-server:** code-server's port 8443 is plain http, so its button uses http. Port 8443 of other images stays https.
- **Everyone:** these buttons now show for operators and viewers too, not only administrators.

### Under the hood
- The page uses the phone app's own API (`/api/mobile/v1/approvals`) from the browser, with an Idempotency-Key per action, so a double click runs an action once. The audit log records `via: browser`.
- `mobileapprovals.alerts()` feeds the new `approval_alerts()` in `alerts.py`.
- New page `static/approvals.html` with `static/page/approvals.js`. An Approvals tab is added to every Accounts page.
- `theme.js`: `apOpenLinks(ports, {vpn, image})`. The Containers page reads the VPN ports for everyone and draws again when they arrive.
- New test: `tests/test_web_approvals.py`. `tests/test_open_ports.py` covers ports on the VPN.

---

## v7.9.21: File manager downloads and a real SSH server test (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.21_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### File manager: faster downloads, and a test against a real SSH server
7.9.20 fixed folder listing with Kali's OpenSSH 10. This release goes over the File manager's other ways of talking to the SSH server.

- **Downloads are about six times faster.** Each SFTP session now has a 16 MB window instead of paramiko's 2 MB, so a download no longer stops to wait for window updates. Downloads now read the file plainly, one request after another, instead of sending 32 requests at once. The SSH server is this machine, so a request costs no network round trip, and nothing is left unanswered if a download stops early. Measured here: about 4 MB/s before, about 27 MB/s now.
- **A new test runs the whole File manager against a real SSH server** before each release, with OpenSSH's own `sftp-server` and with `internal-sftp`. It starts its own `sshd` on a free local port, for the account that runs the test. Every step has a time limit, so a hang fails the test instead of stalling it. The steps:
  - listing a folder of 700 files;
  - a new folder and a new file;
  - opening and saving text;
  - a 6 MB upload, and the download compared byte for byte;
  - a download link, rename, permissions, copy and move;
  - a link to a folder, a folder's size, and delete;
  - a missing folder;
  - using the connection again afterwards.
  
  Where `sshd` is not installed, the test says so and passes.

### Under the hood
- `fs.py`: `SFTP_WINDOW` (16 MB) is passed to `open_channel()` by `new_sftp()`; `_stream()` no longer uses `prefetch()`.
- New test: `tests/test_fs_real_sshd.py`. `tests/test_fs_sessions.py` follows the new `open_session` argument.

---

## v7.9.20: The SELinux page (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.20_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the SELinux page
On Fedora, RHEL, AlmaLinux and Rocky Linux, the Firewall page has a new tab, **SELinux**. When SELinux refuses something, the program usually just says "permission denied", and finding out why means `ausearch`, `audit2why` and `semanage` on the command line. This page does that for you, in four parts.

**Mode.** It shows whether SELinux is Enforcing, Permissive or Disabled, and which mode it uses at boot.
- **Permissive until reboot:** SELinux then only reports what it would refuse. Use it briefly to see whether SELinux is what stops a program, then press **Enforcing**.
- The page never turns SELinux off and never changes the mode at boot.

**What the panel needs.** It checks four things the panel relies on, each with a fix button:
- the web server may pass requests on to the panel (`httpd_can_network_connect`);
- container ports on the Quick VPN may be forwarded (the two `systemd_socket_proxyd` switches);
- the panel's port is a web port (`http_port_t`);
- the Quick VPN's keys may be read by systemd-networkd (`etc_t`).

**Folders containers use.** It lists every folder of this server that a container uses, with its label.
- A folder without the container label gets a **Label for containers** button. The label is kept, also after a full relabel of the system (`semanage fcontext`, then `restorecon`).
- System folders, and a home folder itself, are never relabelled.

**Refused lately.** It shows what SELinux refused in the last day or two, from the audit log, or from the kernel log when auditd is not running.
- The same refusal is counted, not repeated.
- Each one is explained in plain words, with the full path where the log has it, and the log line itself for the curious.
- **Known cases point to their fix:** a container refused its folder, the VPN forwarder refused its port, the forwarder stuck in `init_t`, nginx refused a connection.
- **Anything else** gets SELinux's own advice (`audit2why`). When that advice is a switch, there is a **Turn on** button, which asks first and says that a switch allows more than the one case.

Changing anything on the page is for administrators, and is recorded in the audit log. On Debian and Ubuntu, which use AppArmor, the tab is hidden.

**Packages:** the .rpm now also recommends `audit`, for `ausearch`. The self-check says when `audit` or `policycoreutils-python-utils` is missing.

### Fixed: the File manager on Kali (newer OpenSSH)
On Kali the File manager showed an empty folder and "The operation failed (it may already exist, or a folder may not be empty)", and sometimes waited until it gave up.
- **The cause:** the panel listed a folder with paramiko's `listdir_iter`. That sends 50 reading requests at once, and at the end of the folder leaves the other answers unread. With OpenSSH 10's SFTP server it then waited forever, and the next request on that connection read a leftover answer.
- **The fix:** a folder is now read one request at a time, which works with every SFTP server. It still copes with a folder of millions of files, and the folder is closed again even when listing stops early.
- **Better errors:** when an SFTP request fails, the message now gives the SSH server's own words, and the panel's log records the error.

### Under the hood
- New root helper `adminpanel-selinux` (`status`, `fix ITEM`, `switch NAME on|off`, `relabel PATH`, `mode enforcing|permissive`, `check`), with its own sudo rule. It runs only fixed programs (`getsebool`, `setsebool -P`, `semanage`, `restorecon`, `setenforce`, `ausearch`, `audit2why`). `relabel` accepts only a folder that a container uses.
- New module `selinuxpage.py` (`/api/selinux`). It is named so that it never hides the system's own `selinux` Python module.
- Page `static/selinux.html` and `static/page/selinux.js`, as a tab beside Firewall.
- `fs.py`: `iter_dir()` replaces `listdir_iter`, and `fail()` logs the error.
- New tests: `tests/test_fs_listing.py`, and `tests/test_selinux_page.py`, with the denials a RHEL 10 server really logged while code-server was set up with a VPN port.

---

## v7.9.19: Make an existing container a service (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.19_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Make it a service
On a server with Podman 4.5 or newer, a container's details page has a new button, **Make it a service** (for administrators). It turns a container you already have, such as one made before 7.9.17, into the systemd service `ap-NAME.service`, the same as ticking **Run it as a system service** in the Run form. You don't have to remove the container and run it again.

**What it keeps:** the same name, image, ports, folders, volumes, variables, limits, network and health check. It uses Recreate's checks, so it refuses what Recreate would refuse (a container from Compose, too, because Compose runs it).

**Restart policy:** if it was **Never**, it becomes "restart unless stopped", so the service starts it at boot and restarts it. You can change that in its Settings.

**How it goes:**
1. The container is stopped and set aside.
2. The service is made and started.
3. Only when the service runs is the old container removed. Its volumes are kept.

**If the service does not start**, its file is removed, and the container gets its name back and is started again, as it was. The message gives the last lines of the service's journal.

**A stopped container** becomes a stopped service. Start it when you want it.

The panel's audit log records who made a container a service.

### Under the hood
- `adminpanel-docker make-service ID BY` (`cmd_make_service()`): uses `spec_from()` and `quadlet_text()`, with the same put-back as Recreate. `inspect` gives `can_service`.
- `containers.py`: `POST /api/containers/make-service` runs it as a job (administrators only), with the audit entry `container_make_service`. The sudo rule allows it.
- `static/page/container.js`: the button. Recreate and Make it a service share one job view.
- New test: `tests/test_make_service.py`. The same code also ran against real Podman 4.9.3 with Quadlet's own generated unit. The new container had the same settings, health check, volume and network, and a variable with `$` and `%` arrived exactly. The put-back gave the same container, running, with the same id.

---

## v7.9.18: Health checks, service alerts, Recreate with Podman (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.18_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a health check of the container's own
Until now a container had a health check only if its image came with one. The Run form on the Containers page now has a **Health check** section:
- **It answers on http://localhost:PORT**: the web app inside the container answers (needs curl or wget in the image).
- **It listens on a port**: something listens on that port inside the container (needs nc or bash).
- **A command of my own**: any shell command, such as `pg_isready -U postgres`. Exit code 0 means healthy.

You also choose how often it runs, after how many failures in a row the container is unhealthy, and how long to wait after a start. The port is filled in from the first published port. It works with Docker and Podman, and for containers that run as services (7.9.17). The list then shows **Up** or **Unhealthy**, the details page shows the check, and the Alerts page tells you when the container turns unhealthy (by email, chat or phone, as set there).

**Recreate and automatic updates** now carry a health check over, whether it came from the Run form or from `docker run --health-cmd`. Before, a container with a health check of its own could not be recreated from the panel.

### New: alerts for container services
- **Restarts:** systemd restarts a service (7.9.17) by making a new container, so the container's own restart count stays 0. The container alerts now add up systemd's restarts, so a service that keeps restarting is reported as **keeps restarting**, even between two containers.
- **Failed services:** a service that systemd gave up on has no container left. It is now reported as **NAME is down: its service failed**, with its exit code and the command that shows its log. The phone hears of it as a stopped container. Muting works for these, as for other containers.

### Fixed: Recreate and automatic updates with Podman
Podman fills in several settings by itself on every container, and Recreate took them for settings that it could not carry over. So it refused every Podman container ("a process limit; the runtime oci; its own working folder; its own stop signal; its own stop timeout; more than one network"), and automatic updates never ran. These settings are now told apart from real ones:
- the process limit (2048) and `/dev/shm` size;
- the runtime `oci`, the working folder `/`, the stop signal 15 and the stop timeout of 10 seconds;
- the variables `container`, `HOSTNAME`, `HOME` and the default `PATH`;
- the network mode `bridge`, which Podman reports for each of its own networks.

A real process limit or a second network still counts.

### Under the hood
- `adminpanel-docker`:
  - `health_args()` checks a description's `health` and gives Docker's flags.
  - `health_spec()` turns a `CMD-SHELL` health check back into a description.
  - `health_view()` is for the details page.
  - `svc_health()` gives each service's ActiveState, SubState, NRestarts and exit code, in `health`.
  - `PODMAN_DEFAULTS` is used in `spec_from()`.
- `containerhealth.py`: services are merged into the restart history, and failed services are reported on their own.
- `containers.py`: `RunSpec.health`.
- New test: `tests/test_container_healthchecks.py`. It uses Podman 4.9.3's own inspect output. The health check, and Recreate of a Podman container with its health check, port, volume and network, were also run against real Podman.

---

## v7.9.17: Podman containers as services (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.17_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Podman containers as systemd services
On a server with Podman 4.5 or newer (RHEL, AlmaLinux and Rocky Linux 9 and 10, Fedora), the Run form on the Containers page has a new box, **Run it as a system service**, ticked by default. Such a container is run by systemd through Podman's Quadlet, the way Red Hat recommends:
- **At boot:** systemd starts it at boot (unless its restart policy is Never), and restarts it as its restart policy says. Before, a restart policy under Podman depended on `podman-restart.service`.
- **Its own service:** it is called `ap-NAME.service`, from the file `/etc/containers/systemd/ap-NAME.container`. The `ap-` keeps it apart from the system's own services. The file is readable by root only, because it holds the container's variables.
- **Outside the panel:** the container is started by systemd, not by the panel, so the panel's own sandbox never gets in its way.

**On the Containers page** such a container has a **Service** tag, and everything works as before, through systemd:
- **Start, Stop and Restart** start, stop and restart the service.
- **A stopped service** is still listed: Podman removes the container when its service stops, so the panel lists the service itself. Its details come from the service's file, and its log from the journal.
- **Remove** stops the service and deletes its file. Volumes and folders are kept, as with any container.
- **Limits and restart policy** are written into the service, so they stay after a restart or a reboot. Memory and CPUs also change at once on the running container.
- **Recreate and automatic updates** download the newer image and restart the service with it. If an automatic update's new container does not stay up, the old image is put back under its name and the service is restarted with it.

**If a service does not start**, the message gives the last lines of its journal, and nothing is left behind.

**The self-check** says whether containers can run as services, and names any of the panel's container services that failed.

Untick the box for a container that should be an ordinary one, as before. Docker servers are unchanged.

### Under the hood
- `adminpanel-docker`: `quadlet_text()` writes the `.container` file from the same checked arguments as `docker run` (`build_run()`). Values go into `PodmanArgs=` and `Exec=` with `$` and `%` doubled, because systemd would otherwise expand them; every value reads back exactly. The description is kept on a `# adminpanel-spec:` line, so changes rewrite the file. A stopped service is listed with the id `sha256("adminpanel-service:" + unit)`, which `known()` accepts, so the panel's routes need no new kind of id. `run` takes `"service": true`.
- `containers.py`: `RunSpec.service`. The Run form, the list and the details page show it.
- `adminpanel-selfcheck`: Quadlet and failed container services.
- New test: `tests/test_podman_services.py`. It checks the file, systemd's reading of every value, and the helper's start, stop, remove, limits and listing with stand-ins. The same code was also run against real Podman 4.9.3 with Quadlet's own generated units.

---

## v7.9.16: Containers and SELinux, File manager time limits (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.16_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: containers and SELinux (RHEL, Fedora, AlmaLinux, Rocky Linux)
The first container started from the panel on RHEL 10, code-server with a folder and a port on the VPN, ran into SELinux twice.

**Folders.** SELinux refused the container its folder (`denied { write } ... container_t ... var_t`), so code-server failed with "permission denied" on everything in `/config`. On a system where SELinux is enforcing, folder mounts from the Run form are now relabelled for containers: Podman's `relabel=shared`, Docker's `-v ...:z`. The label is shared, so two containers can use the same folder. A home folder itself (like `/home/kali`) is never relabelled, because sshd must still read its `.ssh`; a folder inside it is. Podman's storage, `/var/lib/containers`, and the panel account's home are now refused as mounts, like Docker's own folders already were.

**VPN ports.** SELinux refused the forwarder that puts a container's port on the Quick VPN (`denied { name_bind } ... systemd_socket_proxyd_t`): `systemd-socket-proxyd` may only use a few ports. On SELinux systems the panel now turns on the two booleans RHEL provides for this, `systemd_socket_proxyd_bind_any` and `systemd_socket_proxyd_connect_any`, kept after a reboot. Only the panel's VPN port units run that forwarder here.

That was not yet enough: the forwarder then stayed in SELinux's general `init_t` domain, which may not connect to the container (`denied { name_connect } ... init_t`). Its unit used `DynamicUser` and other sandbox options that switch on "no new privileges", and with that set SELinux does not move a program into its own domain. On SELinux systems the forwarder now runs as its own system account, `adminpanel-vpnfwd`, without those options, so it runs in `systemd_socket_proxyd_t`, the domain made for it, and that domain confines it. Its file-system sandbox (`ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`) stays. Ubuntu and Debian keep the unit exactly as before.

**On update** the package rewrites the VPN ports you already have this way and restarts their forwarders. If you made the drop-in `adminpanel-vpnport-PORT.service.d/selinux.conf` by hand (`DynamicUser=no`, `User=nobody` ...), it is removed, because the new unit does the same. A drop-in with other settings is left alone.

- **A clearer error:** if listening still fails, the message now gives systemd's own reason instead of "See journalctl -xe", and on an SELinux system says how to see what SELinux refused.
- **Readable unit files:** the VPN ports' unit files are no longer root-only, which systemd warned about on every start.
- **The self-check** reports when VPN ports exist but SELinux would keep their forwarder from its ports, with the command that fixes it.
- **Removal** also removes the `adminpanel-vpnfwd` account.

**Already set up by hand?** If you labelled a folder with `semanage fcontext ... container_file_t`, or set the two booleans yourself, that stays as it is and keeps working.

### Fixed: File manager "Request failed (504)"
On Kali the File manager could again stop with "Request failed (504)" (nginx gave up), after its SSH connection went quiet.
- **Opening a session** on the connection now gives up after 15 seconds. Before, it had no limit at all (paramiko's own is an hour), so nginx answered 504 first.
- **Each file request** now gives up after 25 seconds, not 60. 60 was exactly nginx's own limit, so nginx's 504 came before the panel's message.
- **Either way** the panel now answers "The SSH connection stopped answering. Connect again.", and Connect makes a new connection.
- **Long jobs:** copying, moving or deleting a large folder, and adding up a folder's size, may take up to 15 minutes. nginx waits that long for these, and the package updates its nginx snippet on update too.

### Under the hood
- `adminpanel-docker`: `selinux_enforcing()` and `relabel_ok()`; `build_run()` relabels folder mounts.
- `adminpanel-vpnports`: `selinux_proxyd()`, unit files 0644, and systemd's reason in the error; `service_text()` writes the SELinux variant, `ensure_user()` makes `adminpanel-vpnfwd`, and the new `upgrade` command, run by the package, rewrites existing units.
- `fs.py`: `open_channel()` and `new_sftp()` open sessions through the transport with `OPEN_TIMEOUT`; `IO_TIMEOUT` 25; `run()` 840 s.
- nginx `adminpanel-upload.conf`: `/api/fs/(copy|move|delete|info)` with 900 s; postinst and post.sh refresh the snippet (checked with `nginx -t`, the old one put back if it fails).
- `adminpanel-selfcheck`: the two booleans, in its SELinux part.
- New test: `tests/test_selinux_containers.py`. `tests/test_fs_sessions.py` covers the session time limits; `tests/test_fs_links.py` follows the new SFTP opening.

---

## v7.9.15: The File manager stuck on Connect again (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.15_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the File manager stuck on "Connect again"
On Kali, a folder first waited until nginx gave up ("Request failed (504)"). After that, every folder said "Not connected as that account. Connect again.", and connecting again did not help. Only restarting the panel did.

The panel keeps one SSH connection per account, and each listing, download or command opens a session on it. OpenSSH allows only so many sessions on one connection (`MaxSessions`, 10 by default). A request that hung kept its session, and once the limit was reached sshd refused every new one ("Secsh channel open FAILED: open failed: Connect failed" in the panel's log). The panel said "Connect again", but kept that full connection, so Connect handed the same one back.

- **A connection that refuses a session, has dropped, or stops answering** is now closed and forgotten, so Connect makes a fresh one. The message says which: "The SSH server refused another session on this connection, so it was closed. Connect again." or "The SSH connection stopped answering. Connect again."
- **No more waits until a 504:** file transfers and commands over that connection give up after 60 seconds, so a hung request no longer holds a session.
- **Commands** (free space, folder sizes and the rest) always close their session, including when they fail or time out.

### Under the hood
- `fs.py`: `drop()` and `BROKEN`; `sftp_for()`, `run()` and downloads close and forget a connection on a refused channel, a dropped connection or a timeout; `IO_TIMEOUT = 60` on every SFTP channel; `run()` closes its channel in `finally`.
- New test: `tests/test_fs_sessions.py`. It was also run here against a real OpenSSH server with `MaxSessions 3` and three sessions left open. The old code gave the log line from Kali and kept the full connection; the new code closed it.

---

## v7.9.14: Stacks with Podman, and starting containers fixed (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.14_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: starting containers with Podman (7.9.13's fix did not work)
7.9.13 ran Podman's container commands through `systemd-run --pipe`, to get them out of the panel's sandbox. On RHEL 10 that failed with "Failed to start transient service unit: Connection reset by peer". It could not be tested before release, because the test machine runs without systemd.

They now go to **Podman's own API service** instead (`podman --url unix:///run/podman/podman.sock`, the service `podman.socket` starts on demand). That is Podman's equivalent of Docker's daemon: a service of its own, outside the panel's sandbox, and the same route Stacks use below. Run, start, stop, restart, remove, limits, the console and pulling all go there; reads still run directly. The panel turns `podman.socket` on the first time it needs it. Tested here against a real Podman API service: run (a port, a volume, a variable, a memory limit, a restart policy), stop, start, restart, exec, update, logs and remove.

### New: Stacks and the Compose page work with Podman
The third step of Podman support. On a server with Podman and no Docker, Stacks use **Docker Compose's own program**, talking to Podman's Docker-compatible socket. That is the combination Red Hat supports, and it keeps everything Stacks rely on: the JSON check of each compose file before it is saved and deployed, `compose ls`, and the containers' usual Compose labels. Podman's own service creates the containers, outside the panel's sandbox.

- **Getting Docker Compose:** it is not in RHEL's or EPEL's repositories. On RHEL, AlmaLinux and Rocky Linux, the page shows the two commands that add Docker's repository and install only `docker-compose-plugin`, not Docker itself. On Fedora it is a button (`docker-compose`).
- **Podman's socket** (`podman.socket`) is turned on the first time a stack needs it.
- **The safety check** refuses `podman.sock` and `/run/podman` the way it refuses `docker.sock`: whoever holds that socket controls every container. It also refuses Podman's storage, `/var/lib/containers`, as it refuses `/var/lib/docker`.
- **The Compose page** shows published ports on Podman too. Podman's API leaves the address out, so the panel takes them from Compose's own list of published ports.

Every Stacks and Compose page action works: save, check, deploy, the list, logs, start, stop, restart, down and delete.

### Smaller changes
- **The Run form** names the engine's own default network ("Podman's default (podman)" on Podman), and no longer calls every volume a Docker volume.
- **Messages:** on a Podman server, the Docker cleanup page is now the only one that says it still needs Docker.

### Under the hood
- `adminpanel-docker`: `engine_cmd()` sends Podman's changing commands to its API service with `--url`, and turns on `podman.socket` when needed; `systemd-run` is gone. `tests/test_podman.py` checks which commands go there.
- `adminpanel-stacks`, `adminpanel-compose`: choose the engine as `adminpanel-docker` does. With Podman, `compose ...` runs Docker Compose's program with `DOCKER_HOST=unix:///run/podman/podman.sock`, and `ps` asks for its fields by name. Labels are read as text or as a map.
- New test: `tests/test_podman_stacks.py`, with real Docker Compose 5.7.1 and Podman 4.9.3 output. The two helpers also ran here against both programs: a stack was saved, deployed, listed, restarted, taken down and deleted, and the refusals were checked.

---

## v7.9.13: Starting containers with Podman (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.13_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: starting containers with Podman
On RHEL 10, starting a container from the Containers page failed with "creating network namespace ... unshare network namespace: operation not permitted".

The panel's service runs with extra hardening (`RestrictNamespaces`, `ProtectHostname`, `ProtectControlGroups` and more), and every program it starts inherits it, sudo and root included. Docker never ran into this, because its own service creates containers. Podman has no service of its own: the command itself makes the container's namespaces and cgroups, and the hardening forbids exactly that.

Now, on Podman, every command that changes a container runs as a short service of its own through `systemd-run`, outside the panel's sandbox, as Docker's service does: run, start, stop, restart, remove, update, the console and pulling images. The panel's hardening stays as it is, and the commands that only read (the list, details, logs, stats) still run directly. A container's own monitor process (conmon) is never stopped with that short service. With Docker, nothing changes.

### Under the hood
- `adminpanel-docker`: `engine_cmd()` builds the command line. On Podman, anything that is not a read goes through `systemd-run --quiet --wait --collect --pipe --service-type=exec -p KillMode=process` (`--pty` for the console), with the helper's PATH.
- `tests/test_podman.py` checks which commands go through `systemd-run` and which do not, with a stand-in that records how it was called.

---

## v7.9.12: Images, Volumes and Networks with Podman (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.12_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Images, Volumes and Networks pages work with Podman
The second step after 7.9.11's Containers page. On a server with Podman and no Docker (RHEL, AlmaLinux and Rocky Linux, usually):

- **Images:** the list with sizes, digests and the containers that use each image; details; remove (still refused while any container, even a stopped one, uses the image); and both kinds of prune.
- **Volumes:** the list with sizes, links, who made each one and the containers that use it; create; remove. Podman refuses JSON for its disk use per volume, so the panel reads its table. Its container list shows where volumes are mounted rather than their names, so the names come from each container's own mounts.
- **Networks:** the list with address ranges, gateways and the containers on each one; create (with an address range and "internal"); remove. Podman's network details have their own layout and do not list containers, so the panel builds both. Podman's default network, `podman`, counts as built in like Docker's `bridge` and can never be removed. A network that any container names, even a stopped one, is never removed.

The Stacks and Docker cleanup pages still need Docker. On a Podman server they say so, and the self-check says which pages Podman runs.

### Under the hood
- `adminpanel-images`, `adminpanel-volumes`, `adminpanel-dnetworks`: choose the engine as `adminpanel-docker` does (7.9.11), and give Podman `/usr/sbin`. Each has small translations that only run with Podman.
- Two messages no longer say Docker where either engine is meant.
- New test: `tests/test_podman_pages.py`, with more real Podman 4.9.3 output in `tests/fixtures/podman`. The three helpers were also run here against a real Podman 4.9.3: every list, plus creating and removing volumes and networks, the refusals (in use, built in, an overlapping range, an image in use) and prune.

---

## v7.9.11: The Containers page with Podman (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.11_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Containers page works with Podman
RHEL, AlmaLinux and Rocky Linux ship Podman, not Docker. Until now the Containers page needed Docker from Docker's own repository. Now it works with Podman too: the list with ports, networks and Compose projects, the overview (it says "Podman" and its version), details, health, live CPU and memory use, logs, start, stop and restart, the console, starting a new container, memory and CPU limits, and removing.

- **Which one:** the panel uses Docker when it is installed, and Podman otherwise. It also uses Podman when `/usr/bin/docker` is only the wrapper script from Podman's `podman-docker` package.
- **Short image names** like `nginx` become `docker.io/library/nginx`. Without a registry, Podman would ask which one to use, and a web page cannot answer.
- **After a reboot:** Podman has no service that brings containers back. When a container gets a restart policy, the panel turns on `podman-restart.service`, which does.
- **Changing the restart policy of an existing container** needs Podman 5 (RHEL 9.5 and newer, RHEL 10, Fedora). With Podman 4, the panel says so; memory and CPU limits can still be changed.
- **Installing it:** on RHEL, AlmaLinux and Rocky Linux, the Containers page now offers an Install Podman button (it is in the system's own repositories), with Docker's steps as the other way.
- **Still Docker only, for now:** the Images, Volumes, Networks, Stacks and Docker cleanup pages, and image update checks. On a server with Podman they say so instead of saying Docker is missing. They follow in later versions.

The self-check reports Podman and its version instead of warning that Docker is missing. Both packages now suggest `podman` as well as Docker.

### Fixed along the way
Podman's network program (netavark) runs `iptables` or `nft` from `/usr/sbin`. With the short command path the panel's helper used, every container start after the first failed with "netavark: No such file or directory". With Podman, the helper now includes `/usr/sbin`.

### Under the hood
- `adminpanel-docker`: chooses the engine, asks Podman for `ps` and `stats` fields by name, turns `podman info` into what the overview reads, drops the `/` Docker puts before names in filters, accepts labels as text or as a map, qualifies short image names, and turns on `podman-restart.service`.
- `app.py`: `AP_PKG.podman`. `theme.js`: what the Docker-only pages say on a Podman server, and the Install Podman button.
- New test: `tests/test_podman.py`, with real Podman 4.9.3 output in `tests/fixtures/podman`. The helper was also run here against a real Podman 4.9.3, with real containers: list, overview, stats, health, details, logs, start, stop, restart, run (a port, a volume, a folder, a variable, a memory limit, a restart policy), limits and remove.

---

## v7.9.10: Red Hat Enterprise Linux (2026-12-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.10_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Red Hat Enterprise Linux
The panel was installed on RHEL 10.3 on AWS. The self-check showed 0 failures, with SELinux enforcing. This release adds what that install showed was missing:

- **The logo.** RHEL's `/etc/os-release` names Fedora's icon (`LOGO="fedora-logo-icon"`), which Red Hat's `redhat-logos` package provides with its own mark. AWS's image has only `redhat-logos-httpd`, so the sign-in page showed no logo. The .rpm now recommends `redhat-logos` on RHEL and `centos-logos` on CentOS Stream, each only on its own system. The self-check names the package when the logo is missing.
- **Docker.** RHEL, AlmaLinux, Rocky Linux and CentOS Stream have no Docker in their own repositories (Red Hat ships Podman). On those systems the Containers, Images, Volumes, Networks and Stacks pages no longer offer an Install button that would fail. They show the three commands that add Docker's own repository (`linux/rhel` on RHEL, `linux/centos` on the others), install Docker and start it. Fedora, Ubuntu and Debian keep the button. The panel never adds a third-party repository by itself.
- **The install guide** has a new section 2.4 for RHEL 9 and 10: EPEL from Fedora's site with the number that matches the system, what the "not registered with an entitlement server" message means on a cloud image, CRB, firewalld being off on AWS's images (the security group is the firewall), the logo, Docker, and how to undo a copied `http_proxy=http://hostname:port`. The requirements and the README name RHEL.

### Under the hood
- `app.py`: `AP_PKG` also carries the system's id (`rhel`, `almalinux`...), for a signed-in browser only, as before.
- `static/theme.js`: `apInstallBtn` shows Docker's steps for Docker and the Compose plugin on the RHEL family.
- `packaging/rpm/build-rpm.sh`: `(redhat-logos if redhat-release)` and `(centos-logos if centos-stream-release)`.
- New test: `tests/test_rhel.py`.
- 7.9.10 is the first release with a two-digit last number. Everything that compares versions does so number by number (`sort -V` in the kit tools, tuples in the update check and the Servers page), so 7.9.10 counts as newer than 7.9.9.

---

## v7.9.9: Help for small servers: a swap file (2026-12-11)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.9_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: help for small servers
Installing on a 1 GB AlmaLinux cloud server stopped with just `Killed`. dnf loads the full package lists into memory, and with no swap the kernel stops it. apt can hit the same on very small servers.

- **`sudo adminpanel-setup swap`** adds a 1 GB swap file at `/swapfile` (or `swap 2048` for another size, from 256 to 16384 MB). The file is readable only by root, kept after a restart through `/etc/fstab`, and gets its SELinux label on Fedora and the RHEL family. On Btrfs (Fedora's default) it is made with `btrfs filesystem mkswapfile`. The command checks the free space first. It never overwrites an existing file, and adds nothing when the server already has swap. If the kernel refuses the file, it is removed again.
- **`sudo adminpanel-setup swap show`** shows memory and swap. **`swap off`** removes the swap file again, but only one the panel made.
- **The first-run setup** asks once, on a server with less than 2 GB of memory and no swap, whether to add one. Without a terminal, it only says how.
- **The self-check** warns in the same case, with the command.
- **The install guide** has a new "Small servers: add swap first" section with the commands to run before the package is installed. Its troubleshooting table has a line for `Killed`, and the README links to the section.

### Under the hood
- `adminpanel-setup`: `step_swap`, `offer_swap`, `low_memory`. A failed offer never ends the setup.
- `adminpanel-selfcheck`: memory and swap from `/proc/meminfo` and `/proc/swaps`.
- New test: `tests/test_swap.py` runs the setup's own functions with stand-in system programs: ext4 and Btrfs, the sizes, too little space, an existing file, a refused swapon, removing, the offer and the self-check. The same functions were also run with the real `dd`, `mkswap`, `swapon` and `swapoff` on a scratch file.

---

## v7.9.8: Install buttons for optional programs (2026-12-11)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.8_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: install optional programs with one click
Pages that need an optional program used to say "Run `sudo dnf install -y wireguard-tools` on the server" or "Install the package on the Packages page". They now have an **Install** button. It first shows what will be installed and how much space it takes, and installs only after a second click. The install runs as the same job as the Packages and Software updates pages, so its progress and full output are there too. When the program comes with a service (Docker, fail2ban, systemd-networkd, MariaDB), the button also enables and starts it. Then the page reloads. The command is still shown beside the button, for those who prefer the terminal.

| Page | Button |
|---|---|
| VPN, Quick VPN | Install wireguard-tools; on Fedora and the RHEL family, Install and start systemd-networkd |
| Containers, Images, Volumes, Docker networks, Stacks | Install Docker (`docker.io`, or `moby-engine` on Fedora) and start it; Start docker when it is installed but off; Install the Compose plugin |
| Blocked addresses | Install fail2ban and start it; Start fail2ban |
| Certificate renewal | Install certbot |
| Automatic updates (Ubuntu, Debian) | Install unattended-upgrades |
| Storage | Install smartmontools, lvm2, mdadm, cryptsetup, open-iscsi or multipath-tools; a mail program for RAID alerts |
| Databases | Install MariaDB and start it; Install PostgreSQL (Ubuntu and Debian; on Fedora it needs `postgresql-setup --initdb`, so the command is shown) |
| Hardware | Install dmidecode and the other tools its notes name |
| Shares | Install cifs-utils or nfs-common when a mount says it is missing |

On AlmaLinux and Rocky Linux some programs (systemd-networkd, fail2ban) are only in EPEL. When dnf cannot find one, the button shows dnf's message and offers **Add EPEL first**.

The button uses the same permissions as the Packages page, so an account whose role may not install software is told so. If another install or update is running, it says to wait for it.

### Changed: systemd-networkd can be started from the panel
The Services helper never touched systemd-networkd, because stopping it can cut a server off the network. It can now be started and enabled, so that the VPN page can turn it on. Stopping, disabling and restarting it are still refused.

### Under the hood
- `static/theme.js`: `apInstallBtn(name, {start})`, `apStartBtn(unit)` and `apBanner(text, node)`. A page that redraws with the same message keeps an install that is running.
- `packaging/live/sbin/adminpanel-units`: `START_ONLY = ("systemd-networkd.service",)`.
- Shares: the "not installed" error when mounting gets an Install button for `cifs-utils` or `nfs-common`.
- The pages above, `static/app.css` (`.apinst`).
- New test: `tests/test_install_buttons.py`. The button was also tried in Chromium with the API faked: the plan first, the job, the service started, Add EPEL first, a failed install, a busy job, a viewer, and a redraw.

---

## v7.9.7: sudo works again on systemd before 254 (2026-12-11)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.7_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: pages that change the system on AlmaLinux and Rocky Linux 9, Debian 12 and Ubuntu 22.04
The first install on AlmaLinux 9 showed "Configuration unavailable: sudo: The "no new privileges" flag is set" on the Network page, and every page that changes the system failed the same way. The panel's service runs as its own user with some extra hardening (`LockPersonality`, `ProtectClock`, `RestrictNamespaces` and a few more). systemd 254 and newer apply those without side effects. Older systemd (252 on AlmaLinux and Rocky Linux 9 and on Debian 12, 249 on Ubuntu 22.04) can only apply them by also setting "no new privileges" on the panel, and then `sudo` can never become root.

On those systems the package now adds `/etc/systemd/system/adminpanel.service.d/40-adminpanel-older-systemd.conf`, which turns those options off. The panel still runs as its own user and only listens on 127.0.0.1. On systemd 254 and newer (Ubuntu 24.04, Debian 13, Fedora) nothing changes, and the file is removed if it is there. Removing the package removes it too.

If you added your own drop-in by hand to get past this, you can delete it after updating.

### New in the self-check
It now checks that the running panel does not have "no new privileges" set. If it does, it says how to fix it: reinstall the package on older systemd, or look for extra hardening with `systemctl cat adminpanel`.

### Under the hood
- `packaging/debian/postinst` and `packaging/rpm/post.sh`: the drop-in when `systemctl --version` is below 254, removed otherwise.
- `packaging/debian/postrm` and `packaging/rpm/postun.sh`: remove it with the package.
- `adminpanel-selfcheck`: reads `NoNewPrivs` from the panel's `/proc/PID/status`.
- New test: `tests/test_older_systemd.py`, which also checks that the drop-in covers every such option the unit sets.

---

## v7.9.6: Ubuntu and Debian regression fixes (2026-12-11)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.6_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

7.3.0 to 7.9.5 were mostly about Fedora, but many of them changed code that Ubuntu and Debian use too. This release comes from re-testing those changes on a minimal Ubuntu 24.04 without IPv6. Setup, the self-check, the install hints, Software updates and the busy box, Packages, Free space, Websites and its new reload check, the VPN's clean-up after a failed try, the proxy page, automatic updates, the firewall and the Terminal's new copy and paste (in a real Chromium) all work. It found four things to fix.

### Fixed: setup on a server without IPv6
Some servers have IPv6 switched off. There, nginx cannot start while any site listens on an IPv6 address, and Ubuntu's own `default` site does (`listen [::]:80`). Setup stopped with only nginx's "Address family not supported by protocol". The panel's own site already leaves IPv6 out on such servers; setup now also names the file that listens on `[::]`, and says to remove those lines (or that site) and run setup again.

### Fixed: "Package lists refreshed: unknown" on Debian
The Software updates page reads how old the package lists are from a file that Ubuntu's `update-notifier-common` keeps. Debian, and minimal Ubuntu images, do not have that package, so the age was always unknown. The .deb now adds its own small apt hook (`/etc/apt/apt.conf.d/15adminpanel-update-stamp`), which notes each successful `apt update`, by the panel or by hand. The page uses the newer of the two.

### Fixed: the size of an install or removal on Ubuntu and Debian
Packages shows what an install or removal will do before you start it. On Ubuntu and Debian the size line was always empty, because apt's simulation never prints it. The panel now also asks apt for its summary and stops it before it changes anything.

### Fixed: the VPN's error names the real cause more often
When systemd-networkd cannot make the VPN, the error quotes its reason (7.9.1). It now also recognises "netdev could not be created", and still says to check the WireGuard kernel module when the reason is "Operation not supported".

### Under the hood
- `packaging/files/usr/sbin/adminpanel-setup`: the IPv6 hint when `nginx -t` fails.
- `packaging/files/etc/apt/apt.conf.d/15adminpanel-update-stamp` (a conffile; not in the .rpm); `updates.py` reads `STAMPS`.
- `packages.py`: the apt plan's size from `apt-get --assume-no` (no lock, nothing changed).
- `adminpanel-net`: `networkd_reason()` matches "could not".
- New test: `tests/test_debian_regress.py`.

---

## v7.9.5: The right logo package (2026-12-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.5_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the right logo package on Fedora, AlmaLinux and Rocky Linux
7.9.4 asked for the logo package by the name they all share, `system-logos`. That name is also met by `generic-logos`, which has no distribution's logo, so dnf could pick that one instead. The .rpm now names each system's own package: `fedora-logos` on Fedora, `almalinux-logos` on AlmaLinux and `rocky-logos` on Rocky Linux.

On a Fedora 45 server the only logo package was `fedora-logos-httpd` (the web server's test page), so there were no logo files to show. `sudo dnf upgrade --refresh adminpanel` now installs `fedora-logos`; then `sudo systemctl restart adminpanel` once, and the logo shows on the sign-in page and in the menu.

### Under the hood
- `packaging/rpm/build-rpm.sh`: `Recommends: (fedora-logos if fedora-release-common)`, `(almalinux-logos if almalinux-release)`, `(rocky-logos if rocky-release)`.
- `tests/test_rpm_python.py` checks them.

---

## v7.9.4: Distribution logo on Fedora, AlmaLinux and Rocky Linux (2026-12-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.4_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: no distribution logo on Fedora, AlmaLinux and Rocky Linux
The sign-in page and the menu show the logo of the system the panel runs on, taken from the system's own files. On Ubuntu and Debian it was there; on Fedora, AlmaLinux and Rocky Linux it was missing.
- **Most servers had no logo files.** A minimal or cloud install of these systems often leaves out the logo package (`fedora-logos`, `almalinux-logos`, `rocky-logos`). The .rpm now recommends it (all of them answer to `system-logos`), so dnf installs it with the panel or with this update. The self-check names the package for your system when it is missing.
- **The smallest size was picked.** AlmaLinux and Rocky ship the logo only as PNG images from 16×16 to 256×256, and the panel took the 16×16 one. It now takes the largest. An SVG, where there is one, is still preferred.
- **`system-logo-icon`**, the name the RHEL family's logo package also uses, is now looked for too.

If the logo still does not show after the update, restart the panel once: it remembers the result of its search for a minute.

### Fixed: "nothing is listening on port 8000" straight after setup
Setup restarts the panel just before its checks, and the check looked only once, a moment too soon. It now waits up to 15 seconds for the panel to listen again.

### Under the hood
- `distrologo.py`: the size in the icon folder's name (`256x256`) ranks PNGs; `system-logo-icon` is a candidate.
- `packaging/rpm/build-rpm.sh`: `Recommends: system-logos`.
- `adminpanel-selfcheck`: names the logo package; the port 8000 check waits.
- Tests: `tests/test_distrologo.py` gained AlmaLinux's and Rocky's layouts, and `tests/test_rpm_python.py` the packaging checks.

---

## v7.9.3: AlmaLinux and Rocky Linux 9 (2026-12-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.3_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

This release makes AdminPanel install on AlmaLinux and Rocky Linux 9. Found on AlmaLinux 9.9.

### AlmaLinux and Rocky Linux 9
Version 9 keeps Python 3.9 as `python3`, and the panel needs 3.10 or newer. The .rpm refused to install ("nothing provides python3 >= 3.10"), and pointing `python3` at a newer Python is not a way round it: dnf, semanage and firewalld are built for the system's 3.9.
- **The .rpm accepts `python3.11` or `python3.12`.** On version 9, dnf installs `python3.11` beside 3.9 by itself. `python3` keeps meaning 3.9.
- **The panel uses the newest Python that is 3.10 or newer:** the system's `python3` where it is new enough (Fedora, version 10), else `python3.12` or `python3.11`. The root helpers keep using the system's `python3`, and they work on 3.9 (their tests pass on it).
- **An environment made with a Python that is now too old is made again.** This is the case if `python3` was pointed at 3.11 and then back at 3.9.
- **Optional programs from EPEL.** On version 9, systemd-networkd (for the VPN), fail2ban and certbot come from EPEL. The self-check and the VPN page say so.

### Fixed: the self-check's "no logo of this distribution was found"
This warning showed on every Fedora, AlmaLinux and Rocky Linux machine, even with a logo. The check ran with the system's Python, which does not have the panel's packages. It now runs with the panel's own Python.

### Setup says why SELinux could not allow the port
When `semanage` failed, setup said only "could not make port 8443 a web port". It now adds semanage's own error.

### Under the hood
- `packaging/rpm/build-rpm.sh`: `Requires: (python3 >= 3.10 or python3.11 or python3.12)`.
- `packaging/rpm/post.sh`: chooses `$PY`, and makes `/opt/adminpanel/.venv` again when its Python is older than 3.10.
- New test: `tests/test_rpm_python.py`, with stand-in Pythons for AlmaLinux 9, version 9 with only 3.11, and Fedora.

---

## v7.9.2: Terminal copy and paste, Fedora re-test fixes (2026-12-05)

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

---

## v7.9.1: Fedora test round fixes (2026-12-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

This release fixes what a full test round on Fedora 45 (SELinux enforcing, dnf 5, NetworkManager 1.58) found in 7.3.0 to 7.9.0. The firewall, automatic updates, security check, proxy and updating AdminPanel itself all passed. The fixes are below, the most serious first.

### Fixed: the Network page's automatic revert on Fedora
If you changed the address of an interface the panel already manages and did not press **Keep**, the timeout put the old settings back in the file but not on the interface: it kept the new address. That is exactly the case the timer is for (you change the address you reach the panel through and lose contact), so on a real server it could lock you out.

NetworkManager keeps running a connection's settings until that connection is activated again. The revert now activates again every connection whose settings the change had altered, not only those that switched to a different connection. A connection the change did not touch is left running. The rollback also now says in the journal what it did (`journalctl -u adminpanel-net-rollback`).

### Fixed: the VPN on Fedora with SELinux
Quick VPN could not be turned on at all with SELinux enforcing (Fedora's default). SELinux did not let systemd-networkd read the VPN's keys in `/var/lib/adminpanel/wg`. The page said instead "is the WireGuard kernel module available?", which was wrong.

- **The keys** now carry the SELinux label of systemd-networkd's own key files. The network helper sets it each time it uses them, and the .rpm adds a lasting rule, so a relabel keeps it.
- **The error** now gives systemd-networkd's own reason when it has one, instead of guessing at the kernel module.

### Fixed: Websites and SELinux
- **The port.** SELinux also decides which ports nginx may listen on. A site on port 8081, say, could not start, and the page said nothing about it. Each site's ports are now checked too, and the note gives the command that allows the port (`sudo semanage port -a -t http_port_t -p tcp 8081`).
- **The note no longer disappears too early.** After its own two commands the site folder was fine, so the note went away while the site still could not start because of its port. It now stays until both are right.
- **Reload tells you when nginx could not use the new settings.** On a reload nginx keeps its old settings if the new ones fail, and only says so in its error log, so the page reported success. The page now reads what nginx wrote and shows the error, for example `bind() to 0.0.0.0:8081 failed (13: Permission denied)`. This applies on Debian and Ubuntu too.

### Fixed: Software updates and Packages on Fedora
- **"Restart required" after updates.** After each job the panel asks dnf whether a restart is needed. The first time, dnf 5 downloaded about 80 MB of package lists for that question and took more than two minutes. So every job on a new machine waited two minutes, said "could not tell (dnf needs-restarting is missing)", and missed a restart a glibc or systemd update needs. dnf is now asked with every repository switched off, so it downloads nothing. If dnf cannot answer, the panel checks the same thing with rpm: whether a core package (kernel, glibc, systemd, and so on) was installed after the machine started. The automatic security updates use the same check.
- **"Package lists are N minutes old"** now resets when you press Check for updates, even when nothing new was found.
- **Removing a package dnf protects** (sudo, for example) gave only "Failed to resolve the transaction:". It now gives dnf's reason.
- **The size of an install or removal** is shown again before you start it.
- **The busy box** quotes dnf's question ("Is this ok [y/N]:") instead of apt's, and no longer lists the panel's own read-only look at the package lists.

### Smaller fixes
- **Free space on btrfs** (Fedora's default): the "freed" figure was read before the file system had caught up, so it could show almost nothing. It is now read once the figure settles.
- **Setup's SSH step** printed "unknown; unknown" with OpenSSH 10.6, which writes its settings with capital letters. The setting itself already worked.
- **Updating or downgrading the .rpm** no longer says "Next step: sudo adminpanel-setup", as if on a first install.
- **The self-check** gives only `sudo systemctl enable --now systemd-networkd` when systemd-networkd is installed but off, as on Fedora.
- **The proxy page's Test** checks Fedora's servers on Fedora instead of Ubuntu's.

### Fixed: install hints name Fedora's packages
On Fedora, AlmaLinux and Rocky Linux, pages still told you to install Debian's packages. The Containers page said "Install the package docker.io", which does not exist there, and searching for it found nothing.

- **The hints:** every page that tells you to install something now names the package and command this machine uses. On Fedora, Docker is `moby-engine` and Compose is `docker-compose`; iSCSI, multipath, NFS and mail have their Fedora names too, all with `sudo dnf install -y`. This covers the Containers, Compose, Images, Volumes, Docker networks, Storage, Disk health, Backups and VPN pages, and the server's own messages.
- **Searching:** on the Packages page, a Debian name such as `docker.io` now finds Fedora's package, with a line saying "On this system docker.io is called moby-engine".

### Fixed: two self-check lines on a Fedora desktop
- **"dnf is busy: packagekitd ... Automatic updates are running"** appeared all the time on Fedora Workstation and KDE, because PackageKit's daemon (behind GNOME Software and Discover) keeps running. It now counts only while it holds the rpm database's lock, that is, while it really changes packages. The Software updates page's busy box follows the same rule.
- **"changing them from the panel comes to Fedora in 7.6.0"** is gone. Since 7.9.0 the Network page changes interfaces through NetworkManager, and the self-check's NetworkManager line says so.

On Debian and Ubuntu nothing changes.

### Under the hood
- `osfamily.FEDORA_NAMES` holds the names that differ. `osfamily.install_hint()` gives the server's messages the right command.
- `theme.js`, the first script on every page, now carries the family and those names for a signed-in browser, so `apPkg()` and `apInstall()` work before any page's own script runs.
- `adminpanel-net`: `nm_restore()` activates again the connections whose keyfiles the change altered; `label_keys()` (`chcon -t etc_t`) and `networkd_reason()`.
- `adminpanel-nginx`: `port_labels()` / `port_note()` read `semanage port -l`; `reload_errors()` reads nginx's error log after a reload.
- `dnfquery.py`: `mark_reboot()` runs `dnf needs-restarting -r` with `--disablerepo=*`, then falls back on `rpm_needs_restart()`.
- The .rpm's `%post` adds the SELinux rule `semanage fcontext -a -t etc_t '/var/lib/adminpanel/wg(/.*)?'`.
- New test: `tests/test_package_names.py`. Each fix above has a test of its own in the Fedora tests, built from what Fedora 45 actually printed.

---

## v7.9.0: Network interfaces on Fedora (2026-12-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel` (with the dnf repository), or `sudo dnf upgrade ./adminpanel-7.9.0-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: change network interfaces
The Network page now changes Ethernet, VLANs, bridges and bonds on these systems too, through NetworkManager. Until now it only showed them there.

**How it works**
- Each interface you manage becomes a NetworkManager connection of the panel's own, named `adminpanel-NAME`. NetworkManager prefers it over the machine's own connections for that interface.
- The machine's own connections are never edited or deleted. Stop managing an interface here, and NetworkManager uses them again.
- Static addresses, gateways, DNS, routes with metrics, DHCP, MTU, VLANs on an interface, bonds (mode, link check, MAC) and bridges (STP, MAC, bonds as members) work as on Debian.

**The same safety net as on Debian**
- Before a change, the panel saves its connections and which connections are active.
- If a connection will not come up, or you do not press **Keep changes** in time, the files go back and each interface returns to the connection it had.

**When NetworkManager is not running**, the page still only shows the interfaces, and says how to start it. The self-check says so too.

On Debian and Ubuntu nothing changes: systemd-networkd, as before.

### Under the hood
- `adminpanel-net` writes keyfiles to `/etc/NetworkManager/system-connections/adminpanel-NAME.nmconnection`, mode 0600, with a fixed connection id per interface name. It brings them up physical interfaces first, then bonds, bridges and VLANs, and waits for each.
- VPNs still use systemd-networkd beside NetworkManager.
- The .rpm recommends NetworkManager.
- New test: `tests/test_fedora_nm.py`, with a stand-in nmcli.

---

## v7.8.0: A dnf repository for Fedora (2026-12-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.8.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

**Fedora, AlmaLinux and Rocky Linux (new: with dnf):**

```bash
sudo curl -fsSL -o /etc/yum.repos.d/adminpanel.repo https://kofas3690.github.io/apt/rpm/adminpanel.repo
sudo dnf install adminpanel      # or, on a server that has it: sudo dnf upgrade --refresh adminpanel
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a dnf repository for Fedora, AlmaLinux and Rocky Linux
The last step of Fedora support. AdminPanel now has a signed dnf repository beside the APT one, so these servers install and update it with dnf.

**The repository**
- The .rpm is signed with the same signing subkey as the APT repository, and its index (`repomd.xml`) is signed too. The `.repo` file turns both checks on (`gpgcheck`, `repo_gpgcheck`) and offers AdminPanel only (`includepkgs=adminpanel`).
- The first time, dnf shows the key's fingerprint and asks to import it. It must be the one in the README.

**Updating**
- On a server with the repository set up, the panel finds new versions through dnf. **Is a newer AdminPanel out?** then says `sudo dnf upgrade --refresh adminpanel`.
- **Upgrade all** on the Software updates page brings AdminPanel too.
- A phone's **Update this server** works there, as on Debian.
- Without the repository, a release's .rpm still works as before.

**Releasing**
- GitHub's release workflow publishes the .rpm to the dnf repository in the same approved step as the APT repository.
- `tools/release.sh --local` does it too when `rpm` and `createrepo-c` are installed here (`sudo apt install rpm createrepo-c`).
- A published version is never replaced: another build of the same version is refused.
- A failed run leaves the repository as it was.

Fedora support is complete. Every page works there. One thing differs: Ethernet, VLANs, bridges and bonds are changed with NetworkManager.

On Debian and Ubuntu nothing changes.

### Under the hood
- `tools/apt-publish.sh` takes .rpm files too: rpmsign with the subkey, createrepo_c, a detached signature on repomd.xml, and `rpm/adminpanel.repo`. "The same release" is judged by the payload's digest, which signing leaves alone.
- `dnfquery.py self` asks dnf's cache for the newest AdminPanel in its repository.
- `updatecheck.py` uses it when `/etc/yum.repos.d` has an `[adminpanel]` section. The phone contract (section 41) says so.
- New test: `tests/test_dnf_repo.py`. It publishes for real with a throwaway key, and has rpm itself check the signature.

---

## v7.7.0: Websites on Fedora (2026-12-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.7.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf upgrade ./adminpanel-7.7.0-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: Websites, and every page
Sixth step of Fedora support. **Websites** now works there, so no page is hidden on these systems any more.
- **Sites:** the page lists the sites nginx serves from `/etc/nginx/conf.d`, as Fedora keeps them. **Test** and **Reload** work as on Debian: reloading first runs nginx's own test and leaves nginx alone if it fails.
- **SELinux:** with SELinux enforcing, nginx may read only folders labelled for the web server. A site whose folder is labelled otherwise (a home folder, say) gets a red note with the two commands that label it:
  `sudo semanage fcontext -a -t httpd_sys_content_t '/path(/.*)?' && sudo restorecon -R '/path'`
  The panel never relabels anything by itself.
- **HTTPS certificates:** the certificate page knows Fedora's renewal timer, `certbot-renew.timer`.
- **Logs:** the web server's logs in `/var/log/nginx` work as before.

Last step: a dnf repository for AdminPanel (7.8.0), so Fedora servers update with `dnf upgrade` too.

On Debian and Ubuntu nothing changes.

### Under the hood
- `adminpanel-nginx` reads each site folder's SELinux label (`security.selinux`). It changes nothing.
- `adminpanel-certbot` checks both timer names.
- The self-check asks every helper on Fedora.
- New test: `tests/test_fedora_websites.py`.

---

## v7.6.0: VPN, Proxy and the network on Fedora (2026-12-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.6.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf upgrade ./adminpanel-7.6.0-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: VPN, Proxy, and the network the safe way
Fifth step of Fedora support.

**Interfaces**
- On these systems NetworkManager owns Ethernet, VLANs, bridges and bonds.
- The page shows them, but no longer offers to change them there: before this version its changes went to systemd-networkd files that NetworkManager ignores.
- It says to use `nmcli`, or Cockpit on port 9090. The helper refuses such a change too.

**VPN** works and is no longer hidden.
- It still uses systemd-networkd, which runs beside NetworkManager and touches only the VPN's own interfaces.
- When networkd is not running, the page says how to start it: `sudo dnf install systemd-networkd && sudo systemctl enable --now systemd-networkd`. The self-check says so too.
- The .rpm now recommends systemd-networkd, as it does wireguard-tools.
- **VPN-only ports** open as firewalld rich rules: from the VPN network, to the VPN address, saved and running.
- **Relays:** traffic between VPN devices through this server needs forwarding in firewalld's zone. The panel does not widen the zone by itself, because that applies to every interface in it. Instead it warns, with the command.

**Proxy** works and is no longer hidden.
- Its package-tool switch sets dnf's proxy: a drop-in file with dnf 5 (Fedora 41 and later), or one marked line in `/etc/dnf/dnf.conf` with dnf 4 (AlmaLinux, Rocky Linux).
- A proxy line set there by hand is left alone, and the change is refused rather than making two.

**"Only through the VPN"** in setup works with firewalld.

Still to come on Fedora: Websites (7.7.0), then a dnf repository (7.8.0).

On Debian and Ubuntu nothing changes.

### Under the hood
- `adminpanel-net` reads `/etc/os-release` itself. Its state tells the pages `vpn_only` and whether `networkd` runs.
- New test: `tests/test_fedora_network.py`.

---

## v7.5.0: Automatic updates and the security check on Fedora (2026-12-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.5.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf upgrade ./adminpanel-7.5.0-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: automatic updates and the security check
Fourth step of Fedora support. Both pages work there now and are no longer hidden.
- **Automatic updates:**
  - **Turn on** starts a daily timer of the panel's own, `adminpanel-autoupdate.timer`. Between 6:00 and 7:00 it runs `dnf -y upgrade --security`, then records whether a restart is needed (the Dashboard, Software updates and the phone say so).
  - It installs security fixes only, as unattended-upgrades does on Debian. It does not restart the machine.
  - The last run's output comes from the journal.
  - It works the same with dnf 4 and dnf 5, and leaves dnf-automatic's own settings alone. If dnf-automatic's timer is on as well, the page says so: that one follows `/etc/dnf/automatic.conf`, not this switch.
  - Removing the .rpm removes the timer.
- **Security check:**
  - The firewall item asks firewalld.
  - The automatic-updates item asks the panel's timer, or dnf-automatic's.
  - A new **SELinux** item: enforcing is good, permissive is a warning, disabled is a failure, each with how to turn it back on.

Still to come on Fedora: network settings, Proxy and VPN (7.6.0), then Websites (7.7.0), then a dnf repository (7.8.0).

On Debian and Ubuntu nothing changes.

### Under the hood
- `adminpanel-autoupd` writes two unit files with fixed content on Fedora. The only input is still on or off.
- `adminpanel-audit` reads `/etc/os-release` itself. Its SELinux check is left out on Debian.
- The busy detector counts the timer's run as automatic updates.
- The self-check asks both helpers on Fedora.
- New test: `tests/test_fedora_autoupdates.py`.

---

## v7.4.0: The firewall on Fedora (2026-12-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.4.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf upgrade ./adminpanel-7.4.0-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: the firewall
Third step of Fedora support. These pages now work there with firewalld, and are no longer hidden.

**Firewall**
- It shows the default zone's open ports, the ports of its services (ssh, cockpit, and so on), and rules that let one address or network reach one port.
- **Allow** opens a port, to everyone or to one address or network (a firewalld rich rule).
- **Delete** removes one. Deleting a port that comes from a service, such as 9090 from cockpit, removes that service from the zone.
- SSH (22) is never removed from here.
- **Enable** starts firewalld, and only once SSH is allowed.
- Every change is saved, and also made at once while firewalld runs.
- Other rich rules (forwarding, logging) are shown as they are, and left alone.
- **Connections the rules no longer allow** are found and ended as on Debian.

**Blocked addresses**
- A block puts the address or network into an ipset whose addresses firewalld drops (`adminpanel-block`, and `adminpanel-block6` for IPv6, sent to the drop zone).
- The first block makes the two sets once.
- Unblocking removes only the page's own blocks.
- fail2ban's own blocks are listed and lifted as before.

**Listening ports** is shown.

**Moved:** the VPN page now comes to Fedora in 7.6.0, with the network settings. It is built on systemd-networkd, which Fedora runs beside NetworkManager only once that step is done. "Only through the VPN" in setup moves with it.

On Debian and Ubuntu nothing changes.

### Under the hood
- `adminpanel-ufw` reads `/etc/os-release` itself. On Fedora its ufw commands are answered by firewalld in ufw's words, so the Firewall page, Blocked addresses, the stale-connection check and "Only through the VPN" read the same rules.
- With firewalld stopped, the saved setup is read and changed with `firewall-offline-cmd`.
- The self-check asks the firewall helper on Fedora too. The fail2ban helper names dnf in its install hint there.
- New test: `tests/test_firewalld.py`, with a stand-in firewall-cmd that keeps a saved and a running setup.

---

## v7.3.1: Free space and the panel's update on Fedora (2026-12-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.3.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf upgrade ./adminpanel-7.3.1-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: Free space, and the panel's own update
- **Free space** works there and is no longer hidden:
  - **Clean the package cache** runs `dnf clean packages`. It deletes the downloaded .rpm files; the package lists stay.
  - **Remove unused packages** shows dnf's own dry run first, with each package's size, then runs `dnf autoremove`.
  - The list is refused, as on Debian, when it holds something this machine needs: Fedora's names are added to the protected set (dnf, rpm, the kernel and its modules, the boot loader, SELinux's policy, NetworkManager, firewalld, the release package).
  - Growing the root volume works as before.
- **Is a newer AdminPanel out?** On Fedora this asks GitHub, and rpm says which version is installed. To update, it gives the release's `.rpm` with `sudo dnf upgrade`. A dnf repository for AdminPanel comes in 7.8.0. Until then, a phone does not offer "Update this server" on Fedora: Upgrade all could not bring AdminPanel there.
- **The phone app (0.56.0)** says dnf instead of apt on these servers: "dnf is free", the program holding the rpm database, and the install commands it suggests.

On Debian and Ubuntu nothing changes.

### Under the hood
- `adminpanel-freespace` reads `/etc/os-release` itself and runs dnf there. The page's action names are unchanged.
- `updatecheck.py` asks rpm on Fedora.
- Phone API (section 41 of `docs/mobile-api-v1.md`): `/capabilities` has `system: {family, package_tool}`; `/apt-busy` has `tool`, and passes the `rpm database` lock on.
- New test: `tests/test_fedora_freespace.py`.

---

## v7.3.0: Software updates on Fedora (2026-12-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.3.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf upgrade ./adminpanel-7.3.0-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: software updates
Second step of Fedora support. These pages now work there, with dnf, and are no longer hidden:
- **Software updates:**
  - **Check for updates** refreshes dnf's package lists (`dnf makecache --refresh`);
  - the list shows each package's installed and new version, its repository, and whether a security advisory covers it (`dnf updateinfo`);
  - **Upgrade all** runs `dnf -y upgrade`.
  - It is the same job as on Debian: it keeps running when the panel restarts, and its output and progress are shown as before.
- **Packages:**
  - **Search** finds packages by name and summary.
  - **Install** and **Remove** first show dnf's own dry run: what the change would bring in and what it would take away.
  - The same safety rules as on Debian apply. Installing something that would remove or downgrade other packages is not started. Removing something that this machine needs is refused, also when it would only go as a side effect: sudo, SSH, nginx, systemd, dnf, rpm, the kernel, the boot loader, SELinux's policy, NetworkManager, firewalld, the release package, and the panel itself. These show as locked in the installed list.
- **Restart required:** after the panel installs, removes or upgrades packages, it asks `dnf needs-restarting -r`, and the Dashboard, the Software updates page, the alerts and the phone say when a restart is needed. A newer kernel installed by hand counts too.
- **Busy:** when dnf, dnf-automatic or PackageKit is changing packages, the Software updates page and the self-check say which program it is, in which terminal, and what to do, as they do for apt.
- **Scheduled reboot** is shown.
- **Updates from another panel:** `sudo adminpanel-setup remote-updates on` works here too, so a central panel's Servers page can refresh the package lists and install the updates on a Fedora machine.

Free space comes in 7.3.1, then the firewall in 7.4.0.

On Debian and Ubuntu nothing changes.

### Under the hood
- New `dnfquery.py` answers the pages' questions with dnf. It reads dnf 4's and dnf 5's output alike. It runs as root through the update helper: `adminpanel-apt query list|search|plan`, which only looks (`-C`, `--assumeno`). The helper keeps its name, so sudo rules and other panels keep working.
- On Fedora, `adminpanel-apt` runs dnf for update, upgrade, install and remove. After a change, the job writes `/run/reboot-required` as Ubuntu does, so every place that knows that file sees it.
- On Fedora, the restart check also compares the running kernel with the newest one in `/boot`, by architecture, since the release part (`.fc43`) changes with each Fedora upgrade.
- `aptbusy.py` watches dnf, dnf5, yum, rpm, dnf-automatic and PackageKit, and the rpm database's lock, on Fedora.
- The .rpm recommends `dnf5-plugins` or `dnf-plugins-core`, for `needs-restarting`. The self-check says when it is missing, and asks dnf through the update helper.
- New test: `tests/test_dnf_updates.py`.

---

## v7.2.2: Setup's small helps (2026-12-04)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.2.2_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf install ./adminpanel-7.2.2-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

This is the first release built and published by GitHub: the tag started the release workflow, which built the `.deb` and the `.rpm`. The APT repository was signed with the signing subkey after approval.

### Fixed
- **Setting up two-step verification** (`sudo adminpanel-setup`, `sudo adminpanel-setup 2fa`) offers the panel user who does not have it yet; press Enter to take it. A name that is not a panel user is asked again, with the panel's users listed. Before, one typo (a user made as `fedore`, then typed as `fedora`) ended the step with only "No such user". Three wrong names still end it.
- **A stopped SSH server:** setup and the self-check now say how to start it, by its name on that system: `sudo systemctl enable --now sshd` on Fedora, `... ssh` on Debian and Ubuntu. Fedora installs it stopped. When it is not installed at all, they say how to install it, as before.

### Under the hood
- `enroll_2fa.py`, `adminpanel-setup` and `adminpanel-selfcheck` are changed.
- New test: `tests/test_setup_names.py`.
- **GitHub's build** now installs the exact package versions servers get (`packaging/live/requirements.lock`), plus the pinned test tools in the new `tools/test-requirements.txt`. Among them is the web test client that the tests need and the panel does not. A fresh environment without it failed 77 tests. The build also sets git's name and email to Kofi's, for the tests' throw-away commits; GitHub's machine has none.

---

## v7.2.1: Releases from any machine (2026-12-04)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.2.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf install ./adminpanel-7.2.1-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: releases from any machine
GitHub now builds every release. On any machine, you apply the update kit and run `tools/release.sh`, which checks it there, then tags and pushes. GitHub then runs the release check, builds the `.deb` and the `.rpm`, and makes the GitHub release. Then it waits for you to approve publishing the APT repository (in the GitHub app or on the website), and signs it with a **signing subkey**. Your main key never goes to GitHub. The setup, done once: [docs/RELEASING.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/RELEASING.md).

**For servers:** installing 7.2.1 adds the signing subkey to the APT repository's key on servers that use the repository. It does this only when the server's key has the same main fingerprint, so a package can never swap your key for another. Releases signed by GitHub from 7.2.2 on are then accepted. A server that misses 7.2.1 needs its key fetched once again; the command is in RELEASING.md.

**`tools/sync.sh`**, for moving between machines, shows where a copy stands against GitHub:
- commits behind or ahead;
- changes not committed;
- tags made but never pushed;
- your APT repository folder, if this machine has one.

`tools/sync.sh --pull` brings the copy up to date, by fast-forward only. It never pushes, and when two machines applied the same kit it says how to choose.

### Fixed (from the first test of the .rpm on Fedora)
- The panel's service now describes itself as "Admin panel for Linux servers", not "for Ubuntu and Debian servers".
- Removing the .rpm (`sudo dnf remove adminpanel`) now also names the command presets it keeps in `/etc/adminpanel`, and how to remove them.

### Under the hood
- **New `.github/workflows/release.yml`:** started by a tag `vX.Y.Z` that is on main.
  - The build job runs `tools/ci-build.sh`: the full release check, then the `.deb` and the `.rpm`.
  - The publish job runs `tools/ci-publish.sh` only after approval of the `apt-publish` environment, the only place the secrets live. It refuses the main key's secret part, and reaches the APT repository with a deploy key over SSH, with GitHub's published host key pinned.
  - No third-party actions run, only `git`, `gh` and this repository's scripts. The release check now refuses a workflow that uses one.
- **`tools/apt-publish.sh`:** signs with exactly one key, the main key unless `APT_SIGNER` names a subkey. It can read the passphrase from a file (`APT_PASSPHRASE_FILE`).
- **`tools/release.sh`:** with the workflow, stops after the push and says how to follow and approve the run. `--local` does everything here as before.
- **New `tools/ci-setup.sh`:** the one-time setup. It makes the subkey, puts the public key into the package and commits it, then makes the environment that only you can approve, its secrets and the deploy key. It asks before each step; `--check` only shows what is set up.
- **New `tools/check-apt-keyring.sh`:** the key the package carries must be public only, with a valid signing subkey. The release check runs it when the workflow is there.
- **The .deb's postinst** updates `/usr/share/keyrings/adminpanel.gpg` as described above (step 4c).
- **New:** `docs/RELEASING.md`, and the test `tests/test_ci_release.py`.

---

## v7.2.0: Fedora and the RHEL family, step 1 (2026-12-04)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.2.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

**Fedora, AlmaLinux and Rocky Linux (preview):** `sudo dnf install ./adminpanel-7.2.0-1.noarch.rpm`, then `sudo adminpanel-setup`.

### New: Fedora and the RHEL family, step 1 of 7
AdminPanel now installs and runs on Fedora 43 and newer, and on AlmaLinux and Rocky Linux 10. Each release now comes as an `.rpm` too, built from exactly the same files as the .deb, with Fedora's package names.

On Ubuntu and Debian nothing changes. The .deb is made the same way as before, with the same contents and the same dependencies.

**What setup does on Fedora:**
- puts the panel's site in `/etc/nginx/conf.d`;
- with SELinux on, allows only what the panel needs: the web server may reach the panel (`httpd_can_network_connect`), and the panel's port becomes a web port;
- if firewalld is running, opens the panel's port there, and says how to close it again;
- works without the `hostname` program, which minimal Fedora images lack.

**What works:** sign-in, the Overview, services, processes, logs, storage, hardware, date and time, certificates, accounts, containers and stacks, backups and the copy to another server, the file manager, the terminal and the phone app.

**What is hidden for now:** pages that need Debian's tools say which version brings them to Fedora:

| Page | Comes in |
|---|---|
| Software updates, Packages, Scheduled reboot, Free space | 7.3.0 |
| Firewall, Blocked, Listening ports, VPN | 7.4.0 |
| Automatic updates, Security check | 7.5.0 |
| Changing network settings, Proxy | 7.6.0 |
| Websites | 7.7.0 |

The **self-check** knows Fedora's package names, and checks SELinux and firewalld there.

### Under the hood
- **New `osfamily.py`:** reads `/etc/os-release` once and answers `debian`, `fedora` (with RHEL, CentOS Stream, AlmaLinux and Rocky) or `other` (treated as Debian, as before). `/api/system` now also answers `os_family`, and `not_here`, the hidden pages with the version that brings each.
- **New `packaging/rpm/build-rpm.sh`:** builds the .deb with `packaging/build.sh`, unchanged except one more module in its list. It then unpacks it and packs the same files as `adminpanel-7.2.0-1.noarch.rpm`, leaving out Debian's login message.
  - The install scripts `packaging/rpm/post.sh`, `preun.sh` and `postun.sh` take the same steps as the .deb's, with `useradd` and Fedora's names.
  - An .rpm has no purge: removing it keeps the data, the certificate and the account, and says how to remove them.
- **Release:** the release check writes its logs to a folder of its own (a fixed name in /tmp, made by another user, stopped a build). It builds and checks the .rpm when `rpmbuild` is installed (`sudo apt install rpm`; otherwise it only warns). It fails if the .rpm asks for a Debian package name. `tools/release.sh` attaches the .rpm to the GitHub release.
- **`adminpanel-setup`:** chooses its paths and install hints by family. Running another panel's updates and "only through the VPN" say which version brings them to Fedora.
- **New test:** `tests/test_osfamily.py`.
- **`tools/screenshots.py`:** a section that appears only once the page has its data, such as Copy to another server on the Backups page, is now waited for (up to `--wait` plus 10 seconds) instead of being checked once.

---

## v7.1.1: New screenshots, and the tool that takes them (2026-12-04)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.1.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New screenshots
The README's screenshots were taken at versions 0.9 to 2.6, long before Docker, stacks, the security check or the copy to another server. They are now retaken at 7.1, from a real server, and there are more of them: 32 in place of 24, now including:
- Containers, a container's own page, Stacks, Images, and Docker disk;
- Firewall, Accounts, the Security check and SSH keys;
- Backups, with the copy to another server and getting a backup back.

The panel itself does not change in this release.

### Under the hood
- **New `tools/screenshots.py`:** takes all of them again from your own running panel.
  - It signs in once (it asks for the password and 6-digit code, and stores neither) and opens each page in a headless Chromium at 1280×900 in the dark theme.
  - It saves `screenshots/NAME.png`, then signs out.
  - `--hide-ips` shows documentation addresses (192.0.2.x, 2001:db8::) in place of the real ones; `--only` retakes some; `--list` prints the list.
  - It runs on your own computer and needs Playwright (`pip install playwright`, `python3 -m playwright install chromium`). Nothing is added to the package.
- **README:** the table is made from the tool's list. The two pictures it no longer uses (`overview-power`, `alerts-email`) are removed.
- **Release check:** a release now stops if the README shows a screenshot that is not in `screenshots/`.
- **New test:** `tests/test_screenshots_tool.py`.

---

## v7.1.0: Get a backup back from the other server (2026-12-04)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.1.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: get a backup back from the other server
Since 6.99.0 the backups are copied to another server. Now you can also bring one back: when this server's disk was lost, when you are setting up a new server, or when you want an older backup. It is the new step 5 of **Copy to another server** on the **Backups** page, for administrators.

1. **Make the restore key.** This is a second key, separate from the copy key. The page shows a line to add on the other server, which lets that key only *read* the folder (`rrsync -ro`). The copy key stays write-only, so a stolen server still cannot read your backups back with it.
2. **List the backups there.** You see each backup's size and date, and which ones are here already.
3. **Bring it back.** The backup is copied into the backup place, next to the others, and followed until it is done. It then shows in **Copies** (a container's or stack's on its Backups tab), and you put it back from there as usual.
4. When you have what you need, **remove the line** on the other server (the page shows the command), then press **Forget the restore key**. If you keep the restore key for more than a day, it becomes an alert.

Bringing a backup back is careful:
- It never replaces a file that is here.
- It needs room for the file first.
- It downloads into a new folder, and keeps the file only if it is exactly the one compressed file that was listed, at its listed size.

On a new server: install the panel, fill in step 1, Save, trust the other server's key (step 3), then use step 5.

Put an old backup back soon: the next scheduled backup removes the oldest copies beyond **Keep**.

### Under the hood
- **`adminpanel-offsite`:** new commands `rkey make|forget`, `list` and `fetch NAME BY`. The restore key is kept in `/var/lib/adminpanel/offsite` (root only), and the last things brought back in `fetched.json`. A fetch shares the copy's lock, so only one transfer runs at a time.
- **Routes** (`/api/backup/offsite`, administrators only, not from a phone): `POST /restore-key`, `POST /restore-key/forget`, `GET /remote`, and `POST /fetch` (a job of kind `offsite-fetch`).
- **Audit:** `offsite_restore_key`, `offsite_restore_key_forget` and `offsite_fetch`.
- **Alerts:** the new alert `offsite:restore-key` reaches the phone as the event `backup_restore_key_kept` (phone API contract, section 7).
- **Sudo:** the rule allows the new helper commands.
- **New test:** `tests/test_offsite_restore.py`.
- **Tested for real** against an SSH server: the restore key could list and read, but could not write, run a shell or leave the folder, and the copy key still could not read back.
- **No new programs are needed:** rsync (with rrsync) is already installed with the package.

---

## v7.0.0: The copy to another server on the phone (2026-12-04)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.0.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the copy to another server on the phone
The copy of the backups to another server (6.99.0) can now be watched and started from the phone app (0.55.0), by administrators on a full phone. In the app, **Backups** has a new row, **Copy to another server**. It shows:
- where the backups go (user, server, port and folder), whether the daily copy is on and at what hour, and the other server's key fingerprint;
- the last ten copies: when, who started them, what was sent and removed there, how long it took, and why one failed;
- a warning when the last copy failed, or when there has been no good copy for two days.

**Copy now** starts a copy at once, after a confirmation, and the phone follows it line by line until it ends.

Setting it up stays in the web panel: the server, trusting its key after comparing the fingerprint, the key line for the other server, the hour, on and off. The phone never receives the key or the key line.

The `backup_offsite_failed` alert on the phone opens the Backups screen.

The version is now **7.0.0**. Nothing was removed and nothing changes for an existing install; phone API version 1 keeps working as before.

### Under the hood
- **New `mobileoffsite.py`:** `GET /api/mobile/v1/offsite`, `POST /offsite/run` (Idempotency-Key) and `GET /offsite/jobs/{id}`. The capability and feature `offsite` are true only for an administrator on a full phone. Audited as `phone_offsite_copy`, besides the web's own `offsite_copy`.
- **Phone API contract:** new section 40. Section 7's event list now gives `backup_offsite_failed` its own target (`backup`) and screen (`backups`), as the panel always sent it.
- **New `tests/test_offsite_v1.py`**, which also records the app's test fixtures.
- `mobileoffsite.py` is added to the package's module list. No new programs are needed; `rsync` is already installed with the package since 6.99.0.

---

## v6.99.0: Copy the backups to another server (2026-12-04)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.99.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: copy the backups to another server
A backup on the same disk, or with the same provider, is lost with it. The **Backups** page has a new section, **Copy to another server** (administrators). It copies the finished backups, the server's and the containers', to a folder on another server you have, over SSH with rsync. It runs once a day at the hour you choose, and when you press **Copy now**.

It is set up in four steps on the page:
1. **Where to:** the server, port, user and folder there. Two choices:
   - **Remove a copy there when its backup is removed here** (on by default), so the other server keeps the same backups as this one. Only files with backup names are ever removed there.
   - **A speed limit**, if the line is shared.
2. **Let the other server accept this server's key.** The panel makes its own key, for this only, and shows the commands to run once on the other server, ending with a line for `authorized_keys`:
   `command="rrsync -wo /home/backups/web1",restrict ssh-ed25519 ...`
   - `rrsync` comes with rsync. With `-wo`, the key can only write into that folder: it cannot read the backups back, run a shell, or reach anything else.
   - Add `-no-del` if copies there must never be removed.
3. **Trust the other server's key.** **Look at its key** shows its fingerprint. Compare it with what the other server says of itself (`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`), then trust that one. SSH then refuses any other key, so nobody in between can pretend to be it.
4. **Test, and Copy now.** The copy is a job you can watch, and the last ten results are listed.

**Only finished backups are sent:** `adminpanel-backup-DATE.tar.gz` and `adminpanel-ctr--...tar.gz`, never a `.partial` file or anything else in the folder.

**Errors say what to do:**
- the key was refused: add the line;
- the server's key changed: it was set up again, or someone is in between;
- rrsync is missing there;
- the server could not be reached.

**Alerts** (Alerts page, email or chat, the phone as `backup_offsite_failed`):
- when a copy fails;
- when there has been no good copy for two days while it is on.

This was run against a real SSH server with `rrsync -wo`, end to end:
- sending, and removing there;
- that the key cannot read back or get a shell;
- that a changed server key is refused.

### Under the hood
- **New root helper `adminpanel-offsite`:**
  - `status`, `set`, `scan`, `trust`, `forget`, `test`, `run` and `check`;
  - its key, the trusted host key and the settings are in `/var/lib/adminpanel/offsite` (root only);
  - SSH runs with `-F /dev/null`, `IdentitiesOnly`, no agent, no password, `StrictHostKeyChecking=yes` and its own `known_hosts`;
  - it has its own sudo rule, and is in the self-check and in the package's removal.
- **New `offsite.py`:**
  - the routes under `/api/backup/offsite`, administrators only (`roles.ADMIN_ONLY`), never from a phone;
  - a copy runs as a job;
  - a watcher copies once a day;
  - audited as `offsite_settings`, `offsite_trust`, `offsite_forget` and `offsite_copy`.
- **The package now installs `rsync`** (Depends). The self-check looks for `rsync` and `ssh-keyscan`.
- **New `tests/test_offsite.py`.**

---

## v6.98.0: Container log size limits (2026-12-04)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.98.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: container log size limits
Docker keeps everything a container writes to its log until it is told otherwise, so one chatty app can fill the disk. The **Docker disk** page has a new section, **Container logs** (administrators):

- **Each container's log size,** its rotated files included, and its limit. "None: it grows forever" is marked.
- **A default for containers made from now on:** keep 10, 20, 50, 100 or 500 MB in 1 to 10 files, or no limit (Docker's default).
  - It is written into `/etc/docker/daemon.json`, keeping everything else there.
  - It is checked with `dockerd --validate` first, and if Docker refuses it, nothing changes.
  - The old file is kept as `daemon.json.adminpanel-bak`.
- **Restart Docker** (type *restart*) makes it use the new default now.
  - The page says first what that does: every container stops for a moment unless Docker's live restore is on.
  - It names the running containers that have no restart policy and would stay stopped.
  - Or leave it: the default is used from the next restart of Docker or the server.
- **Empty** clears one container's log now. Only its own log files inside Docker's folder are emptied; never a link, never anything else.
- **A container made before keeps its old setting** until it is made again. **Recreate** on its page gives it the new default. For a stack, take it down and deploy it.

### Fixed: Recreate and automatic updates with log limits
Docker writes the daemon's default log limits into every new container's settings. Recreate (and so automatic updates) refused any container with log options, so once a server had a default limit, every new container could no longer be recreated or updated by itself.

Now `max-size`, `max-file` and `compress` are carried over to the new container. Other log options (such as `mode`) are still refused and named.

All of this was checked against a real Docker Engine 29.9:
- what a daemon default does to new containers' settings;
- `dockerd --validate`;
- a Recreate of a container with limits.

### Under the hood
- **`adminpanel-dockerclean` has new commands:** `logs`, `emptylog ID`, `setlogs SIZE|- FILES` and `restartdocker`, each with its own sudo rule.
- **`adminpanel-docker`:** a container's description for Recreate carries `log_opts`. New container accepts them too, checked the same way.
- **New routes** under `/api/docker/cleanup/logs`: `GET`, `POST /empty`, `POST /default` and `POST /restart-docker`. These are administrators only, never from a phone, and audited as `docker_log_empty`, `docker_log_default` and `docker_restart`.
- **New `tests/test_docker_logs.py`.** `tests/test_container_page.py` now checks that other log options are still refused.
- No new packages.

---

## v6.97.0: Docker disk cleanup (2026-12-04)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.97.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Docker disk
Docker keeps what it no longer uses until it is told to remove it: stopped containers, old images, volumes and build cache. A new tab under Services, **Docker disk** (administrators), shows how much space each of these takes and frees exactly what you tick.

- **The totals:** free space on Docker's disk, how much could be freed, and how much of that is volumes (data).
- **Stopped containers:** removed without their volumes, which stay.
  - Containers of a Compose project are left alone, because their stack would bring them back. The page says how many and points to the Compose page.
- **Images no container uses:** a stopped container counts as using its image. The size shown is what removing the image really frees (its unique size). An image becomes removable once its stopped container is gone, so press **Look again**.
- **Volumes no container uses:** **never ticked for you**, because their data is gone for good once removed.
  - A volume kept from a stack that was taken down says so.
  - Removing any volume needs the word **delete** typed.
- **Build cache:** everything no build is using now.

Ticking shows how much will be freed. **Remove** then takes each one in turn, as a job you can watch:
- each is checked again just before it goes, and one in use by then is skipped;
- nothing is ever forced;
- running containers, images any container uses, and networks are never touched.

At the end the job says how much was freed and how much is free now. Every cleanup is in the audit log (`docker_cleanup`), with how many of each went, the volumes by name, and the space freed.

This was built and checked against a real Docker Engine 29.9. That is how it was found that plain `docker builder prune` leaves most of the cache (it frees only the dangling part), so the page uses `--all`.

### Under the hood
- **New root helper `adminpanel-dockerclean`:**
  - `preview` reads it all from `docker system df -v`;
  - `clean` takes JSON on stdin and runs `docker rm` (without `-v`), `docker image rm`, `docker volume rm` and `docker builder prune -a -f`, never with `-f` on the others;
  - it has its own sudo rule, and is in the self-check and in the package's removal.
- **New `dockerclean.py`:** `GET /api/docker/cleanup` and `POST /api/docker/cleanup/run`. These are administrators only (`roles.ADMIN_ONLY`), never from a phone, and only one cleanup runs at a time.
- **The tab is on every Services page,** and the Images page links to it.
- **The package's removal now also takes away the free-space helper's sudo rule** (`adminpanel-freespace`), which it had missed.
- **New `tests/test_docker_cleanup.py`,** with Docker stood in for by the answers a real Docker Engine gave.
- No new packages.

---

## v6.96.0: Container limits and restart policy (2026-12-03)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.96.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: change a container's limits and restart policy
A container's **Settings** tab starts with **Limits and restart** (administrators). It changes these at once, while the container runs. Nothing is recreated or restarted.

- **Memory (MB):** the most it may use. One app that leaks memory can then no longer take the whole server's.
- **CPUs:** such as 0.5, 1 or 2: the share of the processors it may use.
- **Restart:** never, after an error (with at most N tries if you like), always unless stopped by hand, or always.

Leave a box empty to keep it as it is.

**Good to know:**
- **A limit can be raised or lowered, not removed.** Docker cannot take a limit away from a container (setting 0 changes nothing), so the page says so instead of pretending.
- **A memory limit below what it uses now is refused.** The kernel would stop it for running out of memory. Choose more, or stop it first.
- **The swap limit is set with it, to twice the memory,** as `docker run --memory` does. Docker needs both changed together.
- **A container of a Compose project is left alone.** Its file would put the old values back at the next deploy. The page says to set `mem_limit`, `cpus` and `restart` in the file.
- **A container started with `--rm`** cannot get a restart policy, and the page says so.
- **Recreate and automatic updates keep the new values.**
- **Each change is in the audit log** (`container_limits`), with what was asked, and why when it was refused.

This was checked against a real Docker Engine 29.9: what `docker update` accepts, refuses and ignores.

### Under the hood
- **The Docker helper has a new command,** `limits ID MB|- CPUS|- RESTART|-`. It checks the server's memory and processors, reads what the container uses now (`docker stats`), and then runs `docker update`. A sudo rule is added for it.
- **New route `POST /api/containers/limits`** `{id, memory_mb?, cpus?, restart?, restart_max?}`, for administrators only (`roles.ADMIN_WRITE`, so never from a phone).
- **New `tests/test_container_limits.py`.** It covers the helper with Docker stood in for, that Recreate carries the values over, the route, roles and the page.
- No new packages.

---

## v6.95.0: Container and stack backups on the phone (2026-12-03)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.95.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: container and stack backups on the phone
This version is for AdminPanel Mobile 0.54.0. The app can now show the backups of a container or a stack, back one up now, and put one back. In the web panel, backups are for administrators, because a container's data can hold passwords and putting one back writes as root. So on the phone they are only for **an administrator on a full (not read-only) phone**.

What a phone gets:
- **Each container's and stack's backups,** newest first, with their sizes, and whether the backup place can be reached.
- **The schedule** set on the Backups page (6.94.0): whether this one is in it, when it runs, how many are kept, and its last results. A failed scheduled backup says why.
- **Back up now**, with or without stopping it while it is copied, followed as a job until it is done or failed.
- **Put back**, after the container's or stack's name is typed. What is there now is moved aside, not deleted, as on the web.

Deleting a backup and changing the schedule stay in the web panel.

### Under the hood
- **New `mobilecbackups.py`**, contract section 39 in `docs/mobile-api-v1.md`:
  - `GET /api/mobile/v1/container-backups`, for all of them or `?kind=...&name=...` for one;
  - `POST /container-backups/run` `{kind, name, stop}` and `POST /container-backups/restore` `{file, confirm}`, each with an Idempotency-Key;
  - `GET /container-backups/jobs/{id}` to follow one.
- **A new capability and feature, both `container_backups`.** The capability is true only for an administrator on a full phone.
- **Audit log:** `phone_container_backup` and `phone_container_restore` with the phone, besides the web's own entries. These, and `container_backup` and `container_restore`, now have names on the phone's Activity screen.
- **New `tests/test_cbackups_v1.py`**, with real sign-ins and paired phones through the whole app. It records 9 answers for the app (`*_695`).
- No new packages.

---

## v6.94.0: Scheduled container and stack backups (2026-12-03)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.94.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: scheduled container and stack backups
Container and stack backups (6.92.0) no longer need you to press **Back up now**. The **Backups** page has a new section, **Containers and stacks** (administrators):

- **Choose what to back up:** tick containers and stacks.
- **Choose when:** a time, and the days of the week (every day, or only some days).
- **Stop each one while it is copied** (on by default), for a clean copy of a database. It starts again right after, even when the copy fails.
- **Keep the newest N backups of each** (1 to 60, 10 by default). The same number now applies to **Back up now**.
- **Back them up now** runs the schedule at once.

At that time the panel backs each one up in turn, into the same backup place as the server backup. A container backup or restore that is already running is waited for, up to half an hour.

**When one fails** (the backup share is not connected, the disk is full, a container keeps no data...):
- it is an **alert** on the Alerts page, by email or chat, and on the phone (`container_backup_failed`);
- the alert stays until that container's or stack's next backup works, or it is no longer chosen.

The last 20 results are shown under the schedule, with the size of each backup or why it failed.

### Under the hood
- **The backup helper:** `cbackup KIND NAME STOP BY [KEEP]`. KEEP is 1 to 60; without it, 10 are kept, as before.
- **`cbackups.py`:**
  - `GET` and `PUT /api/containers/backups/schedule`, and `POST /api/containers/backups/schedule/run` (administrators only, like the other container backup routes; never from a phone);
  - a watcher that looks every 5 minutes whether a run is due;
  - the last 50 results are kept;
  - audited as `container_backup` with `scheduled`, and `container_backup_schedule` for a change of the settings.
- **Alerts:** kind `container-backup`, which the phone receives as `container_backup_failed` (contract section 5).
- **New `tests/test_cbackup_schedule.py`.** `tests/test_container_backups.py` also checks the number kept.
- `tests/test_audit_v1.py` looked for `abc"` anywhere in the answer, which a random request ID ending in "abc" matched about once in 4000 runs; it now looks for `"abc"` whole.
- No new packages.

---

## v6.93.0: Restart and shut down from the phone (2026-12-03)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.93.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: restart and shut down from the phone
Until now a phone could restart the server only through a two-person approval, which a server with one administrator can never give.

- **Scheduled reboot page, Phone:** a new switch, *Let administrators restart and shut down this server from the phone app*. It is **off by default**, and only an administrator can change it, from the web panel.
- **Switched on:** an administrator's phone (not a read-only one) restarts or shuts down the server at once, after typing the server's name. App 0.53.0 has the buttons.
- **Switched off:** the phone can only ask, and a different administrator approves. Shut down can now be asked for too, not only restart.
- **Always:**
  - nothing starts while a software update is running;
  - a retried request never restarts twice;
  - every attempt is in the audit log with the phone.

A server that is shut down does not come back by itself. Start it again from your provider's console or its power button.

### Under the hood
- **New `phonepower.py`:**
  - the web switch `GET`/`PUT /api/power/phones` (administrators only, never from a phone);
  - `GET /api/mobile/v1/power` and `POST /api/mobile/v1/power/{reboot|poweroff}`.
- **New capability `power_now` and feature `power`.** The phone contract has a new section 38.
- **Approvals take a new action, `poweroff`.**
- **New audit entries:** `phone_power_setting` and `power_failed` have names on the phone's audit screen.
- **New `tests/test_phone_power.py`**, with real sign-ins and paired phones through the whole app.
- No new packages: the sudo rule for `systemctl --no-block reboot` and `poweroff` is already installed.

---

## v6.92.0: Container and stack backups (2026-12-03)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.92.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: container and stack backups
A container keeps its data in folders and volumes, outside the image. You can now back that data up, and put it back, from the panel:

- **A container's page** has a **Backups** tab (administrators).
- **Each stack on the Compose page** has a **Backups** button (the box icon).

**Back up now** saves:
- the container's bind folders and named volumes;
- for a stack, those of all its containers, plus the stack's own folder (its file and `./` folders).

The backup goes into the **server's backup place** set on the Backups page: this server, a backup share or a disk. The server backup leaves these archives alone. The newest 10 of each container or stack are kept.

- **Stop it while it is copied** (on by default) stops what runs, copies, then starts it again, even when the copy fails. A database is then copied in one piece.
- **Left out, and said so:** Docker's socket, single files, and system folders such as `/etc`.

**Put back** returns the data to where it was:
- The containers are stopped meanwhile and started again.
- What is there now is **moved aside** (`FOLDER.before-restore-DATE`), not deleted, so you can go back. Delete it when all is well.
- A named volume that is gone is made again.
- If putting it back fails, everything is put back as it was.
- A stack whose file changed since: deploy it again afterwards.

**Safety:**
- An archive that names a system folder, or holds anything outside the folders its manifest names, is refused. A changed archive on a share cannot write anywhere else.
- Restoring needs enough free space and checks it first.
- Backups and restores are for administrators only, and audited.

### The guide: SSH keys and debugging
`docs/INSTALL.md`, section 5, has two new parts:
- **If a key is refused: `Permission denied (publickey,password)`.** What it means, and the three lines of `journalctl -u ssh` that tell you which case it is, each with its fix.
- **Guides that tell you to change SSH: what to keep and what to undo:**
  - don't turn SHA-1 `ssh-rsa` back on;
  - home folder 750, not 755;
  - don't leave a login key's private half on the server;
  - the panel's own key generator is safer.

Section 10, Troubleshooting, links to both.

### Under the hood
- **The backup helper** has `cbackup KIND NAME STOP BY`, `clist`, `cdelete FILE` and `crestore FILE BY`:
  - archives are named `adminpanel-ctr--KIND--NAME--DATE.tar.gz` and carry a manifest;
  - one container backup or restore runs at a time;
  - their sudo rules are added.
- **The helper now also checks that an archive was really written**, not only tar's exit code.
- **New `cbackups.py`:**
  - `GET /api/containers/backups`, plus `POST …/run`, `…/restore` and `…/delete`;
  - backups and restores are jobs followed at `/api/containers/jobs/ID`;
  - administrators only (`roles.ADMIN_ONLY`);
  - audited as `container_backup`, `container_restore` and `container_backup_delete`.
- **New `tests/test_container_backups.py`**, with real files and `tar` and Docker stood in for. It also runs as an ordinary user.
- No new packages.

---

## v6.91.0: SSH key check (2026-12-03)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.91.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: an SSH key check
Guides for web SSH terminals often tell you to turn old settings back on, loosen folders, or leave a key without a passphrase on the server. The panel now notices these things, says why they matter, and fixes them in one click.

**Security check** (Users → Security check) has two new items:
- **Old SHA-1 RSA signatures.** Warns when the SSH server accepts `ssh-rsa` (SHA-1) signatures, and names the file that turns them on, such as a guide's `/etc/ssh/sshd_config.d/99-allow-rsa.conf`. OpenSSH turned SHA-1 off by default in version 8.8.
- **SSH keys and home folders**, for every account that can sign in:
  - a home folder others can change (SSH then refuses that account's keys) or read;
  - `~/.ssh` or `authorized_keys` open to others;
  - weak keys (RSA under 2048 bits, DSA);
  - the private half of a login key kept in that same account's `~/.ssh` without a passphrase. Whoever can read that file can sign in.

**SSH server page:**
- **Turn SHA-1 off** writes `PubkeyAcceptedAlgorithms -ssh-rsa,ssh-rsa-cert-v01@openssh.com` into the page's own file. That file is read first, so it overrides any later file without changing it. As with every setting there, the change is checked with `sshd -t`, read back with `sshd -T`, and undone on any failure.
- **RSA keys keep working.** Current SSH programs, including the panel's own Terminal, sign with SHA-2 (`rsa-sha2-256` or `rsa-sha2-512`). This was tested with a 4096-bit PEM RSA key against OpenSSH 9.6.
- **Forget** stops overriding.

**SSH keys page:**
- **A card per account** with what it finds, and two fixes:
  - **Fix permissions:** home folder 750, `.ssh` 700, `authorized_keys` 600;
  - **Delete it from this server:** for a login key's private half. Only a file that really is the private half of a key that signs in to that account can be deleted, never a deploy key or anything else.
- **Keys with options are listed now**, including the `from="127.0.0.1,::1"` line the Terminal's **Generate a key pair for the panel** gives. Before, they were hidden as "other lines". There's a new **Works from** column, and RSA keys show their size.
- **Only from this server** limits a key to the panel's Terminal and Files: `from="127.0.0.1,::1"`, no forwarding. Then, even if the key leaks, it doesn't work from other computers.
- **Adding a key** now accepts options that only take power away (`from=`, `no-…-forwarding`, `no-pty`, `no-user-rc`, `restrict`). `command=` and `environment=` are still refused, and so are weak keys.

Nothing ever reads out a key: the checks report file names, sizes, fingerprints and yes or no.

### Under the hood
- **`adminpanel-sshkeys`:**
  - `parse_full` reads options and RSA sizes.
  - New commands: `health USER`, `restrict USER FINGERPRINT`, `fixperms USER` and `delete-private USER FILE`.
  - Each works as that user (links are never followed).
  - Private keys are recognised in OpenSSH and PEM (PKCS#1, PKCS#8) files. Their passphrase is detected, and they are matched to `authorized_keys` by fingerprint.
- **`adminpanel-sshd`:** `sha1 off`, `sha1 forget`, and `rsa_sha1` in `list`.
- **`adminpanel-audit`:** `check_ssh_sha1` and `check_ssh_keys`.
- **Sudo rules** allow exactly these commands.
- **Routes:** `GET /api/authkeys/health`; `POST /api/authkeys/restrict`, `/fixperms` and `/delete-private`; `POST /api/sshd/sha1`. Changes are for administrators only, audited as `sshkey_restrict`, `sshkey_fixperms`, `sshkey_delete_private` and `sshd_sha1`.
- **New `tests/test_ssh_keycheck.py`.** It makes its keys at run time, so none is kept in the repo.
- No new packages.

---

## v6.90.0: App templates on the phone (2026-12-03)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.90.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: app templates on the phone
This version is for AdminPanel Mobile 0.52.0. The app can now browse the same templates as **Containers → From a template**: the panel's own 15, the ready app + database stacks, and the LinuxServer.io catalog. It can also start one, or make it a stack. Starting containers and writing stacks are for administrators on the web, so on the phone this is only for **an administrator on a full (not read-only) phone**.

- **Start as a container.** Each template comes filled in for this server, as on the web:
  - ports moved off numbers in use, and the VPN when Quick VPN is set up;
  - folders under `/srv/apps/NAME`;
  - PUID, PGID and TZ;
  - shared memory.

  On the phone you choose the name, each port's number and who can reach it (all addresses, this machine only, or VPN only), and change the variables. A password the app wants is made on the phone and shown to copy. It goes through the same checks as the web's New container, and the phone follows the job until the container runs.
- **Make it a stack.** The stack file is written as the web's "Make it a stack" writes it, checked and saved by the stacks helper, then deployed. A phone never replaces a stack: a name already in use is refused. Passwords for a stack are made on the server and kept in its file, readable by root only; you see them in the Stacks editor on the web.
- **Not from here:** an app that needs privileged mode, the host's network, a device or Docker's socket can't be started, the same as on the web. One that only needs a capability that stacks allow (WireGuard, SWAG...) can be made a stack.

### Under the hood
- **New `mobiletemplates.py`**, contract section 37 in `docs/mobile-api-v1.md`:
  - `GET /api/mobile/v1/templates` returns short rows. `GET /templates/{id}` returns one template, filled in.
  - `POST /templates/{id}/run` `{name, ports, env}` takes only the template's own variables, one choice per port, and every password. It passes them to `containers.run_new`.
  - `POST /templates/{id}/stack` `{name}` uses `apptemplates.as_stack`, then the helper's save, then a deploy job.
  - `GET /templates/jobs/{id}` ends with the new container's id.
  - Both POST routes need an Idempotency-Key.
- **New capability** `templates` (administrators on a full phone) and the feature flag `templates`.
- **Audit log:** `phone_template_run` and `phone_template_stack`, with the phone, besides the web's own entries.
- **New `tests/test_templates_v1.py`**, which records 6 fixtures for the app (`*_690`).
- No new packages.

---

## v6.89.0: Stacks on the phone (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.89.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: stacks on the phone
This version is for AdminPanel Mobile 0.51.0. The app can now show your stacks and deploy, update or take one down. Stacks are for administrators in the web panel, since a stack's file can hold passwords, so on the phone they are only for **an administrator on a full (not read-only) phone**.

What a phone gets:

- **Each stack** with:
  - its state and how many of its containers run;
  - its services and their images and ports;
  - its containers, each opening its own details and log as before;
  - how many have a newer image;
  - its Quick VPN addresses;
  - whether it is updated automatically, or its last automatic update was rolled back.
- **The stack's log**, all services together, to follow.
- **Deploy** (`up -d`), **Update** (newest images, then `up -d`) and **Take down**, each as a job the phone follows until it is done or failed.

The compose file itself never goes to a phone. A phone cannot write, edit or delete a stack: that stays in the Stacks editor on the Compose tab.

### Under the hood
- **New `mobilestacks.py`**, contract section 36 in `docs/mobile-api-v1.md`:
  - `GET /api/mobile/v1/stacks` and `GET /stacks/{name}/logs`;
  - `POST /stacks/{name}/action` `{action: deploy|update|down}`, with an Idempotency-Key; the same key replays the same job;
  - `GET /stacks/jobs/{id}`.
- **New capabilities** `stacks_view` and `stack_actions` (administrators on a full phone), and the feature flag `stacks`.
- **Audit log:** phone actions are recorded as `phone_stack_deploy`, `phone_stack_update` and `phone_stack_down`, with the phone. The jobs still record their own `stack_deploy`, `stack_update` and `stack_down`.
- **New `tests/test_stacks_v1.py`**, which records 5 fixtures for the app (`*_689`).
- No new packages.

---

## v6.88.0: Automatic updates (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.88.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: automatic updates, with rollback
**Containers → Automatic updates** (administrators): tick the containers and stacks to keep up to date, and choose a time of day and how long to watch each update (90 seconds by default).

Every day at that time, the panel asks each image's registry for a newer version, as **Check now** does. Then, for each ticked one that has a newer image:

- **A container:** the newest image, with the same settings (as Recreate). The new container is then **watched**. If it stops, restarts, or reports unhealthy in that time, or its health check never passes, it is removed, and the old container is renamed back and started, exactly as it was.
- **A stack:** pull, then `up -d`, then its containers are watched. If one breaks, every service whose image changed gets its previous image back, and the stack runs as before.

**After a rollback:** the update is **held**. It is not tried again for the same version, only when the registry has yet another one, or when you press **Try again**. While it is held it is an alert on the Alerts page, in email or chat, and on the phone (`container_update_rolled_back`). An update that worked is a phone event (`container_auto_updated`).

**Run now** does the same at once. **Last runs** lists what was updated, rolled back or skipped, and why: stopped, gone, part of a stack, or held.

**Not updated automatically:**
- Stopped containers and stacks.
- A container that belongs to a Compose project: tick its stack instead.
- An image pinned to a digest. One pinned to a version tag only gets newer builds of that tag.

### Under the hood
- **The Docker helper:** new `autoupdate ID BY SECONDS` (30 to 600) for a running container. It is Recreate plus `watch`, and exits with code 4 after a rollback. Recreate itself behaves as before.
- **The stacks helper:** new `autoupdate NAME SECONDS`. It records each service's image, runs pull and `up -d`, then `watch_stack`. On a failure it re-tags the previous images and runs `up -d` again (exit code 4).
- **The sudo rules** allow both commands.
- **New `autoupdate.py`:**
  - The daily run, checked every 5 minutes against this server's clock. When switched on after today's time, the first run is tomorrow.
  - `plan`, `run_once`, the held rollbacks, the last 50 results, and the alerts and phone events.
  - Routes `GET /api/containers/autoupdate` for anyone signed in. `PUT …/settings`, `POST …/run` and `POST …/release` (Try again) are for administrators only (`roles.ADMIN_WRITE`).
  - Audited as `container_auto_update`, `container_auto_update_settings` and `container_auto_update_release`.
- **New `tests/test_auto_update.py`.** Contract section 7 lists the two new phone events.
- No new packages.

---

## v6.87.0: Stacks on the Quick VPN (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.87.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: stacks on the Quick VPN, with no extra step
A stack can now say which of its ports belong on the Quick VPN, at the top of its file:

```yaml
x-adminpanel:
  vpn: [3001]
services:
  app:
    ports:
      - "127.0.0.1:3001:3001"
```

- **Check and Save** make sure each listed port is published on *this machine only* (127.0.0.1) over TCP. Check says which ports will go on the VPN.
- **After a deploy or an update that worked,** the panel passes those ports on from this server's VPN address. The job says where to open each one (for example `10.77.0.130:3001`).
  - A port the stack no longer lists is taken off the VPN.
  - If Quick VPN isn't set up, the job says so and the ports stay on this machine.
- **Deleting the stack** takes its ports off the VPN. A port the stack didn't put there, such as one you added by hand or another container's, is never touched.
- **Templates made into stacks** (6.86.0) write this setting themselves when Quick VPN is set up, so a stack from a template opens over the VPN as soon as it is deployed.
- **Stack cards** show "on the VPN: port …".

### Under the hood
- **The stacks helper:**
  - `vpn_wish` checks `x-adminpanel: vpn` against Docker's reading of the file.
  - The list is kept in the stack's `meta.json`, and `list` and `check` return it.
  - Nothing in the helper touches the VPN.
- **`compose.py`:**
  - `vpn_after` runs after a successful deploy or update, using `vpnports.add` and `vpnports.remove`.
  - It remembers which ports each stack put on the VPN (`stack_vpn_ports`), so it only ever takes off its own.
  - Delete returns `vpn_removed`.
- **`vpnports.remove`** is now shared by the route and stacks. Both are audited as before (`vpn_port_add`, `vpn_port_remove`).
- **New `tests/test_stack_vpn.py`.**
- No new packages.

---

## v6.86.0: Templates as stacks (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.86.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: templates as stacks
Any template can now become a **stack**: a Compose file that opens in the Stacks editor (Compose tab), where you read it, change it, then **Check** and **Save and deploy**. Nothing is saved or started before that, and the stacks helper checks the file as it always does.

- **Apps with their database,** in the new kind **App + database**:
  - **Nextcloud with MariaDB**
  - **WordPress with MariaDB**
  - **Gitea with PostgreSQL**

  The app reaches its database by the name `db`. The database is never published. One random password is used by both, and MariaDB's root password is another.
- **Apps that need a capability:** 7 LinuxServer.io apps can only run with a capability that stacks allow (`NET_ADMIN` or `IPC_LOCK`): wireguard, swag, mullvad-browser, vscode, vscodium, github-desktop and mysql-workbench. They now offer **Make it a stack** after a pointer to their instructions.
- **Still refused:** apps that need privileged mode, the host's network, a device, Docker's socket or a system folder (plex, kasm, homeassistant...). Stacks refuse those too, and the page says so.
- **Every other template** has **Make it a stack instead** under the form. Use it when you'd rather keep the app as a file you can change and redeploy.

A stack made from a template:
- names the container after the stack;
- keeps its folders inside the stack (`./config` is `/srv/adminpanel-stacks/NAME/config`);
- moves ports that are taken to the next free number.

**Ports on the VPN:** with Quick VPN set up, an app's web page is published on 127.0.0.1. The file and the editor tell you to add that port under **Containers → Ports on the VPN** after deploying. What the app's instructions mention but the template doesn't fill in is listed as comments at the top of the file.

**Passwords** for a stack are made on the server, unlike the form's. The stack file keeps them anyway (readable by root only), and they appear once, in the editor.

### Under the hood
- **`apptemplates.py`:**
  - `STACKS` holds the ready pairs, and `build_stack` writes the Compose file.
  - `pick_ports` is the port choice now shared by the form and stacks.
  - New route `POST /api/containers/templates/stack` (`{id, name}` → `{name, yaml, vpn_ports}`), for administrators only. It refuses a template that stacks can't run either.
- **`lsiocatalog.py`** marks `cap_add` and `stack_ok`: the image's only needs are capabilities the stacks helper allows. Its list of refused capabilities is tested against the helper's.
- **The hand-over:** the Containers page passes the file to the Stacks editor through the tab's `sessionStorage`, read once and removed. If the browser won't store it, the file is shown to copy instead.
- **New `tests/test_template_stacks.py`:** every template that may be a stack (about 200) passes the stacks helper's checks, both as written and as Docker reads it. It also covers passwords, ports, the route and the hand-over.
- No new packages.

---

## v6.85.0: The LinuxServer.io catalog as templates (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.85.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the whole LinuxServer.io catalog as templates
**Containers → From a template** now lists every image LinuxServer.io maintains, about 200 more apps, after the panel's own 15. A **kind** menu (Games, Media Servers, Programming, Remote Desktop...) and the search help you find one.

Each app fills in the New container form with the settings from its LinuxServer.io instructions, the same way as the panel's own templates (6.83.0):

- **Ports** keep their usual number when it is free. One that is taken moves to the next free number.
- **Folders** go under `/srv/apps/NAME`, named after the folder inside the container (`/config` becomes `/srv/apps/emby/config`). A folder marked `:ro` in the instructions is filled in as read only.
- **Variables:** PUID and PGID are yours, and TZ is this server's. A password-like variable (`*_PASSWORD`, `*_KEY`, `*_TOKEN`) with a placeholder value gets a new random password made in your browser.
- **Shared memory** (`shm-size`) is filled in where the instructions ask for it, as they do for every desktop-in-a-browser app.
- **What is optional** (more ports, folders, variables, a graphics device for video) is listed under the form in words. You add what you need.

A few apps can't work without something the form deliberately doesn't offer. Examples:
- privileged mode: `kasm`
- the host's network: `plex`, `homeassistant`
- a capability: `NET_ADMIN` for `wireguard` and `swag`
- a device: `/dev/dvb`
- Docker's own socket

These apps are shown faded with what they need. Clicking one explains why and links to its instructions; set it up as a stack in the Compose tab if you trust it. Deprecated images are left out. An app that one of the panel's own templates already covers (Blender, Jellyfin, code-server...) is shown once, as the panel's own.

**Where the list comes from:** the package carries a copy of LinuxServer.io's list, so nothing is downloaded just to show the templates. **Update the list** downloads the newest one from `api.linuxserver.io`. It is kept, and used instead of the copy, until the next update. A list that can't be read, or has fewer than 20 usable images, is refused, and the one in use is kept.

### Under the hood
- **New `lsiocatalog.py`:**
  - `trim` keeps only the fields that are used.
  - `convert` turns one image into a template: its required ports, folders, variables and shm-size; its `needs`; and its optional `extras` in words.
  - `refresh` downloads the newest list: at most 8 MB, with a 25 s time limit.
- **The built-in copy** is `/usr/share/adminpanel/lsio-catalog.json`, made from each image's `readme-vars.yml` the way LinuxServer.io's own API makes it. `tools/lsio-catalog.py` refreshes it from the API before a release.
- **Routes:**
  - `GET /api/containers/templates` adds the catalog's templates (`source: "linuxserver.io"`, `needs`, `extras`) and `lsio` (`count`, `updated`, `source`).
  - New `POST /api/containers/templates/refresh`, for administrators only, audited as `lsio_catalog_refresh`.
- **Image names:** `lscr.io/linuxserver/x`, `ghcr.io/linuxserver/x` and `linuxserver/x` count as the same image for "Already here".
- **Tests:** `tests/test_app_templates.py` now checks that every catalog image either passes the route's and the Docker helper's checks unchanged, or is marked with what it needs. It also checks the refresh with good, bad, too large and unreachable answers.
- **Also fixed:** the Containers page's alert line no longer stops on an unexpected answer.
- No new packages.

---

## v6.84.0: Container alerts (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.84.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: alerts for containers in trouble
Once a minute the panel looks at every container. It raises an alert when a container:

- **is unhealthy:** its own health check fails. The alert includes the check's last words. *Critical.*
- **keeps restarting:** 3 restarts in 15 minutes, or Docker is restarting it right now. *Critical.*
- **ran out of memory:** Docker stopped it for using all the memory it may use. The alert stays for an hour, even after the container starts again. *Critical.*
- **stopped with an error:** its exit code isn't 0, and it stopped in the last day. A `docker stop` (codes 137 and 143) doesn't count. *Warning.*
- **uses a lot of CPU:** over 90% of the whole server (192% on 2 CPUs counts as 96%) for 10 minutes. *Warning.*
- **uses a lot of memory:** over 90% of its memory limit, or of the server's memory, for 5 minutes. *Warning.*

These alerts appear on the Alerts page and in email, Telegram or WhatsApp when those are on, once per problem, like every other alert. They also go to the phone as `container_unhealthy`, `container_restarting`, `container_oom`, `container_exited`, `container_cpu_high` and `container_memory_high`. Each one opens the Containers screen, and app 0.50.0 already handles them.

On the **Containers** page, a line says how many problems there are now and lists them, each linked to its container. Administrators get **Alert settings**:
- turn the watching on or off;
- set the CPU and memory limits and for how many minutes;
- mute containers. A muted container's problems still show on the Alerts page, under muted, but nobody is told.

### Under the hood
- **The Docker helper** has a new read-only command, `health`: one `docker inspect` for every container, returning:
  - its state, health check and failing streak;
  - its restart count;
  - whether it was stopped for running out of memory;
  - its exit code;
  - its restart policy and memory limit.

  No environment and no labels are read except the Compose project. Its sudo rule allows `health` with no arguments.
- **New `containerhealth.py`:**
  - The watcher takes one sample a minute (plus `docker stats` while something runs and the alerts are on).
  - Short histories live in memory only: restart counts over 15 minutes, since when a container is over a limit, and out-of-memory stops seen in the last hour.
  - Routes: `GET /api/containers/health` for anyone signed in, and `PUT /api/containers/health/settings` for administrators (`roles.ADMIN_WRITE`), audited as `container_alert_settings`.
- **Wiring:** `alerts.container_alerts` feeds the Alerts page, and `mobileevents.classify` maps these alerts to the 6 phone events. Contract sections 7 and 35 in `docs/mobile-api-v1.md`.
- **New `tests/test_container_health.py`.**
- No new packages.

---

## v6.83.0: App templates (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.83.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: start an app from a template
**Containers → From a template** lists 15 well-known apps, most of them from linuxserver.io:

- **Desktop apps:** Blender, Firefox, LibreOffice
- **Development:** code-server
- **Media:** Jellyfin, qBittorrent
- **Files:** Nextcloud, Syncthing
- **Tools:** Heimdall, Uptime Kuma, Vaultwarden, Grafana
- **Web:** nginx
- **Databases:** PostgreSQL, MariaDB

Choosing one fills in the New container form. You read it, change what you like, and press Start as usual. Nothing is downloaded until then.

- **Folders** go under `/srv/apps/NAME` (missing ones are made, as in 6.81.0), and they follow the name while you change it. A folder you edited by hand is left alone.
- **PUID and PGID** come from your own account (or the first ordinary account), so the app's files belong to you. **TZ** is this server's time zone.
- **Passwords** that an app wants, such as code-server's `PASSWORD` or the database root password, are made at random in your browser. The server never makes or sends one. Copy them before you start: afterwards only their names are shown.
- **Ports** keep their usual number when it is free. One that is taken here (listening, published by another container, or on the VPN) moves to the next free number, and the form says so. 22, 80, 443 and 8443 are never suggested.
- **Who can reach it:** a database is on *this machine only*. An app's own page is on *VPN only* when Quick VPN is set up; otherwise it is on all addresses, with a warning saying what that means.
- **Shared memory** is 1024 MB for the desktop apps (Blender, Firefox, LibreOffice), which need it.
- A template already running here says so, and the second copy gets its own name, ports and folders.

The templates are built into the panel and do nothing beyond what the New container form can do. No privileged mode, devices or system folders are used, and the Docker helper checks them exactly like a container you fill in yourself.

### Under the hood
- New `apptemplates.py` holds the catalog. `GET /api/containers/templates` returns each template with this server's PUID, PGID and time zone, its ports moved off numbers in use, its listen choice, and which containers use its image. It is for administrators only (`roles.ADMIN_ONLY`).
- `static/containers.html` and `static/page/containers.js` add the picker (search, grouped by kind, app logos when they are on) and fill the form; `addPort`, `addVol` and `addEnv` take starting values.
- New `tests/test_app_templates.py`: every template passes the route's and the Docker helper's checks, plus ports, listen choices, passwords and roles.
- No new packages.

---

## v6.82.0: VPN addresses and updates for the phone (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.82.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: VPN addresses and updates for the phone
This version is for AdminPanel Mobile 0.50.0. The phone's Containers screen can now show two more things:

- **Where to open a container over Quick VPN:** each container row lists its ports that are on the VPN only (6.81.0), such as `10.77.0.130:3001`, and each port in a container's details says its VPN address.
- **Whether its image has a newer version,** from the daily check (6.80.0). The row has carried `update` since 6.80.0; the details now carry `update` (`{status, ref, error}`) too.

Nothing changes on the web pages.

### Under the hood
- `GET /api/mobile/v1/containers`: each row gets `vpn`, the list of VPN addresses of its ports published on 127.0.0.1 that Quick VPN passes on, or empty. A missing or broken VPN helper gives empty lists, never an error.
- `GET /api/mobile/v1/containers/{id}`: each port gets `vpn` (the address, or null), and the details get `update`. Contract section 35 in `docs/mobile-api-v1.md`.
- New `tests/test_containers_v1_vpn.py`, which records 2 fixtures for the app (`*_682`).
- No new packages.

---

## v6.81.0: Containers on the VPN only, and fixes (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.81.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: containers on the VPN only
**The problem:** a container's port timed out over Quick VPN. Quick VPN lets its devices reach this server only. A port Docker publishes is not answered by this server: Docker forwards it into the container's own network, which that isolation refuses, so the browser waits until it gives up.

**What 6.81.0 does:**
- **New container**, under *Published ports*, now asks who can reach each port:
  - **all addresses**, as before;
  - **this machine only** (127.0.0.1);
  - **VPN only**, shown when Quick VPN is set up, for TCP ports. The container publishes the port on 127.0.0.1, and the panel then listens on this server's VPN address with the same port and passes each connection on. For example, Blender becomes `https://10.77.0.130:3001`. For the VPN this is traffic to the server itself, so its isolation stays as it is. The port cannot be reached from the internet or the local network at all, whatever the cloud firewall says.
- **A new *Ports on the VPN* section** on the Containers page (administrators) lists these ports, shows whether something answers behind each, and adds or removes one. Use it for a container you started another way, such as a stack with `ports: ["127.0.0.1:3001:3001"]`.
- **Under the hood:** a small systemd socket per port (`adminpanel-vpnport-PORT.socket`, listening on the VPN address only) and `systemd-socket-proxyd`, part of systemd, running locked down. A ufw rule lets the VPN network in to that address and port. Removing the port removes all three. Uninstalling the panel removes them too.

### Fixed
- **A missing folder** given under *Volumes and folders* is now made before the container starts, as `docker run -v` would, after the usual checks. Before, Docker refused with "bind source path does not exist". The job says "Made the folder …".
- **Docker's real error** is shown: New container, Recreate and Remove used to show only Docker's last line ("See 'docker run --help'."), which hid the reason on the line before it. Now you see, for example, "port is already allocated" or "bind source path does not exist".
- **A start that fails** (a port in use, say) no longer leaves a half-made container behind that blocks the name for the next try.
- **A missing Docker Compose** is said plainly in the stack editor and on the Compose page, with the package to install. Before, the editor only showed "Run 'docker --help' for more information".

### Also new
- **Shared memory (MB)** in New container (`--shm-size`). Desktops in a browser, such as linuxserver.io's Blender, want 1024. **Recreate** now carries a container's shared memory over (it used to refuse such a container).
- **The Firewall page** says when containers publish ports on all addresses: ufw's rules do not apply to those, because Docker lets them in first. New container's help says the same.

### Under the hood
- **New root helper `adminpanel-vpnports`,** with the commands `list`, `add PORT BY`, `remove PORT` and `check`:
  - its sudo rule, self-check entry, postrm cleanup and build entry;
  - it refuses: no Quick VPN, the system's own ports (22, 80, 443, 8443), a port already on the VPN, and a port something already serves on all addresses (that would not be VPN only).
- **New routes:** `GET /api/containers/vpnports`, and `POST /api/containers/vpnports/add` and `/remove`, for administrators only (`roles.ADMIN_WRITE`), audited as `vpn_port_add` and `vpn_port_remove`.
- **`POST /api/containers/run`** takes `ip: "vpn"` per port and `shm_mb`. It refuses VPN only for UDP, without Quick VPN, or for a port already on the VPN, before anything starts.
- **`adminpanel-docker`:** new `docker_error()`, `make_missing()`, and `shm_mb` in `build_run`. `spec_from` carries `ShmSize`.
- **`adminpanel-stacks`:** `last_error()` picks the real line and recognises a missing Compose, and the list gives `compose`.
- **New `tests/test_vpn_ports.py`** covers:
  - the helper: the units it writes, ufw, refusals, list, remove, no VPN, no `systemd-socket-proxyd`;
  - Docker's error lines, missing folders, shared memory, the removed leftover container, Recreate's shared memory;
  - a missing Compose;
  - the routes and roles, New container's VPN only from start to finish, the audit log, and the pages.
- **No new packages:** `systemd-socket-proxyd` comes with systemd, `ss` with iproute2.

---

## v6.80.0: Update alerts for containers (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.80.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: update alerts for containers
Once a day the panel asks each image's registry (Docker Hub, GitHub's ghcr.io, lscr.io and others) whether there is a newer version of the image every container runs, like Watchtower or Diun, but without changing anything. You choose when to update.

- **How it checks:** only the image's *digest* is asked for (a small HEAD request), so nothing is downloaded and Docker Hub's download limit is not touched. Docker kept the digest each image had when it was downloaded, and the panel compares the two.
- **On the Containers page:**
  - a line says how many containers have a newer image, and when the last check ran;
  - **Check now** asks again (operators and administrators, at most once every two minutes);
  - **Check every day** switches the daily check off and on (administrators);
  - a new **Updates** count in the strip shows only those containers;
  - each such card says **Update available** (the registry has a newer version) or **Newer image here** (it is downloaded already, but the container still runs the old one).
- **On a container's page:** a note above the tabs says so, and tells you what to do:
  - most containers: press **Recreate**;
  - a Compose container: use **Update** on its stack, or *Pull images* then *Apply*.
- **On the Compose page:** a stack's card shows **1 update** (or more), and its containers with a newer image get ⬆. **Update** (⬇) brings them up to date.
- **On the Images page:** **Newer version** or **Newer one here** on the images such containers use.
- **Alerts:** each container with a newer image is an alert on the Alerts page and in email or chat, once per container. It also goes to the phone (`image_update`, which opens its Containers screen). After a Recreate or a stack Update, the alert and the tags go away at once.
- **What it cannot check:** some containers show no tag, and the line counts those it could not check (hover over it to see why):
  - images that need a password (private registries);
  - images that were built on this machine;
  - containers pinned to one version (`name@sha256:...`, which never changes);
  - checks while there is no internet.

### Under the hood
- **New module `imageupdates.py`:**
  - it does the registry conversation (an anonymous token when asked, one https redirect such as lscr.io to ghcr.io, and the digest from the HEAD answer or, failing that, worked out from the manifest);
  - it compares digests and keeps the results in `data/image-updates.json`. Results older than 8 days are not shown;
  - the daily check starts a few minutes after the panel does;
  - it adds `alerts.image_update_alerts` and `mobileevents.classify` → `image_update`.
- **`adminpanel-images`:** the list now gives each image's registry digests (`docker images --digests`).
- **Routes:**
  - `GET /api/containers/updates`, for everyone signed in;
  - `POST /api/containers/updates/check`, for operators and administrators;
  - `POST /api/containers/updates/settings`, for administrators only (`roles.ADMIN_WRITE`);
  - checks and the switch are audited (`image_updates_check`, `image_updates_checked` with how many it found, `image_updates_settings`).
- **The lists carry an `update` field:** containers, a container's details, a stack's containers (and `updates` per stack), images, and the phone's container rows (`update`: `update`, `downloaded`, `current`, `unknown`, `pinned`, `local` or empty).
- **New `tests/test_image_updates.py`** covers:
  - image names;
  - the registry conversation, with the network stood in for: Docker Hub's token, a redirect, a registry without HEAD digests, a missing name, a private registry, no network;
  - all six statuses;
  - alerts and phone events, switching off, results that are too old, forgetting after Recreate or Update;
  - the routes and roles, the audit log, the lists and the pages.
- **No new packages.**

---

## v6.79.0: Docker containers for the phone app (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.79.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Docker containers for the phone app (server side)
The server now offers the phone app a **Containers** screen, through the phone API (`features.containers`). It needs the matching AdminPanel Mobile release.

- **The list:**
  - every container with its app logo, state, health, image and ports, running ones first;
  - how many are running, stopped and unhealthy;
  - live CPU and memory when the screen asks for them.
- **One container:**
  - its state (started, ended, exit code, health), restarts, ports, networks, folders and volumes;
  - **only the names of its variables**, never their values, even for administrators, because a value can be a password whose name does not give it away.
- **Its log:** the last 100, 300 or 1000 lines, and the new lines after a time, so the app can follow it.
- **Start, stop and restart:**
  - for operators and administrators on a full phone (`container_actions`), the same as the Containers page;
  - not for viewers or read-only phones;
  - each one needs an Idempotency-Key, so a retry never acts twice, and goes in the audit log with the phone.
- **Not on the phone:** making, removing or recreating containers, and the console.

### Under the hood
- **New module `mobilecontainers.py`**, contract section 35 in `docs/mobile-api-v1.md`:
  - `GET /api/mobile/v1/containers?stats=0|1`;
  - `GET /api/mobile/v1/containers/{id}`;
  - `GET /api/mobile/v1/containers/{id}/logs?tail=&since=`;
  - `POST /api/mobile/v1/containers/{id}/action`;
  - `GET /api/mobile/v1/containers/logo/{icon}`: the app logo as base64 inside the envelope, like the distribution logo, so it comes over the phone's pinned connection. Only PNG, at most 200 KB; otherwise null.
- **Capabilities:** the new `container_actions` is worked out by `roles.decide()`, like the others. `features.containers` is on.
- **`roles.PHONE_POST`** now includes `/api/containers/action` (start, stop, restart only), like `/api/units/action`.
- **New `tests/test_containers_v1.py`:**
  - it covers roles and capabilities, the list with and without stats, logos (and null for anything that is not a small PNG), Docker stopped or missing, the details with names only, the log and its limits, actions with Idempotency-Key and replay, the audit log with the phone, and the web routes that stay closed to phones;
  - it records 8 fixtures for the app's tests (named `*_679`).
- **No new packages.**

---

## v6.78.0: A stack's containers, its log, and Update (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.78.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a stack's containers, its log, and Update
On the **Compose** page, each stack made in the panel now does more:

- **Its containers** are listed on its card, each with a dot for its state (green running, red stopped). Click one to open that container's own page: log, live use, console and settings.
- **Log (📄)** shows the log of every service of the stack together, in time order, each line marked with its service:
  - choose the last 100, 300, 1000 or 5000 lines, or all of it;
  - **Follow** shows new lines every 2 seconds;
  - **Times** shows when each line was written;
  - the search shows only the lines with your text, marked.
- **Update (⬇)** downloads the newest version of each service's image, then makes again only the containers whose image changed (`docker compose pull`, then `up -d`). Its progress shows as it goes.
  - Volumes and the stack's folders stay.
  - If a download fails, nothing is changed.
  - The compose file is checked again first, as before every deploy.

Like the rest of stacks, these are for administrators only, and every update goes in the audit log.

### Under the hood
- **`adminpanel-stacks`:**
  - the list gives each stack's containers (id, name, service, state, image), from one `docker ps -a`;
  - new `logs NAME [LINES [SINCE]]` (`docker compose logs --no-color --timestamps`);
  - new `update NAME`. It checks the file, runs `docker compose pull`, then `up -d --remove-orphans`, and stops before `up` when a download fails.
- **The sudo rule** adds `logs *` and `update *`.
- **New routes:** `GET /api/compose/stacks/logs` (with `tail` and `since`, returning `now`) and `POST /api/compose/stacks/update`, a job followed at `/api/containers/jobs/ID`. Both are covered by the administrators-only `/api/compose/stacks` rule.
- **New `tests/test_stack_logs.py`** covers:
  - the containers of each stack;
  - the log command and its refusals;
  - update: pull then up, a failed download changing nothing, and the file checked first;
  - the routes and roles, the audit log, the sudo rule and the page.
- **No new packages.**

---

## v6.77.0: A page for each container, and Recreate (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.77.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a page for each container, and Recreate
Clicking a container on the **Containers** page now opens its own page, like Portainer's. It has a header with the app's logo, its state and image, and the buttons **Stop/Start**, **Restart**, **Recreate** and **Remove**. The page has five tabs:

- **Overview:** when it started or ended and how (exit code, out of memory), restarts and their policy, health, command, user, host name, network, published ports, limits, the disk it uses, and its id.
- **Log:**
  - choose the last 100, 300, 1000 or 5000 lines, or all of it;
  - **Follow** shows new lines as they come, every 2 seconds;
  - **Times** shows when each line was written, in your local time;
  - **Wrap** wraps long lines;
  - the search shows only the lines with your text, marked;
  - **Download** saves what is shown as a `.log` file.
- **Live use:**
  - CPU, memory, network in/out, disk read/write and processes;
  - two graphs of the last 10 minutes, sampled every 5 seconds, only while the tab is open.
- **Console** (administrators): the shell inside the container, as before, now with more room.
- **Settings:** ports, storage (folders and volumes), networks with addresses and MAC, variables (values for administrators only, and secrets always hidden) and labels.

The tab you are on is kept in the address, such as `#log`, so a link or a reload opens the same tab.

**Recreate** (administrators) is Portainer's *Recreate* with *Pull the latest image*:
- The newest version of the container's image is downloaded, with its progress shown. If it is the same as the one the container already has, nothing is changed.
- If there is a newer one:
  1. the container is stopped and set aside;
  2. a new one is made from the new image, with the same name, ports, folders, volumes (anonymous ones too, so no data is lost), variables, restart policy, limits, network, user, command and labels;
  3. the old container is removed. Its volumes stay.
- A container that was stopped stays stopped.
- **If the new container does not start** (for example, a port is taken), it is removed and the old one is put back as it was.
- **Only settings the panel can carry over exactly** are recreated. A container with anything else is left alone, and the page says why: privileged mode, devices, extra capabilities, a fixed address, several networks, an entry point of its own, `-it`, log options and the like. A Compose container is recreated by its project, with *Pull images* then *Apply* on the Compose page.
- A container started from New container can always be recreated, unless it mounts a system folder that New container refuses, such as `/etc/localtime`.
- The old image is kept. Remove it on the Images page when nothing needs it.

Every recreate goes in the audit log.

### Under the hood
- **`adminpanel-docker`:**
  - `logs ID [LINES [SINCE]]`: the line count is 100, 300, 1000, 5000 or all, and SINCE is in whole seconds. A long log is still cut to its last part.
  - new `recreate ID BY`. It reads the container and its image (`spec_from`), refuses anything it cannot carry over, and passes the rest through the same checks as New container (`build_run`, which now also takes the container's own labels). Then it pulls, stops, renames, runs, and removes the old container, or puts it back if the run fails.
- **The sudo rule** adds `recreate *`.
- **Routes:**
  - `GET /api/containers/logs` takes `tail` and `since` and returns `now`;
  - new `POST /api/containers/recreate`, a job for administrators only (`roles.ADMIN_WRITE`);
  - `GET /api/containers/inspect` also gives the logo.
- **Pages:** the new page is `static/container.html` and `page/container.js`. The details, console and log moved there from the Containers page. A job that already ended no longer opens anything when you come back to the Containers page.
- **New `tests/test_container_page.py`** covers:
  - what is carried over (only the container's own variables and labels, ports, folders, volumes and limits);
  - 17 kinds of refusal;
  - the recreate steps with Docker stood in for: no newer image, a recreate, a failed start that puts the old container back, a stopped container, and a refused one;
  - the log arguments, the routes and roles, the audit log, the sudo rule and the page.
- **No new packages.**

---

## v6.76.0: App logos on the Docker pages (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.76.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: app logos on the Docker pages
Cards on the **Containers** and **Images** pages, and the **Stacks** on the Compose page, now show the logo of the app when it is a known one: Jellyfin, nginx, PostgreSQL, Portainer, Pi-hole, Home Assistant, Nextcloud, Vaultwarden, Gitea, Sonarr and thousands more. Other cards keep the drawn icon.

- **Where the logos come from.** The panel ships no logos. They come from the open [dashboard-icons](https://github.com/homarr-labs/dashboard-icons) catalog (Apache License 2.0; each logo belongs to its project). Each logo is downloaded from GitHub the first time a page needs it, then kept on this machine.
- **How a logo is picked.** From the image's name: `lscr.io/linuxserver/jellyfin:latest`, `jellyfin/jellyfin` and `ghcr.io/…/jellyfin` all get Jellyfin's. Common renames are known too, such as `pihole/pihole` → Pi-hole, `vaultwarden/server` → Vaultwarden, `postgres` → PostgreSQL and `node` → Node.js.
- **Choosing a logo by hand.** Give a container the label `adminpanel.icon=NAME`, using a name from the catalog. In a stack:
  ```yaml
  labels:
    adminpanel.icon: jellyfin
  ```
- **Your own logo.** Put a PNG in `/etc/adminpanel/container-logos/NAME.png`. It is used before the catalog, and also when logos are switched off.
- **On or off.** Administrators have a **Show app logos** switch next to *New container*. When it is off, nothing is downloaded and the drawn icons show.
- **With no internet,** the cards show the drawn icons, as before.

### Under the hood
- **New module `containericons.py`:**
  - **The catalog's list of names** (`tree.json`) is kept in `data/icons`. It is fetched again in the background once a week.
  - **The logos:** only PNG files are fetched and served, never SVG, which could carry scripts. Each must start like a real PNG and be at most 512 KB, and its name must be in the catalog. A failed one is tried again after an hour.
  - **Each logo is served** with `nosniff` and a `sandbox` content policy.
- **New routes:**
  - `GET /api/containers/logo/NAME.png` and `GET /api/containers/logos`, for everyone signed in;
  - `POST /api/containers/logos`, for administrators only (`roles.ADMIN_WRITE`), and audited.
- **The container, image and stack lists** now carry an `icon` field. The Docker helper passes the `adminpanel.icon` label on.
- **New `tests/test_container_logos.py`** covers:
  - 13 image names and their logos;
  - the catalog and PNG downloads, with the network stood in for;
  - a non-PNG refused, and names outside the catalog never fetched;
  - the local folder, and the switch;
  - the routes and roles, the audit log, the lists and the pages.
- **No new packages.**

---

## v6.75.0: The Images page in the style of Portainer (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.75.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Images page in the style of Portainer
The **Images** tab now looks like the Containers, Volumes and Docker networks pages.

- **The disk line** says how much space images use, and how much removing the unused ones would free.
- **The count strip:** Total, In use, Unused, Dangling. Click one to show only those.
- **Sort by** Name, Size (largest first) or Age, and **search** by name, id or container.
- **One card per image**, with each image shown once even when it has several names (for example `nginx:1.27` and `nginx:latest`):
  - its size, when it was made, and all its names;
  - **which containers use it**, by name. A stopped container counts, because Docker keeps its image.
- **Details (ⓘ)** opens the image's facts:
  - the system it is built for and its number of layers;
  - what it runs, the ports it offers and its data folders;
  - its variables, with secret-looking values hidden;
  - its labels and digests.
- **Start a container (▶)** opens *New container* on the Containers page with that image already filled in. For administrators.
- **Download an image** (administrators): type a name such as `nginx:1.27`. The download's progress shows by parts, as on the Containers page, and carries on if you leave the page.
- **Removing:**
  - **Remove (🗑)** works on an image no container uses. An image with several names loses all of them, never forced.
  - **Prune dangling images** removes nameless leftovers of updates, as before.
  - **Remove all unused images** (administrators) removes every image no container uses. They are downloaded again when needed.
- **On the Containers page,** the image list in *New container* now offers every name of every image.

Every removal and prune goes in the audit log.

### Under the hood
- **`adminpanel-images`:**
  - its list groups the names of each image (`tags`) and adds `used_by`, `created_at`, and the disk use from `docker system df`. The fields other pages already read stay as they were.
  - new command `inspect ID`;
  - new command `prune-unused` (`docker image prune -a`);
  - `remove` refuses an image a container uses before asking Docker, then takes off each name. It never uses `--force`.
- **The sudo rule** allows exactly these.
- **New routes:**
  - `GET /api/images/inspect`, for every role;
  - `POST /api/images/prune-unused`, for administrators only (`roles.ADMIN_WRITE`).
- **Unchanged:** removing one unused image and pruning dangling ones stay open to operators.
- **Downloads** use the Containers page's job (`/api/containers/pull`).
- **New `tests/test_images_page.py`** covers:
  - names grouped, containers per image, times and disk use;
  - hidden secrets in inspect;
  - remove: refused while in use, every name taken off, never forced;
  - prune-unused;
  - the routes and roles, the audit log, the sudo rule and the pages.
- **No new packages.**

---

## v6.74.0: Stacks, write a docker-compose.yml in the panel and deploy it (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.74.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: stacks, write a docker-compose.yml in the panel and deploy it
The **Compose** tab has a new **Stacks** section for administrators, like Portainer's stacks.

- **New stack** opens an editor:
  - a name, which becomes the Compose project name;
  - the compose file, in a monospace editor where Tab puts in two spaces;
  - examples to start from: an empty file, a web server (nginx), a media server (Jellyfin), and PostgreSQL with Adminer.
- **Check** lists every problem in the file without saving it.
- **Save** checks the file and keeps it.
- **Save and deploy** also runs `docker compose up -d`. Its progress shows as it goes, including the downloads of the images.
- **Each stack is a card** showing whether it is running or not deployed, its services with their images and ports, and who saved it and when.
  - **Edit** opens the saved file.
  - **Deploy** starts it again with the saved file, for example after you changed it.
  - **Take down** removes its containers and networks. Its volumes and folders stay, so deploying it again brings it back with its data.
  - **Delete** removes the stack's file and folder after you type its name. It works only once the stack is down. Volumes stay.
- **Deployed stacks also appear** under *All Compose projects*, with Start, Stop, Restart, Pull images and Log as before.

**What a stack may not do.** Docker runs everything as root, so the file is checked twice, when it is saved and again before every deploy:
- **As written:** builds, `env_file`, `extends`, `include`, `configs` and `secrets` are refused, because Docker would read files of this machine for them. So are privileged mode, devices, the host's network, processes or memory, `sysctls`, and any setting the editor does not know. Volumes and networks must use the local and bridge drivers, without `driver_opts`.
- **As Docker reads it,** after `${VARIABLES}` and `./` paths are filled in (`docker compose config`):
  - no folder of the system itself may be mounted, such as `/`, `/etc`, `/root`, `/usr`, `/var/lib/docker`, Docker's socket, or a folder holding one of them like `/var` or `/home`. Links are followed.
  - no dangerous capabilities, such as `SYS_ADMIN` or `ALL`;
  - only the `no-new-privileges` security option.
- **Ordinary folders are fine,** such as `/srv/media` or `/mnt/disk1/films`.
- **`./config` is a folder of the stack itself,** in `/srv/adminpanel-stacks/NAME/`. A stack cannot reach another stack's folder.
- **A name already used** by a Compose project made on the command line is refused, so the panel never takes it over.

**Who can use it.** Stacks are for administrators only, because a stack file can hold passwords and deploying one is as strong as root. Operators still see and run the deployed projects under *All Compose projects*, and read their files with passwords hidden, as before. Nothing about stacks is open to the phone app. Every save, deploy, take-down and delete goes in the audit log.

### Under the hood
- **New root helper `adminpanel-stacks`,** with the commands `list`, `read NAME`, `check NAME`, `save NAME BY`, `up NAME`, `down NAME` and `delete NAME`, plus its sudo rule.
  - Files are kept in `/srv/adminpanel-stacks/NAME/compose.yaml`: the folder is 0700 and the file 0600, both owned by root.
  - Files can be at most 256 KB.
  - `down` never removes volumes.
- **New routes**, all in `roles.ADMIN_ONLY`:
  - `GET /api/compose/stacks` and `/api/compose/stacks/file`;
  - `POST /api/compose/stacks/check`, `/save`, `/deploy`, `/down` and `/delete`.
- **A deploy runs as a job,** like a download on the Containers page. It is followed at `/api/containers/jobs/ID`, and the progress by parts now also reads Compose's way of printing a download.
- **The self-check, postrm and build** know the new helper.
- **New package needed: `python3-yaml`** (in Depends), so the helper can read compose files. `docker.io` and `docker-compose-v2` stay suggested, as before.
- **New `tests/test_stacks.py`** covers:
  - 18 refusals of the file as written;
  - the system folders, including a link to `/etc`;
  - 11 refusals of Docker's reading of the file;
  - when Docker Compose is installed, the real `docker compose config`, including `${X:-/etc}` and `../other`;
  - save, read, list and delete, including the 0600/0700 modes, a project made elsewhere, a stack that still has containers, and bad names;
  - the routes: operators refused, the 256 KB limit, deploy as a job with progress, the audit log;
  - the sudo rule, the packaging and the page.

---

## v6.73.0: New volumes and networks (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.73.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: make volumes and networks, in the same Portainer-style pages
The **Volumes** and **Docker networks** tabs now look like the Containers page: a count strip that filters, sort chips, a search and one card per item.

**Volumes**
- **The count strip:** Total, In use, Unused.
- **Each card shows:**
  - its size;
  - **which containers use it**, by name;
  - when it was made;
  - its Compose project, and who made it in the panel;
  - whether it is an anonymous volume, the kind Docker makes by itself.
- **Sort by** Name, Size (largest first) or Age.
- **New volume:** an empty local volume. Choose it under *Volumes and folders* when you start a new container.
- **Removing** is as before: only an unused volume can be removed, after you type its name.

**Docker networks**
- **The count strip:** Total, In use, Unused, Built in.
- **Each card shows:**
  - its address range;
  - the containers attached;
  - whether it is **internal**, with no way out to the internet;
  - its Compose project, and who made it in the panel.
- **New network:** a bridge network on which containers reach each other by name. Choose it under *More, Network* when you start a new container.
  - **Address range:** optional. It must be private (10.x, 172.16–31.x or 192.168.x), from /16 to /29, and not overlap another network's.
  - **Internal:** optional, for something like a database that must never reach the internet.
- **Removing** is as before: never a built-in network or one in use.

Making a volume or network is open to administrators and operators, like removing one. Each one is in the audit log.

### Under the hood
- **`adminpanel-volumes`:**
  - new command `create NAME BY`;
  - its list also gives each volume's containers (from `docker ps -a`), when it was made, its Compose project, and who made it.
- **`adminpanel-dnetworks`:** new command `create NAME BY RANGE|- yes|no`, for a bridge network only, with no other drivers or options. Its list also says who made each network and when.
- **The sudo rules** allow exactly these.
- **New routes:** `POST /api/volumes/create` and `POST /api/dnetworks/create`.
- **Shared styles and pieces:** the Portainer-style parts are now shared by the three pages, in `static/dockercards.css` and `static/dockercards.js`.
- **New `tests/test_docker_create.py`** covers:
  - the volume list's containers;
  - both `create` commands;
  - nine kinds of refusal for networks, among them an overlapping range, a public range, `/8` and a built-in name;
  - five bad volume names;
  - the routes (viewers refused), the audit log, the sudo rules and the pages.
- **The console test is steadier:** `tests/test_containers_console.py` now waits for the console to close by itself before the test connection goes. On a slow machine, for example right after a package build, it could fail with `CancelledError` under Python 3.14. That stopped the 6.72.0 release check. Nothing in the panel itself changed.
- **No new packages.**

---

## v6.72.0: Containers in the style of Portainer (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.72.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New look for the Containers page, in the style of Portainer
- **A count by state at the top:** **Total**, **Running**, **Stopped**, and **Unhealthy** and **Paused** when there are any. Click one to show only those; click it again to show all.
- **Sort by** Name, State, CPU, Memory or Age. Click again to reverse.
- **A search** across names, images, ports, Compose projects and networks.
- **One card per container:**
  - its state: *Up*, *Stopped*, *Unhealthy*, *Paused* or *Starting*;
  - how long it has been up, or when it stopped;
  - its image and published ports;
  - its Compose project and network;
  - who made it, when it was made in the panel;
  - **tiles** with live **CPU**, **Memory** (with a bar that turns amber, then red, as it nears its limit), **Processes** and **Ports**;
  - **buttons** on the right: start or stop, restart, details, or remove for a stopped one.
- **Click a name** for the details, console and log, as before. Its card stays marked while the details are open.
- **The cards for Images, Volumes, Networks and Docker itself** are now under the list, as *Docker on this machine*.
- **On a phone,** the tiles go two by two and the buttons go under each card.

### Fixed
On a phone the top bar of every page was wider than the screen, so the page could be pushed sideways. The host name now shrinks with "…" instead.

### Under the hood
- **`adminpanel-docker list`** also gives each container's Compose project, networks and health, and the panel account that made it (the `adminpanel.created-by` label).
- **Tests:** `tests/test_containers_dash.py` checks the new list fields and the page's new parts.
- **No new packages.**

---

## v6.71.1: Container downloads that do not look stuck (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.71.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: downloads and starts on the Containers page looked stuck
These were found while starting Jellyfin, whose image is 2.5 GB.

- **Real progress.** Docker prints no amounts when it is not writing to a terminal. The page now counts the image's parts instead, for example *Downloading: 4 of 9 parts done, 2 min 10 s*, then *Unpacking*. It does this for **Download an image** and for **New container**.
- **A start shows its download.** When the image was not on the server yet, **New container** used to say only "Working…" until Docker had silently downloaded it. Now the image is downloaded first, with the same progress, and then the container starts.
- **Leaving the page no longer loses the job.** A download or start keeps going on the server. Coming back to Containers shows the one still running, or how the last one ended in the past 30 minutes. When a start finished meanwhile, its details open.
- **Downloads may take an hour** (they were stopped after 15 minutes), so a large image on a slow line can finish.
- **An error is shown once,** not twice.
- **A warning for read-only settings folders.** Ticking *read only* on `/config`, `/data`, `/cache`, `/db` and similar places now warns that the container usually needs to write there, both next to the box and in the confirmation. A Jellyfin with `/config` read only cannot save its settings.

### Under the hood
- **`adminpanel-docker run`** first checks whether the image is here (`docker image inspect`). If it is not, it downloads it, printing each line, and then starts the container. Its last line is `RESULT {"id": ...}`.
- **New route `GET /api/containers/jobs`:** the running job and the ones that ended in the last 30 minutes. Each job now carries `progress` (parts, downloaded, unpacked, seconds).
- **Tests:** `tests/test_containers_run.py` now also checks:
  - the progress counted from Docker's lines;
  - that a running download is listed by `/jobs` while it runs;
  - that a start shows its download, and `RESULT` is not shown;
  - that the helper downloads a missing image before `docker run`.
- **No new packages.**

---

## v6.71.0: Container console (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.71.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a console inside a container (Portainer-style, step 3)
When administrators open a running container on the Containers page, its details have a **Console**. It is a shell inside the container in the browser, like `docker exec -it NAME sh`, with the same terminal as the Terminal page.

- **Shell:** *auto* (bash if the container has it, otherwise sh), sh, bash, or ash (Alpine).
- **Limits:** a console closes after 15 minutes without typing, and when you sign out. At most 3 can be open at a time, 2 per person.
- **Audit log:** each one is recorded, with the container, the shell and how long it was open.

### When there is no console
A shell in some containers is really a shell on this machine. The panel gives no console for a container that:
- runs privileged;
- shares this machine's processes, network, users or memory;
- has the SYS_ADMIN, SYS_MODULE or SYS_RAWIO capability (or ALL), or a device of this machine;
- has Docker's socket, `/`, or a system folder mounted (`/etc`, `/root`, `/var/lib/docker` and the rest, or a folder holding one, such as `/var`).

For those, the page says why. Use the Terminal, signing in with your Linux password, and `sudo docker exec` there if you really need one.

Consoles are for administrators only, like the Terminal and the File manager.

### Under the hood
- **`adminpanel-docker exec ID SHELL`:**
  - checks the container is one Docker lists and is running, and none of the above;
  - then becomes `docker exec -it -e TERM=xterm-256color ID SHELL`;
  - the sudo rule allows it.
- **New WebSocket `/api/containers/console`:** a pseudo-terminal, as the Terminal uses. It is listed in the role table as administrators only.
- **New `tests/test_containers_console.py`:**
  - runs the helper's checks: ten kinds of refusal, and an ordinary folder that is fine;
  - opens a real console through the route, with a stand-in for sudo: what is typed goes in, the output comes back;
  - checks that operators, a bad id, an unknown shell and another site are refused;
  - checks the audit log.
- **No new packages:** the terminal component (xterm.js) is already part of the panel.

Coming next: creating volumes and networks, and a stack editor for Compose files.

---

## v6.70.0: New containers and image downloads (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.70.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: start containers and download images from the panel (Portainer-style, step 2)
On the Containers page, administrators now have two new buttons:

- **New container** starts a container from an image, like `docker run -d`. You choose:
  - the image (with a list of the ones already here) and an optional name;
  - the **restart policy**, from *Unless stopped* (the default, which also covers a reboot) to *Never*;
  - **published ports:** the port on this machine and the port in the container, tcp or udp, optionally *this machine only* (127.0.0.1);
  - **volumes and folders:** a name is a Docker volume, made if it does not exist; a path is a folder on this machine; either can be read only;
  - **environment variables;**
  - the **network**, a **memory** and **CPU** limit, the **user**, and the **command**. Quotes keep spaces together, but no shell runs it.

  The image is downloaded first if it is not here, and the page follows the progress. When the container starts, its details open.
- **Download an image** pulls an image and shows the progress as it comes.

A stopped container also gets a **Remove** button. You have to type its name to confirm. Its named volumes are kept.

### What can never be asked for
Access to Docker is the same as root, so the root helper accepts only the settings above. There is no way to ask for:
- privileged mode, extra capabilities or devices;
- the host's processes or users;
- Docker's own socket;
- any system folder. `/`, `/etc`, `/root`, `/boot`, `/proc`, `/sys`, `/dev`, `/run`, `/usr`, `/var/lib/docker`, `/opt/adminpanel` and the like cannot be mounted. Nor can anything inside them, a folder that holds one of them (such as `/var` or `/opt`), or a link that leads to one.

Each container made this way carries the label `adminpanel.created-by` with the panel account. Each download, start and removal is in the audit log.

Starting, downloading and removing are for administrators only. Operators can still start, stop and restart existing containers.

### Under the hood
- **`adminpanel-docker`** has three new commands:
  - `pull IMAGE`;
  - `run`, which reads the description as JSON on standard input, checks every field, and builds the `docker run` words itself;
  - `remove ID`, only when the container is not running.
- **New routes:** `POST /api/containers/pull`, `/run` and `/remove`, and `GET /api/containers/jobs/ID`. Downloads and starts run as jobs, because a large image can take minutes. `/run` refuses any setting it does not know.
- **New `tests/test_containers_run.py`** checks:
  - the `docker run` words for a full description;
  - every refusal: privileged, capabilities, devices, twelve system paths, a link to `/etc`, an image name that is an option, bad ports, names, variables and networks;
  - that a running container is not removed;
  - that operators are refused;
  - the jobs, the typed name and the audit log.
- **No new packages.**

Coming next: a console into a running container, then creating volumes and networks, and a stack editor.

---

## v6.69.0: Containers dashboard and details (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.69.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Containers page grows (Portainer-style, step 1)
The first step of a container manager in the style of Portainer, built into the panel. This step only reads; the actions are still start, stop and restart.

- **A dashboard at the top.** It has cards for:
  - **Containers:** running, stopped and paused.
  - **Images, Volumes and Networks:** how many of each, with how much disk they use and how much could be freed, and links to their tabs.
  - **Docker itself:** version, storage driver, data folder, CPUs and memory.
- **Live CPU and memory** for each running container in the list, with a bar for memory against its limit. It updates every 5 seconds while the page is open and pauses while the tab is hidden.
- **A filter** by name, image or port, and **All / Running / Not running**.
- **Click a container's name for its details:**
  - **Status:** state and health, the last health check, when it started or ended, and the exit code in words (ended normally, killed, out of memory).
  - **Settings:** restarts and restart policy, its Compose project, the command, which user it runs as, its limits and its disk use.
  - **Warnings:** a container that runs privileged, and any extra powers (capabilities) it was given.
  - **Ports:** what is published, and on which addresses.
  - **Networks:** with its addresses.
  - **Storage:** volumes and folders, read-only or read-write. A container with nothing mounted is flagged: its files are lost when it is removed.
  - **Environment, labels and the log.**
- **Secrets stay on the server.** The helper never sends the value of an environment variable whose name looks like a secret (`PASSWORD`, `TOKEN`, `KEY`, `SECRET` and the like), or the password inside an address such as `postgres://user:password@db`. Besides that, only administrators see any values; operators and viewers see the names.

Coming next: running a new container from an image, pulling images, a console into a container, creating volumes and networks, and a stack editor.

### Under the hood
- **`adminpanel-docker` has three new commands, `overview`, `inspect ID` and `stats`.** All three only read. `inspect` takes only a full container id that Docker itself lists, and prints only the fields the page shows, with control characters and colour codes removed. The sudo rule allows exactly these three.
- **New routes:** `GET /api/containers/overview`, `/inspect?id=` and `/stats`.
- **New `tests/test_containers_dash.py`** runs the helper on made-up Docker answers. It checks that no secret value leaves the helper, the masked address, the ports, networks, mounts and health, and that a bad or unknown id is refused. It also covers the routes (administrators see values, others only names), the sudo rule and the page.
- **No new packages:** Docker is suggested already (`docker.io`).

---

## v6.68.1: Clock fix and quicker restarts (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.68.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: Set the clock from the hardware clock was refused
The panel's service runs with `ProtectClock=yes`, which takes the right to set the clock from the panel and from everything it starts, `sudo` and its helpers included. So **Set the clock from the hardware clock** (6.65.0, on the Date & time page and on the phone) was refused on servers that use the package's own unit.

Now `adminpanel-time from-rtc` runs `hwclock --hctosys` as a short systemd job of its own (`systemd-run --wait --pipe`), outside those limits, the way the apt job already runs. The checks before it are unchanged: it refuses while network time has synchronized the clock, and when the hardware clock's year is outside 2024 to 2100. The hardening stays.

**Restart network time** was not affected: chrony sets the clock itself.

### Fixed: a restart of the panel no longer holds up apt for 90 seconds
When automatic updates restarted the panel, an open page (a live view, the Terminal, the phone app) kept the old process waiting for its connections to close. systemd killed it only after 90 seconds. Automatic updates waited for that, and an `apt install` behind them waited too.

Now open connections get 5 seconds (`--timeout-graceful-shutdown 5`), and systemd stops the panel within 20 seconds at most (`TimeoutStopSec=20`). Pages reconnect by themselves.

### New in the self-check
It warns when `/etc/systemd/system/adminpanel.service` exists. A copy there (often a hand-made unit from an early install) overrides the package's own, so updates to the unit, like the two above, never apply. The warning gives the command to remove it.

### Under the hood
- **New `tests/test_time_from_rtc.py`** covers:
  - the systemd job;
  - `hwclock` run directly where there is no systemd (a container);
  - both refusals happening before anything runs;
  - the unit's two timeouts, and that `ProtectClock` stays;
  - the self-check line.
- **The stop timeout was tried** with uvicorn 0.54.0 and an open streaming connection: without the flag the process was still running after 30 seconds; with it, it ended after 6.
- **No new packages.**

---

## v6.68.0: Clock fix over the bridge (2026-12-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.68.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: fix another server's clock from the Servers page
Since 6.67.0 the Servers page shows when a server's clock is off. A server whose clock is off cannot be signed in to (its sign-in codes fail), but the bridge still reaches it over SSH. So a server that is also on the remote list now has a **Restart network time** button next to its red **Clock** label.

- **What it does:** the same as the button on that server's own Date & time page (6.65.0). Its time service restarts, and with chrony its clock is corrected as soon as a time server answers. It takes up to about 20 seconds, then the page shows the server again with the new difference.
- **Allow it once on that server:** `sudo adminpanel-setup remote-clock on`. This adds a sudo rule for exactly that one helper command, and nothing else. `remote-clock off` removes it, `remote-clock show` says which it is, and `remote-disable` removes it too.
- **Who can use it:** administrators only, like everything else that changes another server. Every try is in the audit log (`remote_clock_resync`).
- **Setting the clock from the hardware clock is never offered from here.** That needs someone at that server to compare its hardware clock with a clock they trust, so use its own Date & time page for it.

Both servers need 6.68.0. An older server answers that it must be updated first.

### Under the hood
- **`actions.py`:** `clock_info()` (what that server's own `clockhealth.py` says, plus `allowed`, which is asked with `sudo -n -l` and runs nothing) and `clock_resync()`.
- **`bridge.py`:** the operations `clock.info` and `clock.resync`. Neither takes arguments. `clockhealth.py` is now installed next to the bridge.
- **`remote.py`:**
  - `GET /api/remote/clock?host=` and `POST /api/remote/clock/resync`.
  - `call()` can wait longer for an answer: 60 seconds for this operation.
- **`fleet.forget_remote()`:** after a fix, that server is looked at afresh instead of from the 15-second cache.
- **New `tests/test_remote_clock.py`:** covers the bridge on the managed server (not allowed yet, then allowed, no arguments) and the routes (operators look, administrators fix, a refused fix, an older server, an unknown server). It also covers the audit log, the setup command and its sudo rule, the package and the page.
- **No new packages.**

---

## v6.67.1: Safer fixture runs (2026-11-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.67.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the panel's tests no longer overwrite the phone app's recorded answers
The tests that talk to the phone API can save the panel's real answers for the app's own tests (`FIXDIR=…/test/fixtures`). They used to overwrite whatever was there. On 30 Nov 2026 that replaced seven answers recorded from panel 6.6.0 with today's, and three of the app's tests failed. Those tests check that the app still understands older panels.

Now:
- **A file that is already there is a recording and is kept as it is.** Only new names are written.
- At the end, the run says how many it kept.
- **To record one again on purpose,** name it: `FIXTURES_REFRESH=clock_far_666 FIXDIR=… python3 tests/test_clock_v1.py`, or `FIXTURES_REFRESH=all`.

Nothing changes on a server. This release only changes the tests.

### Under the hood
- **New `tests/fixturesave.py`.** All 26 tests that write fixtures now go through it.
- **New `tests/test_fixturesave.py`** checks:
  - a recording is kept;
  - a new name is written;
  - a name written earlier in the same run is written again;
  - `FIXTURES_REFRESH` works;
  - every fixture-writing test uses `fixturesave.py`;
  - a real run of `test_clock_v1.py` leaves a recorded file untouched.
- **A full run of all 26 tests** against a copy of the app's fixtures changed none of the recorded files.

---

## v6.67.0: Clocks across the servers (2026-11-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.67.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: whose clock is off, on the Servers page
The Servers page compares every listed server's clock with this server's. Two minutes apart is enough for sign-in codes to fail there.
- **How it is measured:** every web server sends its time with each answer (the `Date` header), so the page's usual look at each server (`/api/health`) is enough. Nothing new is asked of the other servers, and they need no update for this.
- **On the page:**
  - A server more than 2 minutes off shows **Clock: 5 h 5 min behind this server's**, with a link to its own **Date & time** page, which says what is wrong and can fix it (6.65.0).
  - A line under the version summary says whether all the clocks agree.
  - If this server's own clock is not right, that line says so first. No comparison is trusted until it is fixed.
- **An alert** for each such server (`fleet_clock` on the phone; with app 0.48.0 it opens Fleet overview). It is raised only while this server's own clock is synchronized. The Alerts page never waits for the network: it uses the last look, and every 10 minutes it starts a fresh look at every listed server in the background.

### Under the hood
- **`fleet.py`:** `clock_skew()` reads the `Date` header and takes off the time on the way. Also new: `skew_words()` and `clock_alerts()`. `/api/fleet/hosts` adds `skew` and `clock_off` per server, and `clock` for this server.
- **`alerts.py`:** `fleet_clock_alerts()`. **`mobileevents.py`:** the type `fleet_clock`, with the screen `fleet`.
- **Contract:** `docs/mobile-api-v1.md` lists `fleet_clock` and the screen `fleet`.
- **Tests:** new `tests/test_fleetclock.py` makes a real TLS request to a made-up server whose clock is 5 hours slow. It also covers a right clock, a missing or bad `Date` header, the page's fields, the alert, this server's own clock not synchronized, and the background look.
- **No new packages.**

---

## v6.66.0: The clock on the phone (2026-11-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.66.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the clock on the phone
AdminPanel Mobile 0.47.0 can show this server's clock, the same as the warning box on the Date & time page (6.65.0):
- whether network time has synchronized the clock, and with which service;
- how far the clock is from the hardware clock;
- with chrony, how many of its time servers are usable;
- what is wrong, with the fix.

**Operators and administrators on a full phone** get the page's two buttons:
- **Restart network time.**
- **Set the clock from the hardware clock.** The app asks first. It is refused while network time has synchronized the clock.

The clock alerts (`clock_wrong`, `clock_ntp_off`, `clock_unsynced`) now open this screen on the phone. Each fix is in the audit log, with the phone.

### Under the hood
- **New `mobileclock.py`:**
  - `GET /api/mobile/v1/clock`, for anyone who may view.
  - `POST /api/mobile/v1/clock/fix` `{action: resync|from-rtc}`. It needs the capability `clock_fix` and an Idempotency-Key.
- **Contract:**
  - New section 34 in `docs/mobile-api-v1.md`.
  - New feature flag `clock`.
  - The deep-link screen `clock`.
- **Tests:** new `tests/test_clock_v1.py` covers:
  - the 5-hour case;
  - roles and the read-only phone;
  - the Idempotency-Key and a replay;
  - the helper through `sudo -n`, and its refusal;
  - the audit log.
- **No new packages:** it uses the same root helper and the same sudo rule as 6.65.0.

---

## v6.65.0: Clock watch (2026-11-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.65.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: clock watch
Sign-in codes (two-step verification), certificates and update signatures all depend on the time. A test server that was paused for a day came back 5 hours slow, and every 6-digit code was refused. The panel now says when the clock is wrong, and how to fix it:
- **The self-check** has a line about the clock: *synchronized*, or a warning with the fix.
- **The Date & time page** shows a box when there is a problem, with two buttons:
  - **Restart network time.** It restarts chrony (or systemd-timesyncd), waits for a usable time server, then corrects the clock at once (`chronyc makestep`).
  - **Set the clock from the hardware clock** (`hwclock --hctosys`). This is usually right after a virtual machine was paused. It is only offered while the clock is not synchronized, and only to a date between 2024 and 2100.
- **An alert, also on the phone,** in these cases:

  | Event | When |
  |---|---|
  | `clock_ntp_off` | network time is off |
  | `clock_wrong` | the clock is not synchronized and is more than 2 minutes from the hardware clock |
  | `clock_unsynced` | the clock has not been synchronized for 30 minutes |

- **With chrony, the warning says when none of its time servers is usable** (all `^?` in `chronyc sources`). Ubuntu's NTS servers need TCP port 4460 out.

### Packages
`util-linux-extra` (hwclock) is recommended. The self-check lists it among the optional features.

### Under the hood
- **New `clockhealth.py`:** reads `timedatectl`, `systemctl is-active` and `chronyc`. It uses the standard library only.
- **`adminpanel-time` has two new commands, `resync` and `from-rtc`;** its sudo rule allows exactly these two.
- **New routes:** `POST /api/clock/resync` and `POST /api/clock/from-rtc`. These are for administrators and operators, like every clock change.
- **Contract:** `docs/mobile-api-v1.md` lists the three new event types.
- **New `tests/test_clockhealth.py`** covers:
  - today's 5-hour case;
  - network time off;
  - 30 minutes without synchronization;
  - chrony with no usable server;
  - no `timedatectl`;
  - the alert, the phone event types, the routes, the helper and sudo.

---

## v6.64.1: Two-step verification set-up (2026-11-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.64.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: setting up two-step verification
`sudo adminpanel-setup` and `sudo adminpanel-setup 2fa` showed a **new** QR code after every wrong code. The authenticator app then held several *AdminPanel (kofi)* entries, and only the newest one worked, so the next code was easily taken from the wrong one. Now:
- **One QR code for all three tries,** so the entry you scanned stays the right one.
- **A wrong code comes with the reason when it can be told:**
  - *That code is from your OLD AdminPanel entry*;
  - *this server's clock is behind (or ahead of) your phone's*, with the number of minutes, and how to fix it: `sudo timedatectl set-ntp true`.
- **The set-up warns before the QR code** when this server's clock is not synchronized.
- **Nothing is saved until a code from the new entry is right.** Your old entry keeps working until then. After it works, you can delete the older entries from your app.

### Fixed: "apt is busy" for automatic updates that are only waiting
The self-check reported *apt is busy: unattended-upgrade … for 27 h* for `unattended-upgrade-shutdown --wait-for-signal`. That program runs all the time and only waits for the machine to shut down. It is no longer reported unless it holds one of apt's locks; it does when it installs updates at shutdown.

### Under the hood
- `enroll_2fa.py`, `adminpanel-setup` (`step_2fa`) and `aptbusy.py`.
- Tests: new `tests/test_enroll_2fa.py` (the right code, an old-entry code, a clock 5 minutes off, three wrong codes) and `tests/test_aptbusy.py`.

---

## v6.64.0: Scheduled updates on the phone (2026-11-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.64.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: scheduled updates on the phone
With phone app **0.46.0**, **Fleet overview** shows each server's scheduled updates (6.63.0):
- on or off, and the day and time, with that server's time zone;
- the next run;
- how the last run went;
- whether an update of several servers is running now, and which server it is at.

**Administrators on a full phone** can switch it on or off and change the day and time from there. As for every change from a phone, this needs the usual confirmation and an Idempotency-Key, and the audit log records it with the phone. Everyone else who may view the panel only sees it.

The card shows only for servers that have servers on their remote list, or a schedule switched on.

### Under the hood
- New `mobilefleetsched.py`: `GET` and `PUT /api/mobile/v1/fleet-schedule`, with capability and feature `fleet_schedule` (contract section 33).
- Tests: `tests/test_fleetsched_v1.py` (fixture `fleet_schedule_664`).

---

## v6.63.1: Typing yes in release.sh (2026-11-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.63.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: typing yes in tools/release.sh
Keys pressed while the release check was running stayed waiting in the terminal and came before the answer. An arrow key, for example, became `^[[B`. So typing **yes** could be read as `^[[Byes` and refused with *you did not type yes*. Now:
- keys pressed before the question are thrown away;
- what is left of arrow and other special keys in the answer is ignored;
- capital letters and spaces around the answer do not matter;
- a refusal shows what was read: *the answer was "..."*.

### Fixed: tools/apply-kit.sh --release after a stopped release
When the release stopped (for example at the question), running `tools/apply-kit.sh --release` again said the kit was already applied and released nothing. Now the newest kit, already applied, is released too. `tools/release.sh` says *is released already* when it is. Older kits are never released, because a release is always the current commit.

The panel itself is unchanged.

### Under the hood
- `tools/release.sh` and `tools/apply-kit.sh`.
- Tests: `tests/test_release.py` now answers in a real terminal, with arrow keys pressed during the check and inside the answer. `tests/test_apply_kit.py` covers `--release` run again.

---

## v6.63.0: Scheduled updates of your servers (2026-11-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.63.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: scheduled updates of your servers
The Servers page has **Scheduled updates**: switch it on, pick **Every day** or a day of the week, and a time in this server's local time (for example Sunday 03:00).

**What happens at that time:** the servers that meet all three conditions are updated one after another, exactly as with **Update all behind**. It stops at the first that fails.
- They are behind.
- They are on the remote list.
- They allow it. The panel asks each one with `sudo -n -l`, which only asks and runs nothing, so only servers with `sudo adminpanel-setup remote-updates on` are touched.

**Servers that are left out:**
- **Not answering, not allowed, or older than 6.63.0:** left out, and named in **Last run** with the reason. A server older than 6.63.0 cannot say whether it is allowed, so update it to 6.63.0 once by hand first. If that leaves nothing to update, a *warning* alert says so.
- **Nothing behind:** nothing happens, and no alert is sent.

**Timing:**
- Each slot runs once. If the panel is down at that minute, it still runs within the next 30 minutes; after that the slot is missed.
- Switching it on during an open slot does not start it at once; the next slot counts.

**Results:** each server's result arrives as an alert, as since 6.62.2, marked *(on schedule)*.

**Who:** only administrators can change the schedule. Every change and every run is in the audit log.

### Under the hood
- `remote.py`: `due()`, `next_run()`, `run_scheduled()` and a worker thread started with the panel. `GET` and `PUT /api/remote/updates/schedule`.
- `actions.updates_job()` now also says whether this machine allows it (`allowed`).
- `fleet.html`, `fleet.js`, `app.css`, `docs/REMOTE.md`.
- New alert type: `fleet_update_skipped`.
- Tests: `tests/test_remote_updates.py`. It covers the slot window, weekdays, once per slot, allowed or not, servers that do not answer, nothing behind, and the alerts.

---

## v6.62.3: Running tools/release.sh again (2026-11-30)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.62.3_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: running tools/release.sh again
- **A finished release is recognised.** Before, running `tools/release.sh` again for a version already released ended with *FAIL tag already exists on GitHub*. That happened, for example, when it was pasted under an apply that stopped. Now it says *is released already*, runs nothing and asks nothing. A version counts as released when its tag is on GitHub at this commit, its GitHub release exists, and the APT repository has it.
- **A half-finished release can be finished.** The release check now accepts a tag that is on this very commit, here or on GitHub. So when the GitHub release or the APT publish failed after the tag was pushed, running `tools/release.sh` again goes on from there, as it always meant to. A tag on another commit is still refused: a released version is never moved.

**Tip:** to apply a kit and release it only if it applied, use one line:

```bash
tools/apply-kit.sh --release ~/adminpanel-X-only.tar.gz SHA256
```

The panel itself is unchanged.

### Under the hood
- `tools/release.sh` and `tools/release-check.sh`.
- Tests: `tests/test_release.py`, covering everything done, and a version not yet in the APT repository.

---

## v6.62.2: Update results as alerts (2026-11-29)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.62.2_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the result of an update arrives as an alert
You no longer have to keep a page or the app open to learn how an update ended. Phones now get one alert when it does:
- **From the Servers page:** the server that started it records *debian1 updated to AdminPanel 6.62.2* (**ok**), or *Updating debian1 failed* with the reason (**warning**). With Update all behind, there is one alert per server.
- **From a phone:** the updated server records *testserver1 updated to AdminPanel 6.62.2*, or *Updating testserver1 failed* with the reason. Tapping it opens that server's Updates screen.

Installing AdminPanel restarts the panel. The update still ends after the restart, and the panel's regular event check (every 30 to 60 seconds) reads the result and records the alert, even if no phone is watching. Each result is told once.

Every app version shows these in Alerts, with the general icon.

### Under the hood
- `remote.py`: `_tell()` records `fleet_update_done` and `fleet_update_failed`.
- `mobileselfupdate.py`: `_tell()` records `self_update_done` and `self_update_failed`.
- `mobileevents.py`: `_sweep_selfupdate()`.
- The contract lists the new types (section 7).
- Tests: `tests/test_remote_updates.py` and `tests/test_selfupdate_phone.py`.

---

## v6.62.1: Update all behind on the Servers page (2026-11-29)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.62.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: update all behind, on the Servers page
When two or more servers are behind and can be updated from here, the Servers page shows **Update all behind (N)**. These are servers on the remote list with `remote-updates on`. Type *update all* to confirm, and they are updated one after another, each the same way as Update now.
- **While it runs:** the page says *Updating 2 of 3: hub*, each row shows its own progress, and the single Update now buttons are hidden.
- **It stops at the first server that fails,** says why, and does not start the rest.
- **Stop after this server** ends it once the current one is done.
- **It runs on this server,** so you can close the page. Opening it again shows where it is.
- **Who:** only administrators can start or stop it. The audit log has the start, each server, and the end.

The phone app (0.45.1) has the same in Fleet overview, through each server itself.

### Under the hood
- `remote.py`: `POST /api/remote/updates/all` (administrators, typed *update all*), `POST /api/remote/updates/all/stop` and `GET /api/remote/updates/all`.
- `fleet.js`, `fleet.html`, `docs/REMOTE.md`.
- Tests: `tests/test_remote_updates.py`. It covers all three done, a failure in the middle, stop after the current one, and a server already being updated.

---

## v6.62.0: Update a server from the phone (2026-11-28)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.62.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: update a server from the phone
With phone app **0.45.0**, **Fleet overview** has an **Update now** button on a server that runs an older AdminPanel. You type the server's name to confirm. The server then works through two steps by itself:
1. It refreshes its package lists.
2. It installs its updates, AdminPanel included.

The card shows how it is going and ends with *Updated to 6.62.0*, or why it failed. You can close the app: the server carries on.

**How it works:**
- **Each server updates itself,** through its own update job (the same one as on its Software updates page). Nothing goes through another server, so no SSH bridge or `remote-updates` is needed.
- **Who:** operators and administrators on a full phone. Viewers and read-only phones only see the state.
- **Approvals:** if a server makes installing updates approval-only for phones, the button becomes **Ask for approval** instead, as on the Updates screen.
- **When AdminPanel is installed, the panel restarts.** The install keeps running, and the result is read from the job afterwards, so the phone still learns how it ended.
- **A failed refresh installs nothing.**
- **The audit log** has each start, finish and failure, with the phone.

### Under the hood
- New `mobileselfupdate.py`: `POST` and `GET /api/mobile/v1/panel-update/run`. `GET /panel-update` gains `host`, `can_update`, `needs_approval` and `run`. The feature is `panel_update_run` (contract section 32).
- Tests: `tests/test_selfupdate_phone.py` (fixture `panel_update_run_662`); `tests/test_selfupdate.py` knows the new fields.

---

## v6.61.0: Update a server from the Servers page (2026-11-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.61.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: update a server from the Servers page
A server that is behind now has an **Update now** button when it is also on the remote list (`adminpanel-setup add-host`, same address). It does two steps on that server:
1. It refreshes the package lists.
2. It installs all the updates, AdminPanel included.

Both run as that server's own update job, through the bridge. The row shows *Refreshing the package lists…*, then *Installing the updates…*, with the last lines it printed. At the end it says *Updated to 6.61.0*, or why it failed. The work runs on this server in the background, so you can close the page.

**Off until you allow it, on each machine:**

```bash
sudo adminpanel-setup remote-updates on      # or: off, show
```

This adds one sudo rule. It lets the bridge account run only the panel's update helper, with only `update` and `upgrade`, never install or remove. `remote-disable` and removing the package delete it.

**Before you can use it:** a machine needs 6.61.0 or later for this, so update each one once on its own panel (or with apt), then run the command above there.

**Who can do what:**
- Only administrators can start it, and they must type the server's name.
- Operators can watch it.
- Each start, finish and failure is in the audit log.

**When something goes wrong:**
- A failed refresh stops before anything is installed.
- If the server stops answering for two minutes, the row says so. Its own update may still be running.

### Under the hood
- `actions.py`: `start_updates()` and `updates_job()`.
- `bridge.py`: the new operations `updates.start` and `updates.job`.
- `remote.py`: `POST /api/remote/updates` (administrators, typed name) and `GET /api/remote/updates`.
- `fleet.py`: `remote_match()`.
- `fleet.js` and `app.css`.
- `adminpanel-setup remote-updates`, `postrm`, `docs/REMOTE.md`.
- Tests: `tests/test_remote_updates.py`. `tests/test_vpn_only.py` now checks that the setup help reaches the vpnonly line, instead of a fixed line count.

---

## v6.60.2: Apply a kit in one command (2026-11-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.60.2_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: apply an update kit in one command
`tools/apply-kit.sh` applies an update kit in one command. Give it the kit and the sha256 from the message the kit came with:

```bash
tools/apply-kit.sh ~/adminpanel-6.61.0-only.tar.gz SHA256
tools/release.sh
```

**Before anything changes, it checks:**
- **The file:** its sha256 must be the one given. A different file is refused, with what to do.
- **The archive:** only plain files and folders inside `adminpanel-X-only/`, with no absolute paths, no `..` and no links, and it must have its apply script, finish script and patch.
- **The repo:** it must be at the version the kit needs. A kit already applied is passed over, so running it again after a failure is safe. One out of order is refused, with which to apply first.

**Then it applies the kit:** it unpacks the kit into a fresh folder of its own (`~/.cache/adminpanel-kits`) and runs its apply script. If the patch does not apply, it says how to put the repo back (`git am --abort`).

**Options:**
- Several kits at once, oldest first: `tools/apply-kit.sh KIT1 SHA1 KIT2 SHA2`. It stops at the first that fails.
- `--release` runs `tools/release.sh` after each kit.

It never pushes, tags or releases unless asked. The panel itself is unchanged.

### Under the hood
- New `tools/apply-kit.sh`.
- Tests: `tests/test_apply_kit.py`. It works on throw-away repositories with kits made the same way as real ones, and covers:
  - a wrong sha256 or name;
  - archives with `..`, absolute paths, links or files outside the kit's folder;
  - the wrong order, and uncommitted changes;
  - two kits in a row, and running them again;
  - a patch that does not apply;
  - `--release`.

---

## v6.60.1: Formatted release notes (2026-11-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.60.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Better: release notes look like release notes
The release notes on **Software updates** now show the formatting of the notes as written:
- headings, lists and numbered lists;
- tables;
- **bold**, *italic* and `code`;
- code blocks, quotes and lines.

Before, they were shown as raw text with the `**` and `###` marks. Long tables and code blocks scroll sideways instead of widening the page.

**Safety:** it is still never HTML from GitHub. The new `mdlite.js` reads the notes into plain data and builds the page from that with text only:
- `<script>`, images and anything else in angle brackets stay as visible text;
- a link is kept only when it starts with `https://`, and it opens in a new tab with no access back.

Phone app **0.44.1** formats them the same way on the Updates screen (no panel change needed beyond 6.60.0).

### Under the hood
- New `static/page/mdlite.js`, loaded by `updates.html`, used by `selfupdate.js`; styles in `app.css`.
- Tests: `tests/test_mdlite.py`. It runs `mdlite.js` with node on a stand-in document, covering headings, lists, tables, code, links, HTML that must stay text, and a table under a list item. The static checks run without node too.

---

## v6.60.0: Release notes on the phone (2026-11-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.60.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: release notes on the phone
With phone app **0.44.0**, the **Updates** screen shows the release notes too. The new-version card lists *What is new since 6.59.0*: each newer version, newest first, with its date and notes. Tap a version to open or close it.

- **Where they come from:** the same as on Software updates (6.59.0). Newer versions come from GitHub's list of releases, read with each update check, and apt's version, which links to its release page.
- **What the phone gets:** at most 5 versions, each up to 4000 characters, as plain text.
- **Who can see them:** everyone who may view the panel. Looking only.

### Under the hood
- `updatecheck.py`: `release_view()`, shared by `GET /api/selfupdate/releases` and the new `GET /api/mobile/v1/release-notes` (`features.release_notes`; contract section 31).
- Tests: `tests/test_relnotes.py` (the phone part, fixture `release_notes_660`).

---

## v6.59.0: Release notes on Software updates (2026-11-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.59.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: release notes on Software updates
Under **AdminPanel itself**, a **Release notes** box now shows what is in each version, without leaving the panel:
- **When a newer version is out:** *What is new since 6.58.1 (2 versions)*. Each newer version is listed, newest first, with its date, its notes and a link to its release page. The newest is open.
- **When this server is up to date:** *What is in 6.59.0*, this version's own notes.

**Where the notes come from:**
- **Newer versions:** GitHub. With GitHub switched on, each update check (every 12 hours, or **Check now**) also reads the newest 10 releases. It reads only from one fixed address, and leaves out drafts and pre-releases. Each release's notes are capped at 8000 characters, with a pointer to the release page.
- **A version that only apt offers:** it is listed with a link to its release page, because apt has no notes.
- **This version:** the package now installs `RELEASE_NOTES.md`.

**Safety:** the notes are shown as plain text, never as HTML, and control characters are removed. Everyone who may view the panel can read them. Nothing here installs anything.

### Under the hood
- `updatecheck.py`: `github_releases()`, `parse_releases()`, `local_notes()`, `GET /api/selfupdate/releases`.
- `selfupdate.js`, `updates.html`, `app.css`.
- `packaging/build.sh` installs `/usr/share/adminpanel/RELEASE_NOTES.md`. It is not put under `/usr/share/doc`, which minimal images leave out.
- Tests: `tests/test_relnotes.py`. `tests/test_selfupdate.py` now expects the two fixed GitHub addresses.

---

## v6.58.1: Release in one command (2026-11-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.58.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: release in one command
`tools/release.sh` releases the version in `packaging/VERSION` in one go. It runs these steps in order:
1. The release check, which also builds the .deb.
2. It asks once (type `yes`).
3. It tags and pushes `main` and the tag.
4. It makes the GitHub release, with the .deb and `docs/release-vX.md`.
5. It publishes to the APT repository. gpg asks for the key's passphrase here, on its own line.

**It stops at the first failure,** says what to do, and the release check prints it as the first way to release. Run it again after fixing the problem. Steps that are already done are recognised and passed over: a tag on this commit, a pushed tag, an existing release, a version already in the APT repository. Nothing is done twice.

**Before anything, it checks** that:
- you are on `main` with nothing uncommitted;
- the release notes are there;
- `gh` is signed in.

**It never moves, deletes or replaces a tag or a release.** A tag on another commit, here or on GitHub, stops it.

**Options:**
- `--yes` does not ask.
- `--no-apt` leaves out the APT repository. Without `~/apt` that step is left out anyway.

The panel itself is unchanged.

### Under the hood
- New `tools/release.sh`.
- `tools/release-check.sh` names it.
- Tests: `tests/test_release.py`. It works in throw-away repositories with a stand-in `gh`, release check and apt-publish. It covers:
  - a failed check;
  - no yes;
  - gh not signed in;
  - a failed release, then running it again;
  - a failed publish, then running it again;
  - a tag on another commit, here or on GitHub;
  - changes that are not committed, and not being on `main`.

---

## v6.58.0: A phone alert when apt is held too long (2026-11-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.58.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a phone alert when apt is held too long
Phones now get one **warning** alert when a program has held apt for **30 minutes** while it needs a person:
- **Paused with Ctrl+Z:** *apt is paused and holding apt (2 h 1 min)*.
- **Waiting for an answer in a terminal:** *apt is waiting for an answer and holding apt (31 min)*.
- **Any other program holding one of apt's locks.**

The alert names the program, its terminal (such as `pts/2`), who started it, and what to do. Tapping it opens the **Updates** screen, where app 0.43.0 shows the details. When the program has ended, one **ok** alert says *apt is free again*.

There is one alert for each program, not one on every check. Some programs end by themselves, so they never cause an alert:
- the panel's own update job;
- automatic updates;
- a program that is installing or downloading.

This works with every app version that shows alerts. App 0.43.0 shows them with a general icon.

### Under the hood
- `mobileevents.py`: `_sweep_apt()` runs with the other event checks (every 30 to 60 seconds) and uses `aptbusy.py`. New event types `apt_held` and `apt_free` (contract sections 7 and 30).
- Tests: `tests/test_apt_held.py`.

---

## v6.57.2: Building never waits for a password (2026-11-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.57.2_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: building never waits for a password
`packaging/build.sh` checks the sudo rules with `visudo`. That program lives in `/usr/sbin`, which is not on a normal user's PATH on Debian. The build then fell back to `sudo visudo`, which waited for your password with nothing on the screen. That is why applying 6.56.0 seemed stuck. Now:
- **visudo is found** in `/usr/sbin` even when it is not on the PATH. Any user may run it on a file, so no sudo is needed.
- **sudo is never asked for a password.** It is used only with `-n`, and only when it needs no password. Otherwise the build says the check was left to `tools/release-check.sh`, which checks the same rules.
- **A real mistake in a rule still stops the build,** with visudo's message.
- **The release check finds visudo in `/usr/sbin` too.**

The update kits now show the whole build as it runs, instead of only its last line.

### Fixed: publishing with a path like dist/adminpanel_X_all.deb
6.57.1 changed into the APT repository before copying the package, so `tools/apt-publish.sh --push dist/adminpanel_6.57.1_all.deb` said *cannot stat* and undid itself. The path is now made full first, so the release steps work as written.

The panel itself is unchanged.

### Under the hood
- `packaging/build.sh`, `tools/release-check.sh`, `tools/apt-publish.sh`.
- Tests: `tests/test_build_noprompt.py` runs the real build:
  - with a PATH without `/usr/sbin`;
  - with a visudo that cannot run;
  - with a mistake in a rule;
  - with a sudo that would wait for a password unless `-n` is given.
- `tests/test_apt_publish.py` also publishes with a relative path.

---

## v6.57.1: Safer apt publish (2026-11-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.57.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: a failed signature no longer leaves the APT repository half-published
`tools/apt-publish.sh` is the tool you use to publish a release. When gpg could not sign the index (for example *gpg: signing failed: Timeout*, because no one typed the key's passphrase in time), the new package had already been copied in. `~/apt` was then left with changes, so the next `--push` refused to run. Now:
- **The key is tried first.** Before anything is changed, it signs a small test text, so gpg asks for the passphrase at the start. If that fails, it stops and says nothing was changed, and how to run it again.
- **Failures part-way are undone.** If anything fails after that, the run puts back what it changed. That means the copied packages, the index, the signatures, `key.asc`, `fingerprint.txt` and `README.md`. Pressing Ctrl+C does the same. Once the index is complete and signed, nothing is undone. A failed push keeps its commit, as before.

The panel itself is unchanged.

### Under the hood
- `tools/apt-publish.sh`: the packages are checked first and copied only after the key has signed. An `EXIT` trap puts the APT repository back from a copy taken before the first change.
- Tests: `tests/test_apt_publish.py`, with a gpg that fails on purpose at the test signature, the index signature, the second signature, and on a first publish into an empty folder.

---

## v6.57.0: Who is holding apt, on the phone (2026-11-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.57.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: who is holding apt, on the phone
With phone app **0.43.0**, the **Updates** screen shows the same box as the Software updates page (6.56.0) when another program is using apt:
- **What it shows:** the program and its command, its terminal (such as `pts/2`), who started it, how long it has run, and which locks it holds.
- **What to do:** one plain sentence for each case. It might be waiting for an answer, paused with Ctrl+Z, installing, downloading, or running automatic updates.
- **When it shows:** when you open the screen, and again when an update fails because apt was busy. It refreshes until apt is free.
- **Who can see it:** everyone who may view the panel.

Looking only: the phone can stop nothing, and nothing deletes a lock file.

### Under the hood
- New `mobileaptbusy.py`: `GET /api/mobile/v1/apt-busy` (`features.apt_busy`; contract section 30). It uses `aptbusy.py`, and each field is copied one by one and checked.
- Tests: `tests/test_aptbusy_v1.py`.

---

## v6.56.0: Who is holding apt's lock (2026-11-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.56.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: who is holding apt
Only one program can change packages at a time. The others stop with *Could not get lock /var/lib/dpkg/lock-frontend*. **Software updates** and `sudo adminpanel-selfcheck` now say which program that is and what to do about it:
- **What is shown:** the program and its command, the process number, who started it and in which terminal (such as `pts/2`, the one the person typed in, even with sudo), how long it has run, and which of apt's locks it holds.
- **What it is doing, and what to do:**

  | It is | What to do |
  |---|---|
  | **Waiting for an answer** (in the foreground of a terminal, with nothing running under it) | Answer it in that terminal, or press Ctrl+C there |
  | **Paused with Ctrl+Z** (it keeps the lock while paused) | Type `fg` in that terminal, then answer it or press Ctrl+C |
  | **Installing** (dpkg is running under it) | Do not stop it; wait |
  | **Downloading** | Wait, or press Ctrl+C in its terminal |
  | **Automatic updates** | Wait, usually a few minutes |

- **When the page shows it:** when you open the page, and again when an update job fails because of the lock. The box refreshes every 5 seconds and goes away when apt is free.
- **The self-check:** a warning line for each one, or *no other program is using apt*.

It only looks: it reads `/proc`, runs nothing and stops nothing. Never delete apt's lock files to get past a busy apt, because that can break the package database.

### Under the hood
- New `aptbusy.py` (standard library only, so `python3 /opt/adminpanel/aptbusy.py` works on its own): reads `/proc/*/stat` and `/proc/locks`, and finds the panel's own job by its `adminpanel-apt-job` cgroup.
- `updates.py`: `GET /api/updates/busy`, for everyone who may view the panel.
- The Software updates page (`updates.js`, `app.css`) and `adminpanel-selfcheck`.
- Tests: `tests/test_aptbusy.py`, on a made-up `/proc`.

---

## v6.55.0: Disk health on the phone (2026-11-27)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.55.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: disk health on the phone
With phone app **0.42.0**, **More, Disk health** shows each disk's SMART health, the same hourly reading as **Storage, Health** on the web panel:
- **For each disk:** its status (*Healthy*, *Warning signs*, *Failing*, *Asleep* or *No SMART*), its temperature, how long it has run, its wear (NVMe), and the reasons in plain sentences.
- **Who can see it:** everyone who may view the panel.
- **Looking only:** the phone never starts a reading, because asking every disk takes a few minutes and runs a root helper. It shows when the last reading was made.
- **Alerts:** a *disk is failing* or *shows warning signs* alert now opens this screen when tapped.

Serial numbers never reach the phone. Virtual and cloud disks usually have no SMART; the screen says so instead of showing an error.

### Under the hood
- New `mobiledisks.py`: `GET /api/mobile/v1/disks` (`features.disk_health`; contract section 29). Each field is copied one by one and checked.
- `mobileevents.py`: `disk_health` alerts get `deep_link.screen` `disks`.
- Tests: `tests/test_disks_v1.py`.

---

## v6.54.0: Your Terminal snippets on the phone (2026-11-26)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.54.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: your Terminal snippets on the phone
With phone app **0.41.0**, an administrator on a full phone sees their saved Terminal snippets (6.53.0) under **More, Snippets**. Tapping one copies the command, for example to paste into an SSH app.

- **Look and copy only.** The phone cannot add, change or delete snippets, and it has no Terminal, so nothing runs from it.
- **Your own list only,** for the panel user the phone was paired as.
- **Administrators on a full phone only.** A read-only phone and operators' and viewers' phones get no access, because a command can hold something private.

### Under the hood
- `GET /api/mobile/v1/snippets` in `termsnips.py`; the capability `snippets` and `features.snippets` in `mobileapi.py`. Contract: `docs/mobile-api-v1.md`, section 28.
- Tests: `tests/test_snippets_v1.py`.

---

## v6.53.0: Saved snippets in the Terminal (2026-11-26)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.53.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: saved snippets in the Terminal
Under the Terminal, **Saved snippets** keeps the commands you use often.
- **Save one:** type the command in the box, give it a name, and press **Save the box**.
- **Use one:** tap it to put it in the box. Nothing runs until you press **Send**, and then it runs as the Linux account you signed in with, never as root. Command presets are different: they run as root.
- **Kept on the server for your panel user,** so the same list is there from your laptop and your phone. Other administrators have their own list.
- **Delete** asks with a second tap.

Limits: up to 30 snippets, a name of up to 40 characters, and a command of one line up to 1000 characters with no control characters. Administrators only, like the Terminal itself, and never from the phone app. The audit log records each snippet's name and length, never the command.

**Do not save passwords in snippets:** they are stored as plain text in the panel's database.

### Fixed
A long command in **Recent commands** (6.52.1) made the page wider than a phone screen. Long commands are now cut short with "..." instead.

### Under the hood
- New `termsnips.py`: `GET`/`POST /api/terminal/snippets`, `PUT`/`DELETE /api/terminal/snippets/{id}`.
- `static/terminal.html`, `static/page/terminal.js`, `static/app.css`.
- Tests: `tests/test_termsnips.py`.

---

## v6.52.1: Terminal text size, pinch-zoom and recent commands (2026-11-26)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.52.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### The Terminal on a phone, part 2
- **Text size:** **A−** and **A+** under the terminal, from 8 to 28. Or pinch with two fingers on the terminal, which zooms its text instead of the whole page. The terminal then re-fits its columns and tells the server, so programs like `top` redraw at the new size. The size is remembered in that browser. A phone starts at 15 instead of 14.
- **Recent commands:** the commands you sent with the command box, newest first, at most 20.
  - Tap one to put it back in the box. Nothing runs until you press **Send**.
  - The list is kept only in that browser tab and is gone when you close it. **Clear** empties it at once.
  - As in bash, a command that starts with a space is not kept, so start a line with a space when it holds something private.

Text size and recent commands also work while the terminal is not connected.

### Under the hood
- `static/terminal.html`, `static/page/terminal.js`, `static/app.css`. No server change.
- `tests/test_terminal_paste.py`; also tried in a phone-sized Chromium.

---

## v6.52.0: The Servers page shows which servers are behind (2026-11-26)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.52.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the Servers page shows which servers are behind
Each server's AdminPanel version is compared with the newest one known here: the highest version any listed server runs, or a newer one this server's own update check found (6.51.0).
- A line above the list says how many are behind, for example *2 of 4 servers run an older AdminPanel than 6.52.0*, or that all run the newest.
- An older server gets a **Behind** mark and a **How to update** link. The link opens that server's own **Software updates, AdminPanel itself** section, which shows the exact command for it.

A server that is down, has a changed certificate, or answers with something that is not a version is never marked. Versions compare as numbers, so 6.10.0 is newer than 6.9.9. Nothing is updated from this page: each server keeps its own administrators.

### Under the hood
- `fleet.py`: `behind_marks()`; `GET /api/fleet/hosts` adds `newest`, `behind` (a count), and `behind` on each row.
- `static/fleet.html`, `static/page/fleet.js`.
- Tests: `tests/test_fleet_versions.py`.

---

## v6.51.0: The panel tells you when a newer AdminPanel is out (2026-11-26)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.51.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the panel tells you when a newer AdminPanel is out
- **Overview:** one line, *AdminPanel X is available (this server has Y)*, with a link to how to update.
- **Software updates, AdminPanel itself:** the versions, when it last looked, the release notes link, and the exact command for this server. With the APT repository added that is `sudo apt update && sudo apt upgrade`, and **Upgrade all** on the same page includes AdminPanel. Without it, the command downloads the release's .deb and installs it.
- **Phones:** the first time a newer version is found, one *info* alert, *AdminPanel X is available*, which opens the Updates screen. It works with every app version.

It only tells you; nothing is installed by itself.

### Where it looks
- **apt, on the server itself:** `apt-cache policy adminpanel`, no network. It reflects the last `apt update`.
- **GitHub:** the latest release of kofas3690/AdminPanel, from one fixed https address. No redirects are followed, the answer is capped, and only a version like v6.51.0 is taken from it. The release link is used only when it points to this project's releases page.

It looks every 12 hours, and when an administrator presses **Check now** (at most every 30 seconds). An administrator can untick **Also ask GitHub for new versions**; apt is then still read.

### Under the hood
- New `updatecheck.py`: `GET /api/selfupdate` (every role), `POST /api/selfupdate/check` and `PUT /api/selfupdate/settings` (administrators), and the phone call `GET /api/mobile/v1/panel-update` (`features.panel_update`, contract section 27). Audit: `selfupdate_found`, `selfupdate_check`, `selfupdate_settings`.
- `static/page/selfupdate.js` on the Overview and Software updates pages.
- Tests: `tests/test_selfupdate.py`.

---

## v6.50.1: Publishing the same version again changes nothing (2026-11-26)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.50.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

This includes everything from 6.50.0 (`tools/apt-publish.sh --push`), which was not released on its own.

### Fixed: publishing the same version again signed the index again
Running `tools/apt-publish.sh` with a package that was already in the repository rebuilt and re-signed the index anyway. The index carries the time to the second, so a repeat a second later always had changes, and `--push` pushed a new commit for nothing. This also made the release check's `test_apt_publish.py` fail on some runs. Now, when every package given is already there, it says *Nothing new to publish* and changes nothing. To sign the index again on purpose, use `--resign`.

### Under the hood
- `tools/apt-publish.sh`, `tests/test_apt_publish.py` (now also a second later, as on a real machine). No change to the panel itself.

---

## v6.50.0: Publishing to apt is one command (2026-11-26)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.50.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### For maintainers: publishing to apt is one command
After `gh release create`, this publishes the release to the APT repository, commits, pushes, and waits until GitHub Pages serves it:

```bash
tools/apt-publish.sh --push dist/adminpanel_6.50.0_all.deb
```

- **Safe start.** It refuses to begin if `~/apt` has changes of its own, so a push holds only this release, and it first takes what the remote has (`git pull --ff-only`).
- **Your name on it.** It commits as the git user of the AdminPanel folder.
- **It checks the result.** It works out the address from the GitHub remote (`--url` to give another) and waits until that address serves exactly the new signed index, up to 5 minutes (`--wait`). If Pages is slower it warns; the push is done either way.
- `--resign --push` signs the index again and pushes it, for `--valid-days`.
- Without `--push` it works as before and prints the commands.

The release check's last lines now show this one command once `~/apt` exists.

### Under the hood
- `tools/apt-publish.sh`, `tools/release-check.sh`, `docs/INSTALL.md`. No change to the panel itself.
- `tests/test_apt_publish.py`: a throw-away remote: refused with its own changes, pushed and live, catching up with the remote first, nothing to push, and not live in time.

---

## v6.49.1: The apt instructions work on a minimal server (2026-11-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.49.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the apt instructions on a minimal server
A minimal Debian or Ubuntu has no `gpg`, so the first step of *Install from the APT repository* stopped with `sudo: gpg: command not found`. The step now installs `gnupg`, `curl` and `ca-certificates` first.

### Under the hood
- `docs/INSTALL.md` only; the test checks the order. No change to the panel itself.

---

## v6.49.0: Install and update AdminPanel with apt (2026-11-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.49.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: install and update AdminPanel with apt
AdminPanel can now be published as a signed APT repository on GitHub Pages, so others install it with `sudo apt install adminpanel` and get new versions with `sudo apt upgrade`. How to add it, limited to AdminPanel only: *Install from the APT repository* in [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md). Downloading the .deb from this page works as before.

### For maintainers: `tools/apt-publish.sh`
Adds a release to the repository, rebuilds the index for every architecture and signs it. It refuses to publish:
- anything that looks like a private key, in the APT repository folder or the source folder;
- any package other than AdminPanel, so the repository can never offer a replacement for a system package;
- a version that is already published with different contents.

It warns when the signing key expires within 90 days, and when the README does not show the key's fingerprint yet. `--valid-days N` makes the signed index expire (run `--resign` and push before then), so nobody can keep serving an old index to hide a fix. `--check` only runs the checks. Nothing is pushed for you. One-time setup: *Publishing to the APT repository* in docs/INSTALL.md. The release check now prints the publish command too, once `~/apt` exists.

### Under the hood
- New: `tools/apt-publish.sh`, `tests/test_apt_publish.py` (a throw-away key and repository; a real `apt` client must accept it, pick the newest AdminPanel through the pin, and refuse a changed index). The test is skipped where `apt-utils` is not installed.
- No change to the panel itself.

---

## v6.48.1: Paste and keys for the Terminal on a phone (2026-11-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.48.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: you could not paste into the Terminal on a phone
A phone has no way to paste straight into the terminal, and its keyboard has no Tab, Ctrl or arrow keys. Under the terminal there is now:
- **A command box with Send.** Type or paste a command (long-press, Paste), then Send or Enter: it goes in as if typed, then runs.
- **Paste.** Puts what you copied into the terminal without pressing Enter, so you can check it first. Several lines work; the shell does not run them one by one while they arrive. If the browser will not let the page read what you copied, it says so and you use the command box instead.
- **Tab, Ctrl+C, Esc, the four arrows and Enter.** The arrows also work inside `less`, `top`, `nano` and `vim`.

They work only while the terminal is connected. On a computer, Ctrl+V (or Ctrl+Shift+V) in the terminal works as before.

### Under the hood
- `static/terminal.html`, `static/page/terminal.js`, `static/app.css`. No server change.
- `tests/test_terminal_paste.py`.

---

## v6.48.0: The phone app's own alerts arrive at once (2026-11-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.48.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the phone app's own alerts arrive at once
Until now the AdminPanel app learned about new alerts only when Android woke it, about every 15 minutes and often later. With phone app **0.38.0** and the free **ntfy** app on the phone, the panel now wakes the AdminPanel app the moment it records an alert. The app asks the panel what is new and shows it, usually within half a minute of the problem starting.

How it works: the ntfy app gives the AdminPanel app a private UnifiedPush address. The app hands it to the panel when *Alerts while the app is closed* is on. When something new goes wrong, the panel sends a tiny wake-up to that address, and the ntfy app passes it on.

- **No alert text goes through ntfy** for this. The wake-up holds only a number; the app fetches the details from the panel itself, over its pinned connection.
- Your choices still apply: alerts held during maintenance, and alerts below the phone's *Tell me about* level, wake nothing.
- The 15-minute check keeps running as a backup.
- The phone must be able to reach the panel at that moment (Wi-Fi or the VPN), exactly as for the 15-minute check.
- The existing *Push to the phone (ntfy)* alerts on the Alerts page are separate and unchanged.

### Safety
- The panel only accepts push addresses on the push server set on the Alerts page or on ntfy.sh, with the shape of a UnifiedPush topic, so a phone cannot make the panel send requests anywhere else. Redirects are never followed. The Alerts page's ntfy access token is sent only to that page's own server.
- Only a paired phone can register an address, and only for itself. Unpairing the phone forgets it. An address the push server says is gone is dropped (`notify_push_address_gone` in the audit log) and that phone goes back to the 15-minute check.

### Under the hood
- New `mobilewake.py`. `mobileevents.py`: the `unifiedpush` provider, `endpoint` and `push_seq` columns, `pref_where()` shared with the background check's filter, and the event check every 30 seconds (was 60) while any phone uses instant alerts.
- `features.instant_alerts` in the capabilities answer. Contract: `docs/mobile-api-v1.md`, section 9.
- No new package: the panel calls the push server over HTTPS itself, as it already does for ntfy alerts.
- Tests: `tests/test_wake.py`.

---

## v6.47.1: File manager downloads work with download managers (2026-11-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.47.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: File manager downloads failed with a download manager installed
A download manager's browser extension (Neat Download Manager, IDM and others) takes over every browser download and fetches it again by itself. It does that without your panel sign-in, so the panel answered "Not logged in", and it usually doesn't trust the panel's own certificate either ("SSL HandShake Error"). In the browser this showed as "File wasn't available on site".

The File manager now fetches the file itself, so the download manager isn't involved:

| Browser | How the file is saved | Size |
|---|---|---|
| Chrome, Edge, Brave and other Chromium browsers on a computer | You choose where to save it, and the file goes straight to disk, with progress at the bottom of the page | Any size |
| Other browsers | The page holds the file, then hands it to the browser | Up to 200 MB |
| Other browsers, bigger files | A one-time download link | Any size |

### Added: Copy download link
Right-click a file and choose **Copy download link** to paste it into a download manager. The link needs no sign-in, so it is kept tight:
- it works **once**, within **60 seconds**, for that one file;
- only from the same address that made it;
- only while your panel sign-in and the File manager's connection to that account are still open;
- only while you are still an administrator.

A used, expired or refused link says why. Make a new one from the File manager.

### Audit log
Every download is still recorded as `fs_download`; one through a link also has `"via": "link"`. Making a link is `fs_download_link`, and a link tried from another address is `fs_download_link_refused`.

### Under the hood
- `fs.py`: the download is split into `_open_file` and `_stream` (now with `Cache-Control: no-store`). New: `POST /api/fs/link` and `GET /api/fs/get/{token}/{name}`. Links are kept in memory only, so restarting the panel cancels any that are waiting.
- `static/page/files.js`: `download()` picks the way (save picker, page, link); new `copyLink()` and the menu item; 409 opens "Connect again".
- `tests/test_fs_links.py`.

---

## v6.47.0: Install and remove software from the phone (2026-11-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.47.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: install and remove software from the phone
The phone app (0.37.0 and newer) gets **More, Software**:
1. Search for a package.
2. See exactly what an install or removal would add and take away (apt's own dry run).
3. Confirm, then follow the job live.

Installing software runs as root, so this is the most guarded phone feature:
- **Off until you switch it on.** On the web panel's **Packages** page, tick *Let administrators install and remove software from the phone app*. The phone can never reach that switch.
- **Administrators only, on a full phone.** A read-only phone, an operator or a viewer can search but not change anything. The server enforces this, not only the app.
- **Off while updates need approval.** If installing updates from a phone needs a second administrator's approval, software changes from the phone are off too. A package can do as much as an update.
- **The same checks as the web page.** The change goes through the same root helper. An install that would remove anything is refused, and so is removing something the machine needs (adminpanel, sudo, SSH, nginx, systemd, apt, the kernel and the like).
- **No double installs.** Each change carries an Idempotency-Key, so a dropped connection and a retry never start it twice. Only one job runs at a time, shared with Updates.
- **Audited.** Every change, refusal and switch flip goes into the audit log.

### Under the hood
- **Phone routes:** new `mobilepackages.py` adds `GET /api/mobile/v1/packages`, `/packages/plan` and `POST /packages/run` (contract section 26). It reuses the web page's own search, plan and start code from `packages.py`. Progress is the existing `GET /api/updates/job`.
- **Web switch:** `GET`/`PUT /api/packages/phone` holds the switch. It is administrator-only and never reachable from a phone (`roles.py`: `ADMIN_ONLY`). An unreadable switch reads as off.
- **Capabilities:** they gain `packages_change`, and the features gain `packages`.
- **Tests:** new `tests/test_packages_v1.py` uses real phone tokens and roles over a stand-in for apt. It covers:
  - searching for every role, and the switch;
  - the read-only phone and the operator;
  - the plan and apt's own refusals;
  - the Idempotency-Key, replay and conflict;
  - the helper's refusals, one job at a time, the approval rule, the audit and the unreadable switch.

  It writes the answers the app's tests read.

---

## v6.46.1: The Lightsail browser SSH warning keeps its link (2026-11-25)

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

---

## v6.46.0: A warning before Lightsail browser SSH stops working (2026-11-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.46.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a warning before Lightsail's browser SSH stops working
On a Lightsail server, **Connect using SSH** in the Lightsail console doesn't use your key pair. It signs in with a short-lived certificate. The SSH server only accepts that certificate if its settings contain
```
TrustedUserCAKeys /etc/ssh/lightsail_instance_ca.pub
```
Lightsail adds that line when it creates the instance. An Ubuntu or Debian upgrade that replaces `/etc/ssh/sshd_config` with the package's own copy removes it. From then on the console only says **CLIENT_UNAUTHORIZED**, often just when you need it because the VPN or your own key is not working.

The **Security check** page and `sudo adminpanel-selfcheck` now warn when a server has Lightsail's certificate-authority file but the SSH server does not trust it. The warning gives the one-line fix, which puts the setting in its own file so a future upgrade cannot remove it again:
```bash
echo 'TrustedUserCAKeys /etc/ssh/lightsail_instance_ca.pub' | sudo tee /etc/ssh/sshd_config.d/50-lightsail.conf && sudo sshd -t && sudo systemctl reload ssh
```
On servers that are not on Lightsail, the check doesn't appear at all.

### Under the hood
- **Security check:** `adminpanel-audit` gets `check_cloud_ssh`, which reads `TrustedUserCAKeys` from `sshd -T`. Checks that do not apply to a server are now left out of the list instead of shown.
- **Self-check:** `adminpanel-selfcheck` does the same check with `sshd -T`.
- **Tests:** new `tests/test_cloud_ssh.py` covers trusted, not trusted, another CA, unreadable settings and a non-Lightsail server, for both checks. Accepting any CA, or any `trustedusercakeys` line, makes it fail.

---

## v6.45.0: Block an address straight from the left-over connections (2026-11-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.45.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: block an address straight from the left-over connections
In the Firewall page's **Still open, though no longer allowed** box, each row now has a **Block** button. It does two things in one go:
1. **Blocks the address,** exactly like the **Blocked addresses** page. The same safety checks apply: your own address, this server's addresses and loopback are refused.
2. **Ends that address's open connections,** and only those. Other rows are left as they are.

Use it for an address you don't recognise. To let it in again, unblock it on the Blocked addresses page. The row for your own browser has no Block button.

### Under the hood
- `adminpanel-ufw end-stale KEEP [ONLY]` can end the connections of one address only. It still never ends the asking browser's connections or port 22, even when that address is named.
- `POST /api/firewall/stale/end` takes an optional `{"address": ...}`. Bad addresses are refused before the helper runs, and the audit log records which address was ended.
- `static/page/firewall.js` adds the button.
- `tests/test_stale_conns.py` covers ending one address, refusing to end this browser by name, and the route's checks. A browser test checked that the button blocks first and then ends only that address.

---

## v6.44.0: Panel access on the phone, and an alert when the panel opens up again (2026-11-25)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.44.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Panel access on the phone, and an alert when the panel opens up again
- **On the phone (app 0.36.0):** the VPN screen shows **Panel access**: *Only through the VPN*, *Open to everyone* (with the port), or a change waiting to be kept. It is read only, like the rest of the screen. The firewall rules themselves never leave the server.
- **A new alert, "The panel is open to everyone again":** once **Allow only the VPN** was kept on a server, the panel remembers that this is what you want. If the panel's port is then open outside the VPN for 3 minutes, a warning is raised on the Alerts page, by email, chat and push, and in the phone's alert list. That happens, for example, after `sudo adminpanel-setup vpnonly off` on the console, or a rule added by hand or by another program. Tapping it opens the VPN screen. When the port is closed again, a calm "The panel is reachable only through the VPN again" follows.
- **Opened on purpose:** **Open to everyone again** on the web page makes the open port the wanted state, so it raises no alert. If the port was reopened some other way, the web page says so, and offers **Open to everyone** to make it official.

### Under the hood
- `network.py` remembers the choice (`vpn_only` in the panel database). It is set when the change is kept and cleared when the panel is opened from the page. The VPN status reports it as `vpn_only.wanted`.
- `vpnhealth.py` adds the alert `vpn-panel-open`. `mobileevents.py` maps it to `vpn_panel_open`.
- `mobilevpn.py` adds `panel_access` to `GET /api/mobile/v1/vpn` (contract section 25).
- Tests cover the alert and when it must not appear, the remembered choice, and the phone's answer, which never includes the rule text. The app's fixtures were regenerated.

---

## v6.43.0: See and end connections the firewall no longer allows (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.43.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: see and end connections the firewall no longer allows
A firewall only judges **new** connections. ufw lets the packets of a connection that is already open through. So after you remove a rule, or block an address, anything that connected before keeps working until it closes. A browser tab that stays open on the panel, for example, refreshes every few seconds and never closes. (This is why the panel still answered on a server's public address after its port had been closed.)

The **Firewall** page now has a **Still open, though no longer allowed** box. It lists such connections by address and port, and **End them** closes them. It appears when the page loads and again after you remove a rule. The **Blocked addresses** page points to it.

**Safe by design:**
- **Your own connection is never ended.** The box marks it "this browser (kept open)" and warns that this address cannot connect again while the rules stay as they are.
- **SSH (port 22) is never listed or ended.**
- **Judged the way ufw judges.** The first matching rule decides, so a block at the top wins over an allow below it, and a deny below an allow does not. Port ranges, application profiles such as `Nginx Full` and IPv4-in-IPv6 addresses are understood. An IPv4 rule does not let an IPv6 address in.
- **Any doubt counts as allowed.** For a rule that only applies to one network card, an application profile ufw cannot describe, or a source port, a connection it might allow is never listed or ended, and the box says some rules could not be read with certainty.
- **Only when the firewall is on.** Nothing is listed when ufw is off or lets everything in by default.
- **Administrators only.** Ending connections needs an administrator, never a phone, and is written to the audit log (`firewall_end_stale`). Everyone can see the list.

### Under the hood
- `adminpanel-ufw` gets `stale` and `end-stale KEEP`.
  - **Finding them:** it reads the listening ports and the established connections with `ss`, leaves out loopback and this machine's own addresses, and checks each against the rules from `ufw show added` and the default incoming policy.
  - **Ending them:** `ss -K`, one address and port at a time, skipping KEEP (the address of the browser asking) and port 22.
- `firewall.py`: `GET /api/firewall/stale` and `POST /api/firewall/stale/end`.
- `static/page/firewall.js` and `static/firewall.html` hold the box; `static/blocked.html` has the pointer.
- New `tests/test_stale_conns.py`. It runs the helper against stand-ins for ufw and ss and covers the cases above, ending and the routes. Breaking the "doubt counts as allowed" rule, the first-match order or the SSH exclusion makes it fail. The connection reading was also checked against the real `ss` output.

---

## v6.42.0: Make the panel reachable only through the VPN (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.42.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: make the panel reachable only through the VPN
The Quick VPN card (on the hub and on a joined server) has a new **Panel access** part. **Allow only the VPN** closes the panel's port (8443) in this server's firewall to everyone outside the VPN. From then on, its sign-in page can only be reached from your own devices and servers on the VPN.

**How it keeps you from locking yourself out:**
1. **Only through the VPN.** The button only works on a page opened through the VPN. That proves the VPN already gets you in.
2. **Password and 2FA.** It asks for your password and 2FA code again.
3. **Undo first.** Before any rule changes, a timer is set to put everything back after **2 minutes**. The page then keeps the change itself, through the VPN. If it cannot reach the panel, nothing keeps the change and the port reopens by itself.
4. **Only the panel's port.** It only removes the rules that let others reach the panel's own port. SSH, the VPN's UDP port, port 80 and every other rule are left alone. Port 22 is never touched.
5. **Refused when pointless.** It does nothing if the firewall is off or lets everything in by default (`ufw default incoming allow`), because closing one port would change nothing then.
6. **Old connections are cut.** When the change is kept, connections to the panel that were opened from outside the VPN before it closed are ended (`ss -K`). Otherwise an open browser tab would keep working.
7. **A way back from the console:** if you ever lose the VPN, sign in to the server's console (Lightsail: **Connect using SSH**) and run
   ```bash
   sudo adminpanel-setup vpnonly off
   ```
   That opens the port to everyone again. **Open to everyone again** on the page does the same, at once.

This changes this server's own firewall only. If your cloud provider has its own firewall (Lightsail: Networking, IPv4 firewall), remove the panel's port there too. The page reminds you.

Every step is in the audit log: `vpn_only_on`, `vpn_only_keep`, `vpn_only_off`.

### Under the hood
- **Helper:** `adminpanel-ufw` gets `vpnonly-status`, `vpnonly-on`, `vpnonly-keep`, `vpnonly-off`, and `vpnonly-undo` (run only by its root timer `adminpanel-vpnonly-undo`; sudo does not allow the panel to call it).
  - It reads the panel's port from `/var/lib/adminpanel/port`, never from the request.
  - What it removed is kept in `/var/lib/adminpanel/vpnonly-undo.json` (mode 600) until the change is kept or undone.
- **Routes:** `network.py` has `POST /api/network/vpn/easy/vpnonly` and `/vpnonly/keep` (administrators only, never from a phone), and the status shows `vpn_only`.
- **Console:** `adminpanel-setup vpnonly [show|off]`.
- **Tests:** `tests/test_vpn_only.py` runs the helper against a stand-in for ufw. It checks:
  - what is removed and what is left alone;
  - the undo puts back every rule, comments included;
  - a timer that cannot be set changes nothing;
  - a failed removal puts everything back;
  - the refusals and the console way back.
  `tests/test_vpn_easy.py` checks the routes: outside the VPN, wrong password, operator and phone are all refused, and only a browser on the VPN can keep the change.

---

## v6.41.0: Alerts when the VPN has a problem (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.41.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: alerts when the VPN has a problem
The Quick VPN now raises alerts. They appear on the **Alerts** page, in email, Telegram, WhatsApp and ntfy push when those are on, and in the phone app's alert list, where tapping one opens the VPN screen (app 0.35.0).

| Alert | Severity | When |
|---|---|---|
| The VPN is not running | critical | The tunnel is set up but not running, for 2 minutes |
| The VPN's protection rules are not active | critical | Devices might reach each other or what lies beyond the VPN, for 2 minutes |
| Server *name* lost its VPN link | warning | On the hub: a joined server has not been in contact for 10 minutes |
| This server lost its link to the VPN | warning | On a joined server: no contact with the hub for 10 minutes |
| This server has never reached the VPN | warning | On a joined server: joined but not connected, for 5 minutes |
| VPN forwarding is off / the firewall rule for the VPN's servers is missing | warning | Devices cannot reach the servers, for 3 minutes |
| The firewall blocks the VPN's port | warning | ufw does not allow the VPN's UDP port, for 3 minutes |

When a problem clears, the phone gets a calm "ok" entry: "Server debian is back on the VPN", "The VPN is running again". Email and chat list it under "No longer a problem", as for other alerts.

**No false alarms:**
- Phones and laptops going offline is normal, so it never raises an alert.
- A server that has a join code but never joined isn't reported.
- A problem has to last 2 to 5 minutes, so applying a change (which briefly removes the tunnel's rules) never sends one.
- Nothing is reported while a network change waits to be kept.
- If the status cannot be read, no alert is invented, and the other alerts carry on.

### Under the hood
- New `vpnhealth.py`. It reads the VPN page's own status (`network.easy_view`) at most once a minute, applies the waiting times and returns alerts of kind `vpn`.
- `alerts.py` adds them to `scan()`, so every channel gets them.
- `mobileevents.py` turns them into the event types `vpn_down`, `vpn_unprotected`, `vpn_server_lost`, `vpn_link_lost`, `vpn_relay_broken`, `vpn_port_closed` and `vpn_recovered`, with the deep link `vpn` (contract section 7).
- New `tests/test_vpn_alerts.py`: every alert and non-alert, the waiting times, pending changes, an unreadable status, the phone's events and recoveries. `tests/test_vpn_easy.py` checks the alerts against the real status code. Removing the waiting time, the pending check or the "devices are not alerts" rule makes a test fail.

---

## v6.40.1: A VPN change from a page left open no longer fails with a misleading message (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.40.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: a VPN change from a page left open could fail with a misleading message
While a window such as **Add a server** or **Add a device** is open, the VPN card stops refreshing so it does not redraw under your typing. Left open for a long time, the browser could end up holding a dead connection to the panel, for example after the panel was upgraded or the laptop's VPN went quiet. Pressing **Create join code** then failed with "The connection dropped. If the change went through, it undoes itself in two minutes unless you press Keep changes". The request had never left the browser, so that message was wrong.

Now every Quick VPN change first checks, within 8 seconds, that the panel can be reached from the page; the check also opens a fresh connection. When it cannot reach the panel, nothing is sent and the page says so: "The panel can't be reached from this page right now (is your VPN connected?). Nothing was changed. Reload the page and try again." If you were signed out in the meantime, it takes you to the sign-in page. The old message about Keep changes now appears only when the change was really sent and the connection broke afterwards.

This covers turning the VPN on or off, adding a device or a server, joining, removing and Repair.

### Under the hood
- `static/page/vpneasy.js`: `reachable()` is called at the start of `change()`.
- `tests/test_vpn_easy.py` checks that every change asks first. A browser test with a dead connection showed nothing is sent and the right message appears; one with a change cut off after sending still gets the Keep-changes message. Removing the check makes both fail.

---

## v6.40.0: Join a VPN with the WireGuard config file (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.40.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: join a VPN with the WireGuard config file
**Add a server** on the hub has always offered **Download as a WireGuard config** next to the join code. A server can now join with that file too. Under **Or join another server's VPN**, either paste the config's text into the box or press **Choose a .conf file…**, then enter that server's password and 2FA code and press **Join**. The result is exactly the same as with the join code.

The file is checked by the same rules as a join code, plus a few of its own. It is refused, with the reason, when it:
- runs commands (`PreUp`, `PostUp`, `PreDown`, `PostDown`). The panel never runs anything from it, and a config made by Add a server has none.
- has more or fewer than one `[Peer]`, or a section other than `[Interface]` and `[Peer]`.
- is missing the private key, the hub's public key, the preshared key or the Endpoint.
- sends all traffic through the VPN (`AllowedIPs = 0.0.0.0/0`), or its AllowedIPs leave out the VPN's /24.
- has no IPv4 Address, or an address that is the hub's, the network's or the broadcast address.

Lines such as `DNS`, `MTU` and `PersistentKeepalive` are ignored; a joined server always keeps the link open every 25 seconds. The page reads a chosen file in the browser and refuses anything without an `[Interface]` section or larger than 4,000 characters. Like the join code, the config holds the new server's private key: it goes only to this server's join call, and the audit log notes only that a config was used (`source: config`), never its contents.

### Also
- A join code or config whose hub address is inside the VPN itself (such as `10.77.0.1`) is now refused with a clear reason. The joining server could never reach it. This matches the 6.38.3 rule for devices.

### Under the hood
- `network.py`: `read_conf` turns a config into the same fields as a join code and passes them through `read_join`, so both paths share every check. The `join` field now takes up to 4,000 characters.
- `static/page/vpneasy.js`, `static/vpn.html`: the file chooser and the wording.
- `tests/test_vpn_easy.py`: joining with a config gives the same server as joining with the code; 14 kinds of bad config are refused before any key is stored. Removing the command check or the VPN-address check makes a test fail.

---

## v6.39.0: Quick VPN status in the phone app (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.39.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Quick VPN status in the phone app
The phone app (0.34.0 and newer) can now show the server's Quick VPN: whether it is on, which devices and servers are connected right now and when each was last seen, and anything that is wrong with it (a closed UDP port, forwarding switched off, missing protection rules, a joined server that never connected), with the web page that fixes it. The device you are holding is marked **This phone** when it is connected through the VPN.

It is **read only**. Turning the VPN on, adding a device or a server and making a join code stay on the web panel, because each one asks for your password and 2FA code again and hands out keys.

Every role can see it, as on the web page. The answer never holds keys (not even public ones), the sign-in address list or firewall rule text.

### Under the hood
- New route `GET /api/mobile/v1/vpn` (`mobilevpn.py`), built from the same status code the web VPN page uses (`network.easy_view`), so the phone and the page always agree. Contract: `docs/mobile-api-v1.md`, section 25. The capabilities answer has `features.vpn`.
- `tests/test_vpn_v1.py` checks the hub, member, off and unavailable answers, every warning in the web page's order, odd values, the 250-entry limit, a failing status read, and that no key or administrator-only setting leaves the server. It also writes the answers the app's tests read.

---

## v6.38.5: The release check passes the VPN test as a normal user (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.38.5_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the release check failed the VPN test when run as a normal user
`tools/release-check.sh` runs the tests as your own account. The VPN test runs the network helper, which makes its key folder and keys owned by root (so that only root and systemd-networkd can read them). A normal account may not hand a file to root, so the test stopped with "Operation not permitted" on the key folder. It only passed when run as root.

The test now lets the helper set the group as usual, keeps the owner as it is, and checks that the helper asked for root as the owner every time. The panel itself is unchanged: on the server the helper runs as root and keys are owned by root, group systemd-network, mode 0640, as in 6.38.2.

This release also carries 6.38.4 (adding or removing a VPN device no longer drops the others).

---

## v6.38.4: Adding or removing a VPN device no longer drops the others (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.38.4_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### No more drop for everyone when a device is added or removed
Adding, removing or changing a VPN device or server used to recreate the whole WireGuard interface. Every other connected device, including yours, lost its session and took about 15 seconds to reconnect by itself.

Now, when only the list of devices and servers changes, the interface stays up and gets its new peers in place (`wg syncconf`). Everyone else keeps their connection. A removed device is still cut off at once, because its peer and keys are gone from the running interface in the same step. The interface is only recreated when its own settings change (its private key or its port). The automatic undo works the same way.

Tested with real WireGuard tunnels: while one device kept sending, another was removed and a third added. Before, the busy device lost the hub for 15.3 seconds. Now it never lost it, the removed device was locked out immediately, and the new one connected straight away.

This applies to the advanced editor's interfaces too.

---

## v6.38.3: New devices get the public server address, never a VPN one (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.38.3_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: devices made while viewing the panel through the VPN could never connect
**Add a device** and **Add a server** fill in the server address from the address the panel was opened on. When you were looking at the hub through the VPN itself (for example at `https://10.77.0.1:8443/`), that put the hub's *VPN* address into the new config (`Endpoint = 10.77.0.1:…`). A device can never reach that address to connect, so the tunnel stayed at "0 B received".

- The windows no longer fill in an address inside the VPN. They use the public address you entered last time, or leave the field empty.
- Both the panel and the network helper refuse a VPN address as the server address, with a message saying to use the public IP or a domain name. No keys are made for such a request.

**If a device was made this way:** in the WireGuard app, choose **Edit** and change its `Endpoint` line to the hub's public address and port, for example `Endpoint = 203.0.113.10:51820`.

---

## v6.38.2: VPNs start again: WireGuard keys readable by networkd (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.38.2_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: VPNs could not start ("these interfaces were not created")
Turning on Quick VPN, or applying any WireGuard interface, failed with "these interfaces were not created: adminvpn (is the WireGuard kernel module available?)", and the change was rolled back. The real cause was in the system log: `Failed to read private key from '/var/lib/adminpanel/wg/…key' … Permission denied`.

The panel's service runs with `UMask=0077`. That made the stored WireGuard keys `0600` instead of `0640`, so systemd-networkd, which reads them through the `systemd-network` group, could not open them. Keys are now always stored as `0640`. Every network change also repairs keys stored with the wrong mode by older versions before networkd reads them, so nothing needs to be done by hand. The bug dates from the first WireGuard version and also affected interfaces made in the advanced editor.

---

## v6.38.1: Quick VPN: typing kept during refreshes, no false WireGuard warning (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.38.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: typing in the Quick VPN card was wiped
The Quick VPN card refreshes every 10 seconds, and each refresh redrew it, which emptied the password, 2FA code and join code fields while you were filling them in. The card now waits while you are typing, or while any of those fields has something in it. The status still updates in the background.

### Fixed: a false "kernel may not support WireGuard" warning
The panel's service runs sandboxed (`ProtectKernelModules=yes`), so it cannot look at the kernel's module folder. Ubuntu's kernels have WireGuard as a module that loads only when the first WireGuard interface is made, so the check said "may not support" on servers that support it fine. The card no longer guesses. If WireGuard really is missing, turning the VPN on says so. To load the module ahead of time anyway: `sudo modprobe wireguard`.

---

## v6.38.0: Quick VPN: other servers join with a code (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.38.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: your other servers join the VPN with a code
Quick VPN now connects servers as well as phones and laptops, in the style of Tailscale. One server runs the VPN (the hub: the one your devices can reach from the internet), and your other servers join it with a one-time code. A server that joins needs no open port and no public address. It connects out to the hub, so it works behind a home or office router too. Your devices can then open its panel at its VPN address.

1. **On the hub**, in **Networking, Configuration, VPN**, choose **Add a server**. Give it a name, enter your password and 2FA code, and copy the join code. Like a device's QR code, the join code is shown once and is not kept: it holds the new server's keys.
2. **On the other server**, same page, under **Or join another server's VPN**: paste the code, enter that server's password and 2FA code, and press **Join**.
3. It shows as connected on the hub within a few seconds. From your phone or laptop on the VPN, its panel is at an address such as `https://10.77.0.129:8443/` (the Servers list links to it).

**What can reach what:**
- Devices reach the hub and every joined server.
- Servers reach the whole VPN.
- **Devices never reach each other**, so one lost phone cannot attack another person's laptop.
- **Nothing in the VPN reaches anything beyond it**: not the hub's local network, not the internet through the hub.
- **Nothing outside reaches into the VPN.** A machine on the hub's local network cannot push packets into it, even by faking a VPN address.

These rules hold whatever the server's IP forwarding switch and firewall say. They were checked with real tunnels: a hub, two devices, a joined server, and a private network behind the hub.

**How it works.** The hub passes traffic on for its VPN interface only. IP forwarding is switched on for `adminvpn` and not for the server's other network cards. That is set at boot too, through `/etc/sysctl.d/60-adminpanel-vpn.conf`. A ufw rule (`ufw route allow in on adminvpn out on adminvpn`, marked "adminpanel vpn relay") lets the relayed traffic through ufw's default "drop forwarded traffic". Four routing rules (priorities 74, 76, 77 and 78) decide what may go where. When the last server is removed, forwarding and the firewall rule go away again.

**Also:**
- Room for **120 devices and 120 servers**. Devices get addresses .2 to .127, servers .129 to .254.
- The card **warns and offers Repair** when something switched forwarding off for the whole server, when the firewall rule is missing, or when the routing rules are not active.
- **Upgrading from 6.37:** the VPN's files get the two new rules (74 and 78) with your next change. Until then the card shows **Repair**; press it once.
- **A server without AdminPanel** can join too. The join window offers **Download as a WireGuard config** for `wg-quick`.
- **Joining is fully undoable.** Press **Leave the VPN** on the server, or **Remove** it on the hub. To come back it needs a new join code.
- **Containers on the hub** (for example Docker) cannot reach the VPN. That is part of "nothing from outside the VPN gets into it".
- **Only paste join codes you made on your own hub.** A join code links your server into that VPN.

### Fixed
- If the VPN card ever failed to draw, the page hid the error and stayed on "Loading…". Errors now show (the panel's own tests found this).

### Under the hood
- `packaging/live/sbin/adminpanel-net`:
  - A VPN interface can have a Quick VPN role (`hub` or `member`) and a `relay` (the servers' /25).
  - The routing rules are written by `render_isolation`.
  - `sync_relay` sets per-interface forwarding, the sysctl file and the ufw rule after every change and every rollback.
  - Up to 250 peers per interface.
- `network.py`: new routes `POST /api/network/vpn/easy/server` (makes a join code) and `POST /api/network/vpn/easy/join` (uses one). Both ask for the password and 2FA code again, and the browser keeps each change. The status separates devices and servers and reports the role, the link to the hub, forwarding, the firewall rule and the routing rules.
- `static/page/vpneasy.js`, `static/vpn.html`: the join form, the Servers list, the **Add a server** window, the joined-server view and the Repair warnings.
- `tests/test_vpn_easy.py` covers the new rules, the join code from both ends, the joined-server role and its limits, the relay switching on and off, and Repair. Undoing any of these safety pieces makes a test fail.

**After upgrading, on the hub, once a server has joined:**
- `ip rule show` lists priorities 74, 76, 77 and 78.
- `sysctl net.ipv4.conf.adminvpn.forwarding` prints `1`.
- `ufw status` shows an `ALLOW FWD` line on `adminvpn`.

---

## v6.37.1: Quick VPN safety fixes (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.37.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Quick VPN: safety fixes
Quick VPN (6.37.0) was put through a safety test: real WireGuard tunnels between isolated test networks, built from the configs the panel itself produces, plus hostile input against the server's network helper and the API. The VPN itself held up. Strangers get no answer at all. Wrong keys and wrong preshared keys get nowhere. A device cannot pretend to be another device. A removed device, and a stolen copy of its config, are locked out at once. The test also found the problems below, and this release fixes all of them.

- **Devices reach this server and nothing else.** On a server where IP forwarding is switched on and the firewall does not drop forwarded traffic (LXD, libvirt, a router setup, or ufw turned off can leave it like that), a VPN device could reach your other devices and the private network behind the server. The VPN now carries a routing rule that refuses anything arriving on it that is not for this server itself, whatever the forwarding switch and the firewall say. The panel and the server's own addresses stay reachable.
- **Your password and 2FA code are asked again** to turn the VPN on and to add a device, as pairing a phone already did. A new device is a new way into the server, so a stolen session alone can no longer create one.
- **Your browser keeps each change.** Quick VPN used to confirm its own changes. Now, like every other network change in the panel, a change undoes itself after two minutes unless your browser confirms it can still reach the panel. The page confirms on its own as soon as the answer arrives, and a device's QR code is only shown once it has been kept.
- **60 devices really fit.** Every device's preshared key counted towards a limit of 40 stored keys meant for unused drafts, so only 39 devices could be added. Keys in use no longer count. When a change is kept, the keys it stopped using are deleted straight away (for example a removed device's preshared key), instead of a week later.
- **The advanced editor leaves Quick VPN alone.** The advanced editor saves the whole VPN list from its draft, so a draft opened before you removed a device in Quick VPN could bring that device back. The server now ignores what any draft says about Quick VPN's interface. The editor shows it as "Managed by Quick VPN", and the name `adminvpn` is reserved.
- **Operators and viewers** could see, through the VPN status, whether the administrator-only sign-in address list is on. Now only administrators see that.
- **The downloaded config** (it holds the device's private key) is released from the browser tab's memory right after the download.
- **A port typed with an unusual digit** (for example ²) made the network helper fail with a Python error. Ports now accept only 0 to 9 and get a clear message otherwise. This also affects the advanced editor.

**If you turned Quick VPN on with 6.37.0:** the card shows **Add the protection**. Press it once. The protection is also added with your next device change.

**After upgrading, on the server:** `ip rule show` should list `from all iif adminvpn lookup 7077`, and `ip route show table 7077` should show `unreachable default`.

### Under the hood
- `packaging/live/sbin/adminpanel-net`: an `isolate` setting for one VPN interface, written to its `.network` file as a `[RoutingPolicyRule]` (incoming interface, table 7077, priority 77) and a `[Route]` of type `unreachable` in that table. The key limit counts only keys no applied setting uses. `confirm` deletes the keys the kept change stopped using. Endpoint ports must be ASCII digits.
- `network.py`: Quick VPN changes are applied with a 120-second rollback timer and kept by the page (`POST /api/network/confirm`). Turning on and adding a device use the same password-and-code check as phone pairing. There is a new `POST /api/network/vpn/easy/protect`. `POST /api/network/apply` keeps Quick VPN's interface as it is on the server.
- `static/page/vpneasy.js`, `static/vpn.html`, `static/page/vpn.js`: password and code fields, keeping each change, the protection button, the read-only `adminvpn` row, and releasing downloaded configs.
- `tests/test_vpn_easy.py` covers every fix, and undoing any one of them makes it fail.

---

## v6.37.0: Quick VPN, a WireGuard VPN you set up with one button (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.37.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Quick VPN, a WireGuard VPN you set up with one button
At the top of **Networking → Configuration → VPN** there is now a **Quick VPN** card. It is the simple way to reach this server (and its panel) from your phone or laptop without leaving the panel open to the whole internet.

1. **Turn on the VPN.** The panel makes a private network that only your own devices can join (it picks a free `10.x.0.0/24`, starting at `10.77.0.0/24`, and never one that overlaps a network the server already uses), creates the server's key, starts the tunnel and opens its UDP port in the firewall. You never type a `wg` command.
2. **Add a device.** Give it a name and confirm the server's public address. The panel makes the device's keys and shows a **QR code** for the free WireGuard app on a phone, and a `.conf` file to import on a computer. The device's private key is shown once and is **never stored** on the server; closing the window wipes it from the page.
3. **See who is connected.** The list shows each device's address, whether it is connected right now, when it was last seen and its traffic. **Remove** takes a device off the VPN at once.
4. **Turn it off** again whenever you like. Doing so also removes the firewall rules it added.

Things it does for you, so you don't get caught out:

- It refuses to remove the device you are using, or to turn the VPN off, while you are connected through it. Both would cut you off.
- Every change goes through the same checks and the same automatic rollback as the advanced network editor.
- It tells you when the firewall is missing a rule, and when **Where people may sign in from** is on and does not include the VPN network (the panel would refuse VPN devices until you add it).
- It reminds you that cloud servers (AWS, Lightsail, Azure, DigitalOcean…) have a second firewall in the provider's own website, and the VPN's UDP port must be opened there too.
- Operators can look at the card. Only administrators can change anything. Every change is in the audit log (never the keys or configs).

**What it does not do yet:** it is a hub for your devices to reach **this** server. It does not yet let devices reach each other or other servers through it (that needs forwarding, planned for a later version), and it does not close the panel to the public for you. Once the VPN works, restrict the public port yourself.

### Fixed: "Generate a peer config" did nothing
The advanced editor's **Generate a peer config…** button asked the server's network helper for a command (`wg-peer`) that the helper never had, so it always failed. The command now exists. It makes the device's key pair and, optionally, a preshared key, builds the config file, and stores only the preshared key. The device's own private key is printed once and not kept.

### Fixed: options that looked available but did nothing
The advanced editor offers **Gateway** (forwarding and NAT) and **full tunnel**, and the peer generator offered "Everything". None of them was connected to anything in the helper, so ticking them silently changed nothing. They now say **not available yet** and are refused with a clear message instead of being ignored, and the generator no longer offers "Everything". The README no longer lists them as features.

### Under the hood
- `packaging/live/sbin/adminpanel-net`: new `wg-peer` command; key storing moved into one function shared by `wg-key` and `wg-peer`; clear errors for the gateway and full-tunnel options.
- `network.py`: new routes under `/api/network/vpn/easy` (`GET`, and `POST` for `enable`, `device`, `revoke`, `disable`).
- New `static/page/vpneasy.js`; `static/vpn.html` carries the card and the device window.
- `tests/test_vpn_easy.py` covers the helper (against a fake `wg`), the routes (against a stand-in helper) and the page wiring.
- No new package is needed: `wireguard-tools` is already recommended by the `.deb` and checked by `adminpanel-selfcheck`, and the QR code is drawn by the `qrcode` library the panel already ships.

---

## v6.36.1: The editor window stays over the page (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.36.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: the editor opened at the bottom of the page and dragged the file list down with it
In 6.36.0 the editor's window was given a `display` of its own, which also applied while it was **closed**. A closed `<dialog>` is supposed to disappear; this one stayed in the page, below the file list, which made the page taller, and the browser then did not always treat the next open as a window over the page. Opening a file could scroll the file list to the bottom and show the editor there, half off the screen and with the page behind it still live.

- The editor's layout now applies only while it is open (`#editor[open]`), so a closed editor is gone from the page again.
- Both file manager windows are pinned to the middle of the browser window, so even if a browser or an extension ever takes one out of its top layer, it cannot fall to the bottom of the page.
- Opening a file no longer moves the page: the editor asks for the keyboard without scrolling, puts the scroll position back, and opens the window again as a proper one if it finds that it is not.
- `tests/test_editor.py` now checks all of this, so it cannot come back.

---

## v6.36.0: A code editor in the file manager (2026-11-24)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.36.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a code editor in the file manager
Opening a text file in the file manager now opens a proper editor instead of a plain box. It is written for this panel, needs no internet and adds no packages: nothing is fetched from a CDN, so it also works on a server with no way out to the internet.

- **Line numbers**, the line you are on, and a status line with *Ln, Col*, the language, the indent and a **Wrap** switch.
- **Colours** for 26 languages, picked from the file's name or its `#!` line: Python, JavaScript, TypeScript, JSON, HTML (the `<script>` and `<style>` parts get their own colours), XML, CSS, Sass, shell, Java, C and C++, Go, Rust, PHP, Ruby, Perl, Lua, SQL, YAML, config and unit files, nginx, Dockerfile, Makefile, Markdown and diffs. The language can also be chosen by hand at the bottom right.
- **Indenting that behaves:** Tab and Shift+Tab indent the lines you selected, Enter keeps the indent (and adds one after `{` or a Python `:`), Backspace takes a whole indent away, brackets and quotes close themselves, and the editor keeps the file's own style (tabs, or 2, 4 or 8 spaces).
- **Keys:** Ctrl+S save, Ctrl+F find, Ctrl+H find and replace, Ctrl+G go to line, Ctrl+/ comment or uncomment, Ctrl+D duplicate the line, Alt+Up / Alt+Down move lines. Undo and redo are the browser's own, so they cover everything above.
- **Find and replace** with a match count, next and previous, replace one and replace all.
- **Expand** fills the window, and a dot next to the name shows when there is something not saved; closing with changes asks first.
- Colours go off by themselves above 160 KB so a very large file still opens quickly, and the 256 KB edit limit is unchanged.
- An **Edit** entry in the right-click menu opens any file in the editor, even one that would otherwise be downloaded.

Nothing changed on the server: the same `GET /api/fs/read` and `PUT /api/fs/write` are used, and a save still refuses when the file changed since it was opened. No new package is needed, so the `.deb` dependencies are unchanged.

- New files `static/page/editor.js` and `static/editor.css`; `static/files.html` and `static/page/files.js` use them.
- New test `tests/test_editor.py` (it runs the colouring under `node` when node is installed).

---

## v6.35.1: A copy you delete on purpose is not reported as missing (2026-11-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.35.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: deleting a backup copy on purpose no longer raises "A backup is missing"
The check for vanished copies compared the recorded backups with the files on disk, so a copy you deleted yourself, from the web page or from the phone (6.35.0), was reported as missing and raised a critical alert. The helper now remembers which copies were removed on purpose and leaves them out. A copy that disappears by itself is still reported.
- Copies you already deleted before this update keep the old count until they drop out of the "keep N" window.
- Test extended: `tests/test_backup_missing_alert.py`.

---

## v6.35.0: Delete a backup copy from the phone (2026-11-23)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.35.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: delete a backup copy from the phone
The phone app (0.31.0) can delete one backup copy, for example a damaged one. Because a deleted copy is gone for good, this is **off by default**.
- New switch in the web panel (Backups, Phone): **Let administrators delete backup copies from the phone app**. It is separate from the restore switch. Only an administrator on a full phone gets the new capability `backup_delete`; an unreadable switch means off.
- New call `POST /api/mobile/v1/backups/{name}/delete`: the body repeats the copy's name, it needs an Idempotency-Key, and the panel refuses (409) when it is the only copy, when a backup or a check is running, or when the destination is not connected.
- Audit: **Backup copy deleted** (`backup_delete`) with the phone and request ID, and **Phone backup deletion switched** (`backup_phone_delete`). Feature flag `backup_delete`; see section 24 of the phone API contract.
- New test `tests/test_backup_delete_v1.py`.

---

## v6.34.0: Check a backup copy from the phone (2026-11-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.34.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: check a backup copy from the phone
Since 6.33.0 the panel tests one copy a day. Now the phone app (0.29.0) can test a copy on demand and shows what the checks found.
- New call `POST /api/mobile/v1/backups/{name}/check`: reads one copy right through (nothing is extracted or sent to the phone) and answers `{ok, entries}` or, for a damaged copy, `{ok: false, error}`. It needs the same right as starting a backup (operators and administrators on a full phone), an Idempotency-Key, and only one check runs at a time. It is recorded the same way as the web page's Check button, so a good result clears the "backup copy is damaged" alert.
- Every copy in the phone API now says when it was last checked and whether it was fine (`checked`: `{t, ok}`, or none).
- Audit: **Backup copy checked** (`backup_check`), with the phone and request ID. Feature flag `backup_check`; see section 23 of the phone API contract.
- New test `tests/test_backup_check_v1.py`.

---

## v6.33.0: Backup copies are checked on a schedule (2026-11-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.33.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: backup copies are checked on a schedule
Having a copy is not the same as being able to restore from it. A copy can be cut short or damaged on the disk or share and you would only find out on the day you need it.
- When scheduled backups are on, the hourly run now **reads one copy right through** (`tar -tz`; nothing is written or extracted) at most once every 20 hours. A copy never checked goes first, newest first, then the one checked longest ago, so every kept copy is tested in turn. It runs at idle priority, never while a backup is running, and never connects a destination that is not already connected.
- A failed read is tried once more before the copy is called damaged, and a slow check or a copy that was deleted while it was read records nothing.
- The Alerts list (and email, chat and phone alerts) shows **"A backup copy is damaged"** (critical). It clears when the copy is deleted, pushed out by newer ones, or checked again and found fine.
- The Backups page shows, under each copy, when it was last checked and whether it was fine. The **Check** button records its result the same way.
- The phone gets its own event type, `backup_damaged`, opening the Backups screen (app 0.28.2 gives it the backup icon).
- The root helper's `brief` report carries a new `verify` field ({copies, checked, bad, last_t, bad_t}); results are kept in `/var/lib/adminpanel/backup-verify.json`. The rule lives in `backupcheck.damaged_alert()`.
- New test `tests/test_backup_verify.py` (includes the real helper).

---

## v6.32.1: Backup alerts open the Backups page (2026-11-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.32.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: the "Open" button on backup alerts
The **Open** link on every backup alert (backup failed, overdue, grew, and the new "A backup is missing") pointed at `/backup.html`, which does not exist, so it showed "Not Found". It now opens the Backups page (`/backups.html`). Found while testing the missing-backups alert.
- Tests for the backup alerts now check the correct link.

---

## v6.32.0: Alert when backups that should still be kept are missing (2026-11-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.32.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a warning when backups you should still have are gone
"Keep the newest 7 copies" only means something if the copies are really there. Someone deleting copies by hand, a cleaned backup folder or a swapped disk used to go unnoticed until the day you needed a restore.
- The Alerts list (and email, chat and phone alerts) now shows **"A backup is missing"** or **"Some backups are missing"** when copies that the keep rule should still hold can no longer be found in the backup folder. It is a warning, and critical when all or all but one of the recent copies are gone.
- Normal pruning never triggers it: old copies are only removed once newer ones push them out of the newest N. Only copies recorded for the current destination count, and it needs two recorded copies before it can judge. It clears by itself once newer copies replace the missing ones.
- It does not look when the destination is not connected (a network share that is down says so in its own way), and it never connects one.
- The phone gets its own event type, `backup_missing`, opening the Backups screen (app 0.28.1 gives it the backup icon).
- The root helper's `brief` report carries a new `kept` field ({keep, expected, missing}). The rule lives in `backupcheck.missing_alert()`.
- New test `tests/test_backup_missing_alert.py` (includes the real helper).

---

## v6.31.2: Fix: release check finds bandit in the virtualenv (2026-11-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.31.2_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: the release check finds bandit in the panel's virtualenv
- `tools/release-check.sh` only looked for `bandit` on the PATH, so it said "bandit is not installed" even when it was installed in the panel's virtualenv (`./.venv`). It now tries the virtualenv's Python first (`python -m bandit`), then the PATH, and skips the `.venv` folder when scanning.
- Nothing in the panel itself changes. A scan of the current source reports no medium or high findings.

---

## v6.31.1: Tidy: unused imports removed (2026-11-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.31.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Tidy: unused imports removed
- Removed the 16 imports that nothing used (in `aging.py`, `audit.py`, `auth.py`, `autoupdates.py`, `create_user.py`, `diskusage.py`, `enroll_2fa.py`, `fs.py`, `images.py`, `ipallow.py`, `logins.py`, `packages.py`, `paneladmin.py`, `storage.py`, `volumes.py` and the `adminpanel-aging` helper). Nothing changes for users.
- `tools/release-check.sh` now reports no unused-import warning. The imports in `app.py` stay on purpose: each one registers a router.

---

## v6.31.0: Browse and restore backups from the phone, off by default (2026-11-22)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.31.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: browse and restore backups from the phone (off by default)
- On the Backups page there is a new tick box, **Let administrators browse and restore copies from the phone app**. It is **off** until you turn it on. Only administrators on a full phone get it; phones with read-only access and operators never do.
- With it on, the phone app (0.28.0) can look inside a copy, search it, restore chosen files or a whole copy, and delete restored folders.
- A restore only copies files into the protected restored-folders area, exactly like the web page. It never touches live files, and the phone cannot download what it restored: putting a file back is still done on the server's console.
- Every restore and delete from a phone is written to the audit log with the phone and request ID; changing the tick box is audited too. The phone API contract has a new section 22.
- New phone calls: `GET /backups/{name}/files`, `POST /backups/{name}/restore`, `GET /restores`, `POST /restores/{folder}/delete`; new module `mobilerestore.py` and switch module `backupphone.py`.
- New test `tests/test_restore_v1.py`.

---

## v6.30.0: Alert when a backup is much bigger than usual (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.30.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a warning when a backup is much bigger than usual
A hidden editor folder once took a backup from 110 MB to 600 MB and nothing said so until the disk was full.
- The Alerts list (and email, chat and phone alerts, like every other alert) now shows the warning **"The newest backup is much bigger than usual"** when the latest successful backup is at least twice the usual size (the median of the seven before it) and at least 50 MB bigger. It says how big it is and where to look: Backups, "What makes a backup big".
- It needs three backups before it can say what is usual, and it works for scheduled and manual backups. It clears by itself after the next normal-sized backup. A failed latest run still shows only "The last backup failed".
- The phone gets its own event type, `backup_grew` (it was never mislabelled as a failure), opening the Backups screen.
- The root helper's `brief` report now carries the sizes of the last successful runs. The one rule for "bigger than usual" lives in `backupcheck.growth()` and is shared with the phone's Backups screen.
- New test `tests/test_backup_jump_alert.py` (includes the real helper).

---

## v6.29.0: Phone backups, left out and size trend (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.29.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: what a backup leaves out and how its size changes, for the phone app
For the phone app 0.27.0 (Backups screen).
- `GET /api/mobile/v1/backups` now also says which folders backups leave out (the standard tool and cache folders, and the ones you chose in the web panel) and gives the sizes of the last ten successful copies.
- It says when the newest copy is much bigger than usual (at least twice the median of the earlier ones and at least 50 MB more), the kind of jump that a hidden editor folder caused on the test server.
- Read only. Older phone apps ignore the new fields; an older panel simply lacks them.
- The root helper's `status` now reports its built-in skip list, so the phone and the panel never disagree about it. New test `tests/test_mobile_backup_trend.py`; contract section 12 updated.

---

## v6.28.0: Backup folders to leave out and sizes (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.28.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: see what makes a backup big, and choose folders to leave out (Backups page)
Prompted by a backup that grew from 110 MB to 600 MB because of a hidden editor folder.
- **Folders to leave out:** a new box in the settings. Each line is a full path inside a folder you save (for example `/home/you/Downloads`). Backups skip it and everything below it. The helper checks every line again: it must be a plain full path (no `..`, no `*`, `?` or `[`), it must exist and lie inside a saved folder, at most 30. A refused save changes nothing.
- **What makes a backup big:** a new Measure button lists the biggest folders one and two levels inside the folders you save, with their sizes (before compression), and a **Leave out** button on each that adds it to the box. The total, and how much of it is already left out, is shown. Measuring stops after 100 seconds.
- Editor servers and caches (`.vscode-server`, `.cursor-server`, `.cache`) stay left out as in 6.26.1.
- The audit record of a settings change now says how many folders are left out. Old settings files without the new field keep working.
- New root-helper command `adminpanel-backup sizes` (read only), new route `GET /api/backup/sizes`; new tests `tests/test_backup_exclude.py` (runs the real `tar` and `du`) and `tests/test_backup_route_exclude.py`.

---

## v6.27.0: Free-space overview for the phone (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.27.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: free-space overview for the phone app
For the phone app 0.26.0, which shows a "Free up space" screen. It opens from a disk alert and from More.
- New read-only call `GET /api/mobile/v1/freespace` (contract section 21): how full the root disk is, and what could give space back (package cache, unused packages and old kernels, the system journal, growing the root volume), the largest first.
- Any role can read it. Nothing can be changed from the phone; cleaning up stays on the web panel (Storage, Free up space), where only administrators can do it.
- The answer holds sizes and at most eight package names, never paths or commands, and is kept for 30 seconds.
- New `features.freespace` flag in the phone capabilities; new test `tests/test_freespace_v1.py`.

---

## v6.26.2: Failed backups are always reported (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.26.2_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: a failed backup is reported even when scheduled backups are off
Found on the test server: a backup started by hand was refused because the disk was nearly full, and nothing warned about it, because the backup alerts only watched scheduled backups.
- With scheduled backups off, a backup that failed (for example "less than 500 MB free") now raises the critical alert "The last backup failed". It shows on the Alerts page, in email and chat alerts, and on the phone, and it goes away when a backup succeeds or after seven days.
- The phone's Backups screen shows the same problem instead of only "Scheduled backups are off".
- Scheduled backups behave as before.
- New test `tests/test_backupcheck.py`.

---

## v6.26.1: Backups skip editor servers (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.26.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: backups no longer swallow editor servers and caches
Found on the test server: after a few days the backup grew from about 110 MB to 600 MB, because the home folder held a VS Code remote server (`.vscode-server`). With the disk nearly full, the next runs were then refused by the 500 MB free-space guard.
- Folders named `.vscode-server`, `.vscode-server-insiders`, `.cursor-server` and `.cache` are now left out of backups. They are downloaded again when needed; your own files are unchanged.
- New test `tests/test_backup_skip.py` runs the real `tar` and checks what is in the archive.

---

## v6.26.0: Free up space page (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.26.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Free up space (Storage > Free up space)
A page for when the disk is nearly full. It shows how much room is left and what can safely be given back:
- **Package cache**: empties the downloaded `.deb` files (`apt-get clean`).
- **Unused packages and old kernels**: shows the exact list first, then removes them (`apt-get autoremove --purge`). The list is refused if it holds the running kernel, the panel, nginx, ssh, sudo, Python or the boot loader.
- **Grow the root volume**: on LVM systems with free room in the volume group, extends the root volume and its file system in one step.
- Only administrators can change anything; every action is written to the audit log with the space freed. One cleanup runs at a time.
- A root helper (`adminpanel-freespace`) does the work; the panel never runs apt itself. The self-check tests it.
- New test `tests/test_freespace.py` (verified with stubbed commands; try it on a real machine first).

---

## v6.25.1: Setup fixes for Debian (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.25.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: first-time setup on a fresh Debian
Found while setting the panel up on a plain Debian 13 machine.
- `adminpanel-setup` and `adminpanel-selfcheck` now set their own PATH. After `su` (without the dash) root's PATH lacks `/usr/sbin`, so setup claimed "nginx is not installed" although it was.
- When nginx will not start during setup, the message now says why in plain words. The common case on Debian is another web server (Apache) already using port 80 while nginx's own `default` site wants it; setup shows the exact command that switches the default site off (it only removes a shortcut) and tells you to run setup again. Before, it stopped with only systemd's "see journalctl".
- New test `tests/test_setup_nginx_fail.py`.

---

## v6.25.0: Security scan clean-up (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.25.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Security scan clean-up (no change in what the panel does)
- The bandit scan now reports **no medium or high findings**. Each of the 15 was read, and none was a real hole:
  - 10 SQL notices (approvals, maintenance windows, alert centre, performance history) build their text only from fixed module constants or a number checked to a range; every value from a request is bound as a parameter. Each is marked `# nosec B608` with that reason.
  - 2 SSH command notices (file manager and remote servers): one runs only shell-quoted, base64-wrapped arguments, the other a fixed command with the request sent as JSON on stdin. Marked `# nosec B601`.
  - 1 temp-folder notice (the Terminal's key goes to the RAM folder `/dev/shm` so it never reaches a disk). Marked `# nosec B108`.
  - 1 weak-hash notice: the audit record id is a short SHA-1 of the record. It is not a security hash, so it is now marked `usedforsecurity=False` (the ids do not change).
  - 1 URL notice: alerts now refuse any address that is not `http://` or `https://` before opening it (a small hardening; the built-in services already use https).
- `tools/release-check.sh` now treats a new medium or high bandit finding as a failure.
- New test `tests/test_bandit_fixes.py`.

---

## v6.24.0: Command presets from the phone (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.24.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: edit command presets from the phone app (with app 0.24.0)
- Administrators on a full phone can add, edit, reorder and delete command presets in the app. The phone calls `GET` and `PUT /api/mobile/v1/presets/manage` (contract section 20); the panel saves through the same root helper as the web editor, which checks every entry again (full program path, no shells or interpreters, limits).
- **It is off by default.** Presets are commands that run as root, so you turn it on yourself: web panel, Command presets, tick "Let administrators edit these presets from the phone app". That switch can only be changed from the web panel, never from a phone. Operators, viewers and read-only phones never get the editor, and untick the box to close it again.
- Every save from a phone is in the audit log with the phone and request ID (`presets_save`, `presets_save_refused`); switching the option is logged as `presets_phone_edit`.
- New module `presetsphone.py` (included in the package); new capability `presets_edit` and feature flag `presets_edit`.

---

## v6.23.2: Test fixes (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.23.2_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: two tests failed on a normal (non-root) server
- `tests/test_maint_v1.py` ended a maintenance window in the same second it began, which the panel (correctly) records as cancelled. The test now waits a second first.
- `tests/test_presets_temp_v1.py` runs the root helper, which only trusts files owned by root. As a normal user it now reports "skipped" instead of failing; run it with `sudo ./.venv/bin/python tests/test_presets_temp_v1.py` to include it.
- The release checklist's missing-module hint now says `./.venv/bin/pip install <name>`.

---

## v6.23.1: Release checklist fixes (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.23.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: the release checklist on a normal server
- The commit-author check compares the e-mail address only, so `kofi` and `Kofi` both pass.
- The panel tests run with the panel's own virtualenv when one is found (`$VIRTUAL_ENV`, `./.venv`, `~/.venv`), so they no longer skip for a missing `pyotp` or `fastapi`.
- `tests/test_presets_save.py` needs root; run as a normal user it now reports "skipped" instead of failing. Run it with `sudo` to include it.

---

## v6.23.0: Release checklist script (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.23.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a release checklist script for maintainers
- `bash tools/release-check.sh` runs every check before you tag a release: git state (clean tree, tag not already used, commit author, no co-author trailers), version numbers agree across `packaging/VERSION`, the release notes, the install guide and the README, every Python file compiles, pyflakes finds no undefined names, shell scripts and page scripts parse, the sudoers files pass `visudo`, all panel tests pass, bandit scan, and the .deb builds with every module, page and the self-check inside it.
- It prints PASS, WARN or FAIL for each check, saves the same text to `release-check-report.txt`, and ends with the tag and release commands. It never changes files, commits, tags or pushes.
- `--no-build` skips the package build; `--selfcheck` also runs `adminpanel-selfcheck` when the package is installed on that machine.
- The panel tests now live in the repository under `tests/` (run one with `PYTHONPATH=. python3 tests/test_panel.py`). Nothing changes for people running the panel.

---

## v6.22.0: Logo fix for the phone app (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.22.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: the logo showed as a black square in the phone app
- Some distribution logos (the Ubuntu one is an example) colour their shapes with a CSS `<style>` block. Browsers handle that, but the phone app's SVG drawer ignores it, so every shape came out black.
- The phone call `GET /api/mobile/v1/distro` now copies simple class rules onto each shape before sending the logo. A logo that uses CSS it cannot translate is not sent at all, so the app shows no logo instead of a black square. The web pages are unchanged.
- Works with phone app 0.23.1, which also refuses to draw an SVG that still contains a `<style>` block.

---

## v6.21.0: Browser-tab icon is the distribution logo (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.21.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Browser-tab icon is the distribution logo
- The icon on the browser tab (and in bookmarks) is now the logo of the Linux distribution the server runs, on every page including the sign-in page. It is the same logo the sign-in page and top bar show, including a file you put in `/etc/adminpanel/logos/`.
- If the system has no logo, the browser keeps its default icon. Browsers keep tab icons for a while, so after updating you may need to reload the page once or twice (or close and reopen the tab) to see the new icon.
- No new package, no setting changes, no API changes.

---

## v6.20.0: Distribution logo for the phone app (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.20.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Distribution logo for the phone app
- New read-only phone call `GET /api/mobile/v1/distro` (contract section 19, `features.distro`). It returns the short distribution name and, when the system has a logo, the image as base64 over the same pinned connection (SVG or PNG, at most 120 KB). With no logo it returns `null` and the app shows its own icon.
- It uses the same logo as the sign-in page and top bar (`distrologo.py`), including a file you put in `/etc/adminpanel/logos/`.
- The panel ships no distribution artwork. Needs phone app 0.23.0 to be displayed; older apps ignore it. No new package, no setting changes.

---

## v6.19.0: Command presets editor (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.19.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Create command presets in the web panel
- New page **Tools, Command presets**: add, edit, reorder and delete the fixed commands the phone app can run, with no JSON editing. Type the command as one line; the page shows how it is split into parts (no shell, so `|`, `&&`, `>` and `$VAR` are plain text). Examples can be filled in with one click. Each save checks every entry and keeps the previous list as `presets.json.bak`.
- **Safety:** administrators only, in the browser only (the phone is refused, as for every administrators-only page). The panel account still cannot write the file; the root helper `adminpanel-presets` has new `dump` and `save` commands that re-check each entry (full program path, root-owned and not writable by others, 1 to 25 seconds, at most 20 presets) and replace `/etc/adminpanel/presets.json` atomically, owned by root. Every save is in the audit log.
- Presets made in the editor cannot start a shell or interpreter (`sh`, `bash`, `python`, `env`, `sudo` and similar); use a root-owned script instead. Presets you wrote by hand keep working exactly as before, and hand-editing the file is still supported.
- New module `presetsadmin.py`; the sudoers entry for the helper gains `dump` and `save`. The phone app is unchanged (it still only lists and runs presets).

---

## v6.18.0: Distribution logo in the top bar (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.18.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Distribution logo in the top bar
- The logo of the Linux distribution (the same one the sign-in page shows since 6.17.0) now also sits at the left of the top bar, next to your user name and the server name, on every page.
- If the system has no logo, the top bar looks exactly as before. Put `<id>.svg` or `<id>.png` in `/etc/adminpanel/logos/` to choose the image yourself.
- Long server names are now shortened with an ellipsis instead of pushing the layout. No new package, no setting changes, no API changes.

---

## v6.17.0: Distribution logo on the sign-in page (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.17.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Sign-in page shows the logo of the system it runs on
- The sign-in page now shows the logo of the Linux distribution installed on the server (Ubuntu, Debian, Linux Mint and so on) inside the dial mark, and says "Sign in to manage this Ubuntu server". Only the short distribution name is shown before sign-in, never the version.
- The panel ships **no** distribution artwork. It uses the logo files the system already has (icon themes, `desktop-base`, the `LOGO=` entry of `/etc/os-release`). To use a particular image, put `<id>.svg` or `<id>.png` (for example `ubuntu.svg`) in `/etc/adminpanel/logos/`; that file wins. With no logo found, the panel's own dial mark is shown, as before.
- New module `distrologo.py` with two read-only routes, `/api/distro` and `/api/distro-logo`. Only `.svg` and `.png` files up to 300 KB are served, with a sandboxing content-security policy.
- Package: `desktop-base` is now suggested (it carries the Debian logo), and `adminpanel-selfcheck` reports whether a logo was found (a note, never a failure).

---

## v6.16.0: Sign-in page in the new look (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.16.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Sign-in page in the new look
- A small gradient dial mark above the title, a gradient line along the top of the card, and centred heading text, in both the dark and light themes.
- Sign-in itself is unchanged: same fields, same two-factor step. No new package, no setting changes, no API changes.

---

## v6.15.0: More pages in the new look (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.15.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### More pages in the new look
- **Disk usage** and **Startup** bars use the same cyan-to-green gradient as the dials and meters.
- **Alerts** cards and the "all clear" box sit on the card colour, so they match the rest of the charcoal theme.
- No new package, no setting changes, no API changes.

---

## v6.14.0: Gradient style on History and Storage (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.14.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Gradient style on the History charts and Storage meters
- **History charts** (Overview) use the same cyan, green and yellow as the dials, with a soft fade under each line.
- **Storage usage meters** are rounded gradient bars. They turn warm from 75 % full and pink-orange from 95 %.
- The live sparklines on the Overview cards use the same colours. Both themes are supported.
- No new package, no setting changes, no API changes.

---

## v6.13.0: Web look matches the phone app (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.13.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Web look matches the phone app
- **Charcoal dark theme.** The dark theme now uses neutral charcoal greys (page `#202020` fading to `#191919`, cards `#262626`, edges `#343434`) in place of the earlier blue-grey. The light theme keeps its colours.
- **Gradient dials on the Overview.** CPU, Memory and Disk are shown as 270-degree gradient dials with the percentage in the middle, a soft glow in the dark theme, and warmer colours from 75 %. They follow the Dark / Light button.
- No new package, no setting changes, no API changes. Nothing to do on the phone.

---

## v6.12.1: Housekeeping (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.12.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Housekeeping
- Removed five unused imports and one unused variable in the phone-app modules (`mobile.py`, `mobiletemp.py`, `mobileapprovals.py`, `chatalerts.py`). Nothing changes for you; the code is just tidier and a source check (`pyflakes`) is now clean for them.
- No new package, no setting changes, and the phone app needs no update.

---

## v6.12.0: Push alerts to the phone through ntfy (2026-11-21)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.12.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: push alerts to the phone (ntfy)
A new section on the *Alerts* page, **Push to the phone (ntfy)**. Alerts are sent to a topic on an ntfy server (the free ntfy.sh by default, or your own), and the free **ntfy** Android app shows them the moment they arrive, even when the AdminPanel app is closed. It works beside email, Telegram and WhatsApp and sends the same messages, including sign-in notices.
- **Make a topic** creates a random topic. Anyone who knows the topic can read the alerts, so keep it private. A private server can be used with an access token, which is kept in its own file readable only by the panel account and never sent back.
- The panel never follows a redirect from the push server, so the token only goes where you set it.
- The phone app (0.21.0) has a **Push alerts** screen for administrators: it shows the topic, opens the ntfy app already subscribed, and sends a test.

Details: [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 18. The capabilities answer has the `push` feature and the `push_info` capability.

### Good to know
- No new package is needed: the panel calls the ntfy server over HTTPS itself.
- Older app versions keep working and simply do not show the new screen.

---

## v6.11.0: Command presets and temporary read-only access for the phone app (2026-11-20)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.11.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: command presets for the phone app
You decide which quick commands the phone may run. Write them in `/etc/adminpanel/presets.json` (root-owned); the phone lists them and runs one **by name**. It can never type a command.
- A new root helper, `adminpanel-presets`, re-reads the file each time and runs the stored command directly: no shell, 25 seconds at most, output cut at 4 KB.
- A file that is not owned by root, or a program others can write to, is refused.
- Operators and admins can run presets; `"admin_only": true` limits one to admins. Read-only phones can only look.
- One preset at a time. Every run is in the audit log with the phone and request ID.
- A first preset, `check-disk`, is installed only if you have no presets file yet.

### New: temporary read-only access
An admin on a full phone can make a QR that gives another phone **read-only** access for 15 minutes, 1 hour or 24 hours. It ends by itself and can be revoked at once. The QR works once for 10 minutes; at most 3 temporary accesses exist at a time; every step is audited.

Details: [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), sections 16 and 17. The capabilities answer now has `presets` and `temp_access` features and `presets_run` and `temp_access` capabilities.

### Good to know
- No new package is needed. `adminpanel-selfcheck` now checks the presets helper and its sudo rule.
- Older app versions keep working and simply do not show the new screens.

---

## v6.10.0: Two-person approval for the phone app (2026-11-20)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.10.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: two-person approval for the phone app
A risky action can now need two people. An operator or admin **requests** it from the app; a **different administrator approves** it, and only then does the panel run it, under the approver's name.
- Actions are a fixed list: reboot, install updates, run a backup. No free text, no commands.
- Nobody can approve their own request, a request expires after 10 minutes, and each approved request runs at most once.
- A phone can reboot the machine **only** through an approval.
- An administrator can make "install updates" and "run a backup" approval-only for phones (the policy, off by default). The web panel is not affected by the policy.
- Every step is in the audit log with the phone and request ID.

Details: [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 15. The capabilities answer now says `"approvals": true` and has `approval_request`, `approval_decide`, `approval_needed_updates` and `approval_needed_backup`.

### Good to know
- No new package is needed. Older app versions keep working and simply do not show the new screen.
- With the policy on, an older app that still shows a Backup or Install button gets a clear "needs a second administrator's approval" refusal instead of the action.

---

## v6.9.0: Audit log, incident timeline and incidents for the phone app (2026-11-20)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.9.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: records for the phone app (admins)
An admin's phone can now read three things, all redacted by the panel before they leave it:
- **Audit log** (`/api/mobile/v1/audit`): who did what, from which device, with what result. Filter by person, action, result and time (1 hour to 30 days or an exact window) and search; pages never shift when new lines are written meanwhile.
- **Incident timeline** (`/api/mobile/v1/timeline`): alerts (held ones marked) and notable actions merged into one chronology for up to 7 days. If one source cannot be read, the answer says so instead of silently leaving it out.
- **Incidents** (`/api/mobile/v1/incidents`): bursts of warning or critical alerts from the last 30 days, so you can pick "what happened Tuesday night".

Only a short list of harmless fields is ever passed on (never paths, commands, passwords, keys, codes or file contents), and every address comes with a masked twin so an export can leave the last part out. The web audit page is unchanged and still admin-only; operators, viewers and read-only phones get 403 from the new calls.

Details: [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 14. The capabilities answer now says `"audit": true`, `"timeline": true` and `audit_view` is true for an admin's phone.

### Good to know
- Nothing is stored or changed: these calls only read the existing audit log and alert history.
- No new package is needed. Older app versions keep working and simply do not show the new screens.

---

## v6.8.0: Maintenance windows and service dependents for the phone app (2026-11-20)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.8.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: maintenance windows for the phone app
Admins can announce planned work from the phone: `POST /api/mobile/v1/maintenance` starts a window now or at a chosen time (5 minutes to 24 hours, up to 30 days ahead, with an optional reason). While a window with muting is active, new alerts are **held**: they are still recorded and still listed (marked `muted`), but they do not raise the unread count and are not delivered to a phone's background check. Nothing is hidden or deleted. The start and the end of a window are announced as alerts of their own, and the end says how many alerts were held. An alert that appeared during the window and is still active afterwards is announced again when the window ends.

Only admins can start, plan or end a window (a read-only phone cannot). Every change needs an `Idempotency-Key` (a retry never creates two windows), windows never overlap, and each change is written to the audit log (`maintenance_start`, `maintenance_schedule`, `maintenance_end`) with the phone and request ID. Everyone who can view can see the current and planned windows.

### New: what depends on a service
`GET /api/mobile/v1/units/dependents?name=...` lists the units that depend on a service, with their state, so the phone can warn "3 running services depend on this" before you stop or restart something. It is read-only.

Details: [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 13. The capabilities answer now says `"maintenance": true` and `"service_dependents": true`.

### Good to know
- The alert log gains a `muted` column; it is added automatically on first start and old events count as not held.
- The web panel's own alert page is unchanged. Older app versions keep working; they do not know about held alerts and will list them like any other.
- No new package is needed.

---

## v6.7.0: Backup management for the phone app (2026-11-20)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.7.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: backup management for the phone app
The phone app can now see and manage backups: `GET /api/mobile/v1/backups` says whether a backup is idle, starting or running (with elapsed time and the size written so far), the last result, the last good copy, the destination, the schedule, how many copies exist and how much disk is free, and whether the next run will remove the oldest copy. There is also a history of runs (successes, failures and cancellations, newest first) and the list of copies on the destination.

**Back up now** and **Cancel** are available from the phone for roles that may run backups. Both need an `Idempotency-Key`, so a bad connection and a retry can never start two backups. Only one backup runs at a time; asking for a second gets a clear 409. Both actions are written to the audit log with the phone and the request ID (`backup_start`, `backup_cancel`).

Cancelling stops the running backup safely: the unfinished file is removed, finished copies and the last result stay untouched, so cancelling never raises a false "backup failed" alert. Only backups started from the panel or the timer can be cancelled; one started by hand in a terminal is refused with an explanation.

The backup helper now keeps a bounded history of the last 30 runs (`/var/lib/adminpanel/backup-history.json`) with start time, duration and how many old copies were removed. It also reports progress while a backup runs.

The phone never sees host paths, share passwords or the contents of a copy. Details: [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 12. The capabilities answer now says `"backups": true`.

### Good to know
- The package adds two permitted helper commands (`history`, `cancel`) to the backup sudoers file. Nothing else about privileges changes.
- The web Backups page works as before. Older app versions keep working; they do not show the backups screen.
- No new package is needed.

---

## v6.6.0: Performance history for the phone app (2026-11-19)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.6.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: performance history for the phone app
The panel already recorded CPU, memory, disk and network once a minute for seven days (the Overview graphs). The phone app can now read that history: `GET /api/mobile/v1/metrics/history?range=1h|6h|24h|7d` returns up to about 240 chart points, exact minimum / average / maximum for the range, the latest reading, how much of the range was actually recorded, and the panel's own warning levels for display.

The sampler now also records the one-minute **load average** and the **temperature** of the hottest sensor, and notes when a reading could not be taken. A machine without a temperature sensor (most virtual machines) shows temperature as unavailable, never as 0. Gaps stay gaps: while the panel was stopped nothing was recorded and nothing is invented. Every timestamp is the panel's own clock, and the reply says whether the sampler looks stuck, so the phone can label old data as old.

Every role and a read-only phone may read it (it shows what the web Overview already shows); nothing can be changed through it. The calls are in [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 11. The capabilities answer now says `"metrics_history": true`.

### Good to know
- Existing data is kept. The history table gets three new columns when the panel starts; older rows simply have no load or temperature.
- Nothing changes in the web panel. Older app versions keep working; they do not show the performance screen.
- No new package, no root helper and no new audit lines (reading history is not an action).

---

## v6.5.0: Alert center for the phone app (2026-11-19)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.5.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: an alert center for the phone app
The panel now keeps a log of what went wrong and when, so the phone app can show an alert history, an unread count and links to the right screen, and can check in the background for anything new while the app is closed. It watches the same alert engine as the Alerts page and writes one event when something new goes wrong (a failed service, a failed or overdue backup, a disk or memory problem, a failing disk, an expiring certificate), a calm "ok" event when a service recovers or a backup problem clears, and events for newly available security updates and for a restart becoming necessary. The same problem is reported once, not on every check.

Each phone has its own read marks, filters and notification registration. They are deleted when a phone is unpaired or revoked, and a revoked phone receives nothing. The log keeps the newest 2000 events for up to 30 days. Events never contain passwords, tokens or certificate fingerprints.

The calls are in [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 9. Delivery is by the phone checking in (polling); the registration already names a provider, so push delivery can be added later without changing the app's other calls.

### Good to know
- Nothing changes in the web panel. Older app versions keep working; they simply do not show the alert center.
- Two new audit lines: `notify_device_registered` / `notify_device_removed` and `notify_prefs`.
- No new package and no root helper.

---

## v6.4.0: Mobile API v1 foundation (2026-11-19)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.4.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Mobile API v1 (the foundation for the next phone app)
The phone app now has a stable, versioned contract with the panel, written down in [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md). The first endpoint is `GET /api/mobile/v1/capabilities`, which tells the app which panel version it is talking to, who the phone is signed in as, and exactly what that phone may do (look, restart a service, run updates, schedule a restart, start a backup). The answers are worked out by the same permission function the panel already uses to allow or refuse requests, so the list cannot say yes where the panel would say no.

All v1 replies use one envelope with a request ID and the server's time, and every v1 error uses one error format. The request ID is also sent back as an `X-Request-ID` header so a problem seen on the phone can be found on the server.

The document also fixes, for everything the app will add later: one event shape shared by alerts, push messages and the audit log, paging rules, safe retries for actions that start work, which actions need which right and which audit record, and the rules the app follows for storing server details and upgrading them.

### Good to know
- Nothing changes in the web panel and nothing about existing phones: current endpoints and tokens work as before.
- No new package and no root helper.

---

## v6.3.1: Panel access fix and phone address (2026-11-18)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.3.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the Panel access page reloaded itself behind nginx
Three forms on **Accounts, Panel access** (the "Confirm it is you" box, the sign-in address list and the new Phones form) blocked their own page reload with an inline `onsubmit` attribute. The panel's Content-Security-Policy forbids inline scripts, so behind nginx the browser ignored that attribute and reloaded the page whenever you pressed a button. The change itself still went through, but the page reset, so the pairing square vanished and the result message of an address-list save was lost. The forms are now handled by the page's script, and a new test fails if any page ever gets an inline event handler again.

### New: Phone address (Phones)
If the address you use in your browser is not one the phone can reach (an SSH tunnel to `localhost`, for example), type the address the phone should use in **Phone address** (such as `192.168.1.5:8443` or `panel.example.com`) before pressing **Add phone**. The square then carries that address instead of the browser's.

### New: no useless squares over plain http
The phone app only talks over https and checks the certificate, so a square made from a page opened over plain `http://` (for example the panel's internal port 8000 through a tunnel) can never work. The panel now says so and asks you to open the `https://` address or type the Phone address.

### Good to know
- No new package and no root helper.

---

## v6.3.0: Phone pairing (2026-11-17)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.3.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Nothing changes until you pair a phone. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: pair phones with the panel (Accounts, Panel access, Phones)
This is the groundwork for the Admin Panel mobile app. It adds safe, separate phone access without ever putting your password on a phone.
- **Pair with a square.** Type your password and a current code, name the phone and press **Add phone**. The panel shows a QR code (and a typed code) that works **once** and expires after 10 minutes. The square carries the panel's address and its certificate fingerprint, so the app can check it is talking to your server and not an impostor.
- **A token, not a password.** The phone receives a long random token. The panel stores only a hash of it (`phones.json`, mode 600), so a copy of the file cannot be used to sign in. Tokens are never written to the audit log.
- **Narrower than a browser.** A phone can read the dashboard, alerts, services, backups and updates, and do the everyday actions: restart or stop a service, start a backup, run updates, set or cancel the reboot schedule. It can **never** open the Terminal or File manager, change people, roles, passwords or two-step settings, edit the allow-list, power off, or pair more phones. Denied tries are logged as `role_denied`.
- **Look-only phones.** Tick *Look only* and the phone behaves as a viewer: it can see everything it is allowed to and change nothing.
- **Still bound by the person's role.** A phone belongs to the person who paired it. Demote them and their phones lose rights at once; remove them and their phones are deleted.
- **Control.** Each person can pair up to 5 phones and see and revoke their own; administrators see all. A revoked phone stops working immediately. A phone unused for 90 days expires by itself.
- **Same walls as the browser.** The sign-in address list applies to phones too, wrong pairing codes are rate limited per address, and the audit log records `phone_pair_started`, `phone_paired`, `phone_pair_failed`, `phone_revoked` and `phones_removed`.
- **One call for the app's home screen:** `GET /api/mobile/summary` returns the host, load, memory, disk, network, alert counts, backup state and whether a reboot is pending.

### Good to know
- The fingerprint shown is that of the certificate in `/etc/ssl/certs/adminpanel.crt`. If you replace the certificate, pair phones again.
- No new package and no root helper.

---

## v6.2.0: Sign-in address list (2026-11-17)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.2.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. The new list starts **off**, so nothing changes until you turn it on. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: sign-in address allow-list (Accounts, Panel access)
Limit the panel to chosen addresses or networks, for example only the school network or your VPN. Anyone else gets a plain `403` before they even see the sign-in page, so a stolen password (or a stolen session cookie) used from elsewhere is useless.
- **One address or network per line**, IPv4 or IPv6, for example `203.0.113.7`, `198.51.100.0/24`, `2001:db8::/32`. Up to 50 entries.
- **Covers everything**: pages, the API, the Terminal and live-log connections, in front of the login and the roles check.
- **It will not lock you out by mistake.** The panel refuses to save a list that does not include the address you are using right now (there is an **Add my address** button), and refuses an empty list.
- **This machine is always allowed.** Connections from `127.0.0.1` and `::1` (an SSH tunnel, or a person at the console) always pass, so the server's own administrator can never be shut out.
- **Recovery from the server:** `sudo adminpanel-setup ipallow show` prints the list, and `sudo adminpanel-setup ipallow off` switches it off at once (no restart needed).
- **Safe changes.** Saving needs your password and a current code, only administrators can see or change the list, and each change is written to the audit log as `ipallow_changed`. Blocked requests are logged as `ip_denied`, at most one line per address every five minutes so a scanner cannot fill the log.
- A damaged settings file never takes the panel down: it is treated as off.

### Good to know
- The address used is the real client address as nginx sees it. If you put another proxy or a load balancer in front of the panel, every request will look like it comes from that proxy, so list its address instead (or leave the list off).
- No new package and no root helper.

---

## v6.1.0: Audit log (2026-11-17)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.1.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Audit log (Accounts, then Audit log)
Every change made through the panel has always been written to `audit.log`, but the only way to read it was `tail` on the server. This page shows it in the browser:
- **Search and filter** by time (last hour, 24 hours, 7 days, 30 days, everything kept), by person, by event type, and by free text (an address, a path, a unit name).
- **Plain names** for the common events ("Sign-in failed", "Refused by role", "Role changed", "Person added"), with the raw event name always available. Failures and refusals are shown in red.
- **Older weeks.** The log is rotated weekly and twelve copies are kept. Tick **Include older weeks** to search them too (compressed copies are read automatically).
- **Download CSV** of exactly what the filters show (up to 50,000 rows). Cells that start with `=`, `+`, `-` or `@` are defused so a spreadsheet cannot run them as formulas.
- **Safe on big logs:** only the newest 12 MB of each file is read, at most 200,000 lines per search, and the page says when that limit was hit.

### Safety
- **Administrators only.** Operators and viewers cannot open the page or the export (the log holds everyone's addresses and what they changed).
- Read only: nothing on this page can edit or delete a log line. The file stays append-only, and a copy of each line still goes to the system journal.
- No new package and no root helper.

---

## v6.0.0: Roles (2026-11-17)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.0.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. **Every existing account stays an administrator**, so nothing changes until you give someone else a smaller role. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Major change: roles
Until now everyone who could sign in to the panel could do everything, including opening a shell. 6.0.0 adds three roles, set per person on **Accounts, Panel access**:

| Role | What it can do |
|---|---|
| **Administrator** | Everything, as before. |
| **Operator** | Runs the machine: services, storage, backups, updates, reboots, containers, certificates, logs, cron. Can look at every page but cannot change accounts, SSH keys or the SSH server, sudo, the firewall, blocked addresses, the network, kernel settings, alert channels, sign-in notices, other servers or the hosts file, and cannot use the Terminal or the File manager. |
| **Viewer** | Read only. Can open every page and change nothing. Can still browse a backup, run ping and DNS lookups and read web logs, because those only read. |

- **One gate for the whole panel.** The rule is checked in one place in front of every request, including the live log and Terminal connections. Anything not explicitly allowed for a role is refused with a plain sentence ("You have read-only access (viewer)…"), so a page that forgets to check cannot leak a permission. Refusals are written to the audit log as `role_denied`.
- **Takes effect at once.** The role is read on every request, so promoting, demoting or removing someone applies to their open sessions immediately.
- **Safe defaults.** Accounts made before 6.0.0, or with no role, stay administrators. A new person defaults to Viewer in the form. An unknown role value gets the least power, never the most.
- **No lock-out.** You cannot change your own role, and the panel refuses to demote or remove the last administrator who can sign in.
- **Self-service for everyone.** Every role can change its own password, redo its own two-step setup, make new recovery codes and sign out its own sessions on the Panel access page.
- The top bar shows `name (role)` for operators and viewers, and hides the Terminal and File manager links for them.
- New audit events: `role_denied`, `panel_role_changed`; `panel_admin_added` now records the role.

### Compatibility
- `adminpanel-setup user` still creates administrators; make someone an operator or viewer from the Panel access page.
- No new package and no root helper.

---

## v5.17.0: Panel access (2026-11-17)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.17.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Panel access (Accounts, then Panel access)
Until now the panel's own administrators could only be managed from the server with `adminpanel-setup`. This page does it in the browser:
- **Administrators**: every panel administrator, whether two-step verification is on, how many recovery codes are left and how many sessions are signed in.
- **Add an administrator**: a name and a password. The new person cannot sign in until you press **Set up**, scan the QR code with an authenticator app and type the first code. The page then shows their ten recovery codes once.
- **Reset two-step** for anyone who lost their phone: a new QR code and new recovery codes; the old ones stop working.
- **Remove** an administrator: they are signed out at once. You cannot remove yourself, and the panel refuses to remove the last administrator who can sign in.
- **Change my password**: your other sessions are signed out afterwards.
- **My recovery codes** and **My sessions**: make a new set of recovery codes, see where you are signed in, and sign out one session or all the others (these used to exist only as hidden API calls).

### Safety
- Every change needs your password and a current six-digit code. A code works once, and wrong tries share the existing sign-in lock-out (429 after five).
- Password rules are the same as the setup command: at least 8 characters and one symbol.
- Nothing secret is written to the audit log. New events: `panel_admin_added`, `panel_admin_removed`, `panel_password_changed`, `panel_2fa_started`, `panel_2fa_enrolled`, `panel_stepup_failed`.
- No root helper and no new package: this only edits the panel's own `users.json`.

---

## v5.16.1: Firewall message when ufw is missing, self-check fix (2026-11-16)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.16.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed
- **Firewall and Blocked addresses with ufw removed.** When the `ufw` program was not installed, these pages showed a raw Python error. They now say plainly: "The firewall program (ufw) is not installed. Install it with: sudo apt install ufw". Adding, removing and enabling rules, and blocking or unblocking an address, give the same message. A `ufw` command that takes too long now reports that instead of hanging.
- **False FAIL in the self-check.** `sudo adminpanel-selfcheck` could print "FAIL programs the panel needs are missing. Run: sudo apt install" with an empty list even though nothing was missing. It now reports the programs as installed, and names only real missing ones.
- The fail2ban helper also says "fail2ban is not installed" if the program disappears between two calls.

### Notes
- No new package is needed. `ufw` and `fail2ban` stay in Depends, so a normal install always has them; this only matters if someone removes them later.

---

## v5.16.0: Backup and inode alerts (2026-11-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.16.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Backup alerts.** The Alerts page, the top-bar count and every channel you have set up (email, Telegram, WhatsApp) now cover backups, as long as backups are switched on:
  - **The last backup failed** (critical), with the reason and how long ago.
  - **No backup for too long** (warning): the last good backup is older than the schedule allows (36 hours for daily, 8 days for weekly).
  - **Backups are on but none has run** (warning), after the schedule has had time to run once.
  Nothing is said while a backup is running or while backups are switched off. The alert clears by itself after the next good backup.
- **Out of file slots (inodes).** A disk can stop accepting new files while it still has free space, when it holds millions of tiny files. The Alerts page now warns at 90% of inodes used and goes critical at 97%, with a hint about where to look. Filesystems that do not report inodes (such as Btrfs) are skipped.

### Notes
- No new package is needed.
- The backup report is read through a new, cheap command of the existing backup helper (`brief`), which does not connect a share or list the copies, and is kept for two minutes because the Alerts list is requested often. If the helper cannot be reached the last good reading is used.

### Security note
- One command was added to the existing sudo rule for `adminpanel-backup`: `brief`, which takes no arguments and only reads the schedule and the last result. No new helper was added.

---

## v5.15.0: Sign-in notices (2026-11-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.15.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Sign-in notices.** A new section on the *Alerts* page. When switched on, the panel sends a message on every channel you have turned on (email, Telegram, WhatsApp) when:
  - someone signs in to an account from an address that account has not used before,
  - a recovery code is used to sign in,
  - sign-in is locked after too many wrong attempts (optional).
  You can choose **new addresses only** (the default) or **every sign-in**. There is a **Send test message** button and a **Forget my known addresses** button.
- The message says who, from which address, when, with which browser, and why you are being told, and what to do if it was not you.

### Notes
- The panel learns an account's addresses on every successful sign-in, even while the notices are off, so switching them on does not make your ordinary sign-in look new. The first address an account ever uses is learned without a message. Up to 50 addresses are remembered per account.
- Messages are sent from a background thread, so a slow mail server or a Telegram outage never delays or blocks a sign-in. A failed notice is recorded once in the audit log (`signin_notice_failed`).
- At most one lock-out message is sent per account and address every ten minutes, so someone attacking the panel cannot flood you.
- No new package is needed. It uses the email, Telegram and WhatsApp settings from the Alerts page.

### Security note
- Nothing sent contains a password, code or token. The browser text is stripped of control characters and shortened before it goes into a message. No root helper or sudo rule was added. Changing the settings, the test and clearing the known addresses are written to the audit log.

---

## v5.14.0: Scheduled reboot (2026-11-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.14.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Scheduled reboot.** A new **Scheduled reboot** tab in the Software updates group. Choose a date and time (or use *In 1 hour* or *Tonight or tomorrow at 03:00*), confirm, and the reboot is booked. The page shows the booked time and how long is left, lets you change the time or cancel it, and says when a reboot is waiting for installed updates. Users who are logged in are warned by the system. The system itself keeps the booking, so it still happens if the panel is restarted.
- The time is worked out in your browser's time zone and rounded up to the next whole minute. It must be between two minutes and thirty days from now.

### Notes
- A booked reboot does not check whether a software update is running when the time comes. Avoid booking it at the time your automatic updates run.
- **Packages:** the programs needed are installed with the package. `systemd-sysv` (which provides `shutdown`) is added to Depends, and the self-check now looks for `shutdown`.

### Security note
- New root helper `adminpanel-schedule` with `status`, `set MINUTES`, `cancel` and `check`. It can only book a **reboot** (never a power-off), only between 2 minutes and 30 days ahead, and the message users see is fixed in the code. It will not replace or cancel a shutdown that is a power-off or something else, and it never reboots right now (the Overview page keeps its own stricter path with the machine name typed). The sudo rule uses a single trailing `*`. Every booking and cancellation, including a refused one, is recorded in the audit log.

---

## v5.13.0: Storage fixes (2026-11-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.13.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed (storage)
- **A stuck disk could freeze the panel.** Asking a filesystem for its size can wait forever when the disk behind it has disappeared (a lost iSCSI disk, for example). The Storage page, the Alerts page and the alert checker all asked, so one stuck mount could tie up every request. Each question now gets five seconds. A mount that does not answer is shown as **Not answering**, raises a critical alert, and is left alone for a minute before the next try.
- **Network shares were missing from the Filesystems table.** Mounted NFS and SMB shares now show with their size and usage, marked *(network share)*.
- **The same disk was listed several times** when it is mounted in more than one place (bind mounts, Btrfs subvolumes). It now has one row with *also mounted at ...* under it, and the Alerts page reports it once.
- **Disk usage silently left folders out** when the measurement ran out of time: the folders it had not reached simply were not listed. They are now listed and marked *(not measured)*, and the notice says how many.
- **Disk usage could not look inside a folder on another filesystem** (for example /home when it is a separate disk). Those entries are now links.
- **Disk and share actions that timed out were not written to the audit log**, although the change may have partly happened. They are now recorded as failed, with a message to check the device state before retrying.
- **Swap on Btrfs, ZFS, tmpfs, overlay or a network share** failed with a confusing error. The Swap page now says why a swap file cannot go there and disables the button; where a filesystem makes a sparse file that cannot be used as swap, the file is written out in full and tried again.
- **Disk health**: several requests arriving while a reading was in progress each started their own slow reading; they now share one. A failing background reading is recorded once in the audit log (`disk_health_failed`) instead of being ignored.
- The Storage page now shows the error when it cannot load, instead of staying empty. A damaged answer from the disk helper gives a clear message instead of a crash.

### Notes
- No new package is needed, and no new root helper or sudo rule was added.
- Not covered by this audit: the partition, LVM, RAID, LUKS and iSCSI operations inside the large `adminpanel-disk` helper. Those need a real test disk.

---

## v5.12.0: Telegram and WhatsApp alerts (2026-11-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.12.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Telegram alerts.** The *Alerts* page has a new **Telegram** section. Create a bot with @BotFather, paste its token, send the bot a message, press **Find my chat ID**, pick your chat and save. A **Send test message** button checks the whole path.
- **WhatsApp alerts.** A new **WhatsApp** section uses Meta's WhatsApp Business Cloud API (access token, phone number ID and the number to send to, with country code). A free-text message is delivered only to someone who has written to your business number in the last 24 hours; for anything else, enter the name of an approved message template with one variable and the alert text is put into it. The test button reports the 24-hour case in plain words.
- The messages are the same ones email already sends: new problems, and a note when they clear. Email, Telegram and WhatsApp can be on together. **Each channel keeps its own record**, so if one is down the others are not repeated; the failed one is retried at the next check (every two minutes).

### Notes
- No new package is needed. The panel calls `api.telegram.org` and `graph.facebook.com` over HTTPS itself, using Python's standard library, so nothing is added to Depends, Recommends or Suggests, and the machine needs outgoing HTTPS to those two addresses.
- The failure line in the audit log is now named `alert_notify_failed` (it was `alert_email_failed`) because it covers all three channels.

### Security note
- The Telegram token and the WhatsApp access token are saved in their own files in the data folder (mode 600, readable only by the panel account), are never sent back to the browser, and are never written to the audit log or to error messages (they are removed from anything the services answer). Settings are checked against strict patterns before saving. No root helper or sudo rule was added. Saving, tests and chat lookups are recorded in the audit log without the tokens.
- Anyone who can read the panel's data folder can read the tokens, as with the email password. Use a bot that is only for this purpose.

---

## v5.11.0: Docker networks (2026-11-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.11.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Docker networks.** A new **Docker networks** tab in the Services group, beside Compose, Images and Volumes. It lists every network Docker has, with its driver, its address range (subnet and gateway) and the containers attached to it. Networks made by Compose show their project name. A network that no container uses has a **Remove…** button that asks for confirmation first.
- **Protected against mistakes.** The built-in networks (`bridge`, `host`, `none`) and any network that still has a container attached cannot be removed, and the button is not shown for them. Nothing is forced and nothing is pruned. If two networks share a name, the panel refuses to guess which one you mean.
- If Docker is not installed or its service is not running, the page says so instead of showing an error.

### Notes
- No new package is needed: Docker stays under `Suggests` as before, and the page simply reports that Docker is missing until you install `docker.io`.
- A network made by Docker Compose is created again by `docker compose up`, so removing an unused one is safe.

### Security note
- New root helper `adminpanel-dnetworks` with three commands: `list`, `remove NAME` and `check`. The name must match a strict pattern and be one that Docker itself lists exactly once; removal is a plain `docker network rm` by full network ID. It cannot create, connect, disconnect or prune anything, and cannot touch containers, images or volumes. The sudo rules use a single trailing `*` (required by sudo-rs). Every removal, including a refused one, is recorded in the audit log.

---

## v5.10.0: Block and unblock addresses (2026-11-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.10.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Block and unblock an address.** The *Blocked addresses* page (Firewall group) now has a **Blocked by you** section. Type an IP address (`203.0.113.5`) or a network (`203.0.113.0/24`, an IPv6 address or prefix also works) and press **Block**; every block you made is listed with an **Unblock** button. A block is a firewall (UFW) rule that refuses all traffic from that address, placed at the top of the rule list so that it wins over any allow rule. If the firewall is switched off the page says the blocks are saved but do nothing until it is turned on. The fail2ban part of the page is unchanged and now sits under its own heading.
- **Protected against mistakes.** The panel refuses to block the address you are using right now (also when it is inside a network you typed), any address of this machine, loopback and multicast addresses, and networks larger than IPv4 `/8` or IPv6 `/16`. It will not add the same block twice, and **Unblock** removes only the blocks this page made (their rules carry the comment `adminpanel block`), so your other firewall rules cannot be removed from here.

### Security note
- The existing root helper `adminpanel-ufw` gained three commands: `blocks`, `block ADDRESS` and `unblock ADDRESS`. The address is parsed with Python's `ipaddress` module and rewritten in canonical form before it reaches `ufw`, so nothing else can be passed through. Up to 200 blocks are allowed. The sudo rules still use a single trailing `*` per command. Every block and unblock, including a refused one, is recorded in the audit log.
- A UFW rule does not cover ports that Docker publishes to the world (Docker adds its own firewall rules ahead of UFW's). Blocking an address does not stop it from reaching such a container port.

---

## v5.9.0: Package installs what the panel needs (2026-11-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.9.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Changed
- **The package now installs the programs its pages need.** `apt install ./adminpanel_5.9.0_all.deb` also installs everything the panel calls, so no page fails with "not installed" on a fresh server. New required packages: `openssh-server`, `passwd`, `procps`, `kmod`, `apt`, `dpkg`, `tar`, `e2fsprogs`, `iputils-ping`, `iputils-tracepath`, `bind9-dnsutils` (or `dnsutils`), `cron`, `ufw`, `fail2ban`, `smartmontools` and `unattended-upgrades`. Programs for optional pages are **recommended** (`certbot`, `python3-certbot-nginx`, `cifs-utils`, `nfs-common`, `parted`, `lvm2`, `xfsprogs`, `mdadm`, `cryptsetup`, `open-iscsi`, `wireguard-tools`, `multipath-tools`, `targetcli-fb`, `dmidecode`), so `apt` installs them too unless you use `--no-install-recommends`. Large or invasive extras are only **suggested**: `docker.io` with `docker-compose-v2`, `mariadb-client`, `postgresql-client`, `squid` and `msmtp-mta`.
- **`adminpanel-selfcheck` checks for the programs the panel needs.** If any is missing it fails with the exact `sudo apt install ...` command, and it lists the optional ones that are not installed.

### Notes
- Installing `ufw`, `fail2ban` and `openssh-server` does not change your firewall rules: UFW stays off until you enable it, and `fail2ban` starts with the distribution's default settings (an SSH jail). Review them on the *Firewall* and *Fail2ban* pages.
- On upgrade, `apt` installs the new required packages from your normal package sources, so the server needs access to them.

---

## v5.8.0: SSH server tab (2026-11-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.8.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **SSH server** (a tab in the *Accounts* group, after *SSH keys*). The effective settings of the SSH server, read with `sshd -T`, for the options that matter most: root login, password sign-in, key sign-in, empty passwords, X11 and TCP forwarding, user environment, sign-in attempts, login grace time, idle checks and sessions per connection. Each row shows the current value (green when it matches the recommended one, amber when it differs), the value saved by the panel and the recommended value. The port and PAM are shown for information. **Set** writes the value to the panel's own file, `/etc/ssh/sshd_config.d/00-adminpanel.conf`, which is read before the other files in that folder, and **Forget** removes it.
- **Safe by design.** Every change is checked with `sshd -t`, the effective value is read back with `sshd -T`, and only then is the service reloaded (not restarted, so open sessions stay connected). If the check fails, if another line in `sshd_config` overrides the value, or if the reload fails, the old file is put back and the message says why. The panel refuses changes that could lock everyone out: passwords off while no account has an SSH key (or key sign-in is off), key sign-in off while passwords are off, and root login off when no ordinary account exists. *Forget* is refused if it would leave no sign-in method.

### Fixed
- `adminpanel-selfcheck` now also checks that the Kernel settings helper (added in 5.7.0) is installed with the right owner and permissions.

### Security note
- A new root helper, `adminpanel-sshd`, accepts only `list`, `set`, `forget` and `check`. It can read and write only the twelve listed keys with their own allowed words or ranges, and it changes nothing outside its one drop-in file (replaced atomically). The sudo rules use a single trailing `*` per command, which both classic sudo and sudo-rs accept. Every change is recorded in the audit log. The remote-management account (Servers page) does **not** get these rules.

---

## v5.7.1: Kernel settings page layout fix (2026-11-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.7.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed
- **Kernel settings page layout.** The table was wider than the window on normal screens, so the *Change* column (the Set and Forget buttons) was cut off and needed sideways scrolling. The setting names now wrap only when they have to, the description column gets more room, and the table fits a normal window.

---

## v5.7.0: Kernel settings tab (2026-11-15)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.7.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Kernel settings** (a tab in the *Hardware* group, after *Kernel*). A short list of 24 kernel (sysctl) settings that matter for security and for server tuning: IP forwarding, SYN cookies, reverse-path filtering, ICMP redirects, source routing, martian logging, `dmesg` and kernel-pointer restrictions, ASLR, `ptrace` scope, protected links, core dumps, open-file and inotify limits, connection backlog, memory map count and memory overcommit. Each row shows what the setting does, the value now (green when it matches the recommended value, amber when it differs), the value saved by the panel and the recommended value. **Set** applies a value at once and saves it in `/etc/sysctl.d/90-adminpanel.conf` so it survives a reboot; **Forget** removes the saved value. A setting the running kernel does not have is shown as not available.

### Security note
- A new root helper, `adminpanel-sysctl`, accepts only `list`, `set`, `forget` and `check`. It can read and write only the 24 listed keys, each with its own allowed values (a fixed set or a numeric range), so it cannot write anywhere else under `/proc/sys`. It changes nothing outside the file `/etc/sysctl.d/90-adminpanel.conf`, which it replaces atomically. The sudo rules use a single trailing `*` per command, which both classic sudo and sudo-rs accept. Every change is recorded in the audit log. The remote-management account (Servers page) does **not** get these rules.

---

## v5.6.0: Password aging tab (2026-11-14)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.6.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Password aging** (a tab in the *Accounts* group, between *SSH keys* and *Security check*). Shows, for every ordinary login account, when its password was last changed, the date it must be changed by (and how many days are left, in amber under 8 days and red when overdue), the warning period and the date the account expires. **Change rules** lets you set how many days a password may be used before it must be changed (or never), how many days before that the user is warned, and an optional date when the whole account stops working. The rules take effect the next time the user signs in. Useful on shared machines such as school or institution servers.

### Security note
- A new root helper, `adminpanel-aging`, accepts only `list`, `set` and `check`, with exact sudo rules. It never prints a password hash (only whether the password is locked). It touches ordinary login accounts only: user ids from 1000 up, never `root` and never system accounts. The values are checked before `chage` is called with fixed options: days must be numbers in range, and an expiry must be a future date (to lock an account now use the Users page), so this page cannot lock someone out by accident. Every change is recorded in the audit log. The remote-management account (Servers page) does **not** get these rules.

---

## v5.5.0: Volumes tab (2026-11-14)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.5.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Volumes** (a tab in the *Services* group, after *Images*). Lists the Docker volumes on this machine, which hold the data of containers such as a database's files, with their size and whether a container uses them. A volume that no container uses can be **removed**, but removing a volume deletes its data for good, so the page asks you to **type the volume's name** to confirm. A volume a container still uses cannot be removed here, and nothing is ever forced. Removals are recorded in the audit log.

### Security note
- Access to Docker is the same as root, so the new root helper, `adminpanel-volumes`, is narrow. It accepts only `list`, `remove` and `check`, with exact sudo rules. A volume is named by its Docker name, which must be one Docker itself lists. Removal is plain `docker volume rm`, never `--force`, so Docker itself refuses a volume a container still uses. It cannot prune, create volumes, read what is inside a volume, or touch containers or images. The panel also checks the typed name before it calls the helper. The remote-management account (Servers page) does **not** get these rules.

---

## v5.4.0: Network tools tab (2026-11-14)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.4.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Network tools** (a tab in the *Networking* group, after *Hosts file*). Checks connectivity from this machine: **Ping** a host, **DNS lookup** (A, AAAA, MX, NS, TXT, CNAME, SOA, or PTR for an IP address), **Port check** (does a TCP port answer: open, closed or filtered, with the time it took) and **Trace route**. They run on the server, so they can reach networks your own computer cannot. If a program is missing the page says which package to install (`iputils-ping`, `bind9-dnsutils`, `iputils-tracepath`); without `dig` the A and AAAA lookups still work.

### Security note
- These tools need no root rights and no new sudo rules: they run as the panel's own account. A host must be a plain host name or IP address (nothing that could be read as a command option), the commands are started without a shell, each run has a time limit, only one runs at a time, and every use is recorded in the audit log, because the panel can reach networks a browser cannot. Like the rest of the panel it is for signed-in administrators only.

---

## v5.3.1: Compose hardening (2026-11-14)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.3.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Security
- **Compose page hardened further.** The compose files of a project come from labels on its containers, and anyone who can create containers can set those labels. The helper already required the file and every folder above it to be owned by root or a docker-group member and not writable by others. It now also ignores a recorded file unless, after links are resolved, it is a regular `.yml` or `.yaml` file of at most 1 MB, and it opens the file without following links. Before this, a forged label naming a root-owned file such as `/etc/shadow` could make the *Compose file* view read it as root. The helper's other limits are unchanged: only projects Docker lists, a fixed set of verbs, no `down`, no volumes, no `exec`.
- **The page now shows who owns a compose file**, and the *Apply* confirmation warns when the owner is not root, because applying runs that file with root's rights and its owner can change what it does.

---

## v5.3.0: Backup restore (2026-11-14)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.3.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Restore from a backup, on the Backups page.** Until now the page could only list, check and delete copies and told you to restore on the console. Each copy now has a **Browse and restore** button. It shows what is inside the copy (search by part of a name), and you can restore everything or tick up to 50 files and folders.
- Restored files go into a **protected staging folder** on this machine (`/var/lib/adminpanel/restore/<copy>`, openable only by root). **Your live files are never overwritten.** A new *Restored folders* list shows each restore with its file count, size and path, and a Delete button. To put a file back you copy it from that folder on the console, for example `sudo cp -a /var/lib/adminpanel/restore/<folder>/etc/hostname /etc/hostname`, so you stay in control of what replaces what.
- Works for copies on this machine, on a network share and on another disk.

### Security note
- The Backups helper, `adminpanel-backup`, gained four commands: `contents`, `restore`, `restores` and `restore-delete` (exact sudo rules). A copy is named by its file name and must be one the helper lists. Extraction uses Python's standard `data` filter, which refuses names that leave the folder (`../`), links that point outside it, devices and other special files, and removes set-uid bits and world-writable permissions; anything refused is skipped and counted. The helper checks free space first, allows at most 3 restored folders at a time, and only ever writes inside its own staging folder. Restores and deletions of restored folders are recorded in the audit log. The remote-management account (Servers page) does **not** get these rules.

---

## v5.2.0: Images tab (2026-11-14)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.2.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Images** (a tab in the *Services* group, after *Compose*). Lists the Docker images on this machine with their size, age and whether a container uses them. Old images pile up and use a lot of disk space, so you can **Remove** an image that no container uses, or **Prune dangling images** (untagged leftovers, usually from updates) in one step; the page shows how much space was freed. An image a container still uses cannot be removed here, and nothing is ever forced.

### Security note
- Access to Docker is the same as root, so the new root helper, `adminpanel-images`, is narrow. It accepts only `list`, `remove`, `prune` and `check`, with exact sudo rules. An image is named by its 64-letter id, which must be one Docker itself lists. Removal never uses `--force`, so Docker itself refuses an image a container still uses, and `prune` removes only dangling images, never tagged images, containers or volumes. Removals and prunes are recorded in the audit log. The remote-management account (Servers page) does **not** get these rules.

---

## v5.1.0: Databases tab (2026-11-14)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.1.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Databases** (a tab in the *Services* group, after *Compose*). A read-only overview of the database servers on this machine, MariaDB/MySQL and PostgreSQL. For each one it shows whether it is installed and running, the version, how long it has been up, how many connections are open and the size of every database (and the number of tables for MariaDB/MySQL). If a server is installed but not answering the page says so and points to the Services page. Nothing can be changed from this page.

### Security note
- A new root helper, `adminpanel-databases`, takes **no input** from the caller: it accepts only `list` and `check` and runs a few fixed queries (version, uptime, connection count, database sizes). It never reads table contents, user accounts or passwords, and never changes anything. MariaDB is reached as root through its local socket and PostgreSQL as the `postgres` user, both without reading any saved credentials. The remote-management account (Servers page) does **not** get these rules.

---

## v5.0.0: Compose tab (2026-11-13)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.0.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Compose** (a tab in the *Services* group, next to *Containers*). Manages Docker Compose projects, the stacks of containers that belong together. Each project shows its services (container, image, state, ports) and has buttons to **Start**, **Stop**, **Restart**, **Pull images** (download newer images) and **Apply (up -d)**, which recreates only the containers whose image or settings changed. It can also show the project's log and its compose file, with the values of keys that look like passwords, secrets or tokens hidden. The output of each action is shown on the page. If Docker or the Compose plugin is missing the page says so and which package to install.
- Only projects Docker already knows about are listed (a project appears after it has been started once with `docker compose` on the command line). Creating and removing projects stays on the command line on purpose.

### Security note
- Access to Docker is the same as root, so the new root helper, `adminpanel-compose`, is deliberately narrow. It accepts only `list`, `start`, `stop`, `restart`, `pull`, `up`, `logs`, `file` and `check`, with exact sudo rules. A project is named by its Compose project name, which must be one Docker itself lists, and the helper uses the compose files Docker recorded for it. It cannot create a project, run `down`, remove volumes or images, or run a command inside a container. Every action is recorded in the audit log. The remote-management account (Servers page) does **not** get these rules.

---

## v4.9.0: Hosts file tab (2026-11-13)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_4.9.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Hosts file** (a tab in the *Networking* group, after *Proxy*). Shows the lines of `/etc/hosts` and lets you add and remove name-to-address entries. The machine checks this file before DNS, so it is handy for pointing a name at a test server, or for blocking a name by sending it to `0.0.0.0`. Entries added here live in one marked block of the file; the system's own lines are shown but never changed. The page refuses a name that is already defined elsewhere in the file and the reserved `localhost` names. The first change saves the original as `/etc/hosts.adminpanel-backup`.

### Security note
- A new root helper, `adminpanel-hosts`, accepts only `list`, `add`, `remove` and `check`, with exact sudo rules. The address is validated as an IP address and the name against a strict host-name pattern; nothing else is accepted. It edits only its own block, writes the file atomically and takes a lock. Every change is recorded in the audit log. The remote-management account (Servers page) does **not** get these rules.

---

## v4.8.0: Web logs tab (2026-11-13)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_4.8.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Web logs** (a tab in the *Services* group, next to *Websites*). Shows the end of the nginx log files (access, error and rotated `.log.1` files) with a choice of 50, 100, 300 or 1000 lines and an optional "only lines containing" filter. **Summarise** reads the last 5000 requests of an access log and shows how many were answered with 2xx, 3xx, 4xx and 5xx, the busiest addresses and the most requested paths. Access logs contain visitors' addresses, so the page says to treat them as private. If nginx has no logs the page says so.

### Security note
- A new root helper, `adminpanel-weblogs`, only reads. It accepts `list`, `tail`, `summary` and `check`, with exact sudo rules, and only opens regular files from its own listing in `/var/log/nginx` (no links, no directories, no paths). The filter is sent on standard input and matched as plain text. The remote-management account (Servers page) does **not** get these rules.

---

## v4.7.0: Certificate renewal tab (2026-11-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_4.7.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Certificate renewal** (a tab on the *Certificates* page, next to *Certificates*). Lists the Let's Encrypt certificates certbot manages (name, the domains, expiry and days left), says whether the renewal timer is on, and has two buttons: **Test renewal (dry run)**, which changes nothing and shows whether renewal would work, and **Renew now**, which renews only the certificates certbot considers due (within 30 days of expiry), so pressing it early is harmless. The output of certbot is shown on the page. After a renewal, reload nginx on the Websites page. If certbot is not installed the page says so and how to install it.

### Security note
- A new root helper, `adminpanel-certbot`, accepts only `status`, `test`, `renew` and `check`, with exact sudo rules, and runs fixed certbot command lines: no domain, path or option from the caller reaches certbot. It never reads a private key. The remote-management account (Servers page) does **not** get these rules.

---

## v4.6.0: Websites tab (2026-11-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_4.6.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Websites** (a tab beside *Services*, *Cron jobs*, *Containers* and *Startup*). Lists every site nginx is set up to serve, read from `/etc/nginx/sites-enabled` and `/etc/nginx/conf.d`: the names, the ports it listens on (with an HTTPS tag), what it serves (a folder, another program it passes requests to, PHP or a redirect), its certificate file and which file it comes from. **Test configuration** runs nginx's own check and **Reload nginx** applies a change. The reload is refused when the test fails, so a mistake in a site file cannot take the web server, and this panel, down.

### Security note
- A new root helper, `adminpanel-nginx`, accepts only `list`, `test`, `reload` and `check`, with exact sudo rules. It reads site files and never edits one, and never reloads without a passing `nginx -t`. The panel's own site appears in the list like any other. The remote-management account (Servers page) does **not** get these rules.

---

## v4.5.0: Log cleanup tab (2026-11-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_4.5.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Log cleanup** (a tab on the *Logs* page, next to *Journal*). Shows how much disk the system journal and the rest of `/var/log` use, how much disk is free, and the 15 biggest log files with their last-changed time. You can **trim the journal** to keep at most 100 MB, 500 MB, 1 GB or 2 GB, or only the last 7, 14, 30 or 90 days (it asks first). Full logs are a common reason a small server runs out of disk.

### Security note
- A new root helper, `adminpanel-logclean`, accepts only `status`, `vacuum-size MB` (50 to 102400) and `vacuum-time DAYS` (1 to 3650), with exact sudo rules, and runs journalctl's own vacuum with that number. It reads only file names, sizes and times, never contents, skips links, and never deletes a plain log file. The remote-management account (Servers page) does **not** get these rules.

---

## v4.4.0: SSH keys tab (2026-11-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_4.4.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **SSH keys** (a tab in the *Accounts* group). Pick an account, see the public keys that let it sign in over SSH (type, SHA256 fingerprint, comment), **add** a key by pasting its public half, or **remove** one. This is the step before turning off SSH password sign-in, which the Security check recommends; its *SSH password sign-in* line now links here.

### Security note
- A new root helper, `adminpanel-sshkeys`, works on `~/.ssh/authorized_keys` **as that user**: it drops to the account's own user and group id first, so a link planted in the home folder cannot reach anything the user could not already reach (tested against a linked `.ssh` folder, a linked `authorized_keys` and a linked home folder). It accepts only accounts with a user id of 1000 or more and a real login shell, only plain one-line public keys of a known type with a valid key body (so no `command=` or other options can be added), and removes a key only by its fingerprint. Keys with options that are already in a file are never shown or changed. The remote-management account (Servers page) does **not** get these rules.

---

## v4.3.0: Security check tab (2026-11-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_4.3.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Security check** (a tab beside *Users*, *Login history*, *Groups* and *Sudo activity*). Runs nine common safety checks and lists each as **OK**, **Warning** or **Fix**, with a sentence on what is wrong and a link to the page where you can fix it: SSH sign-in as root, SSH password sign-in, the firewall, automatic security updates, a pending restart, fail2ban, accounts with an empty password, other accounts with root power, and clock synchronisation. Problems are listed first, and **Check again** reruns it.

### Security note
- Read only. A new root helper, `adminpanel-audit`, takes no input, changes nothing and returns only a yes or no and a sentence for each check; it never returns a password hash or file contents. It needs root only to read the SSH server settings and the password file. The remote-management account (Servers page) does **not** get this rule.

---

## v4.2.0: Swap tab (2026-11-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_4.2.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Swap** (a tab beside *Storage*, *Disk usage* and *Network shares*). Shows memory, swap total and free, free disk space and the swap that is active. Small cloud machines often have no swap, and then run out of memory and start killing programs. You can **create a swap file** of a chosen size (it is turned on at once and added to `/etc/fstab` so it returns after a restart), **remove** it (asks first), and set **swappiness**, which is saved for the next boot too. The page offers only sizes that leave at least 1 GB of the disk free.

### Security note
- A new root helper, `adminpanel-swap`, touches only one file, `/swapfile`, and accepts only a size in megabytes (128 to 65536), a swappiness number (0 to 100), `status` and `remove`, with exact sudo rules. No path, device or command line from the caller reaches a program. It refuses to replace an existing file, refuses a size that would leave less than 1 GB free, and cleans up if any step fails. `/etc/fstab` is rewritten atomically. The remote-management account (Servers page) does **not** get these rules.

---

## v4.1.0: Automatic updates tab (2026-11-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_4.1.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Automatic updates** (a tab beside *Updates* and *Packages*). Shows whether the machine installs security updates by itself, with a **Turn on / Turn off** button (turning off asks first), the state of the daily timer, and the end of the last run's log. If the `unattended-upgrades` package is not installed, the page says so and points to the Packages page. Automatic updates never restart the machine; the Overview page still tells you when a restart is needed.

### Security note
- A new root helper, `adminpanel-autoupd`, accepts only `status`, `set on` and `set off`, with exact sudo rules. It writes one file, `/etc/apt/apt.conf.d/20auto-upgrades`, with fixed content (nothing from the caller goes into it), replacing it atomically. The remote-management account (Servers page) does **not** get these rules.

---

## v4.0.0: Startup tab (2026-11-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_4.0.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Startup** (a tab beside *Services*, *Cron jobs* and *Containers*). Shows how long the last boot took (total, kernel, initrd and services), the 30 services that were slowest to start with a bar for each, and any services that have **failed**. Use it to find out why a machine is slow to boot or which service did not come up.

### Security note
- Read only, and no new root helper or sudo rule: `systemd-analyze` and `systemctl --failed` are readable by any account. Unit names and descriptions are checked and drawn as plain text.

---

## v3.9.0: Listening ports tab (2026-11-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_3.9.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Listening ports** (a tab beside *Firewall* and *Blocked addresses*). Lists every TCP and UDP port that is waiting for connections, the program that owns it, and whether it is reachable from the **network** or from **this machine only**. A checkbox narrows the list to network-reachable ports, which is the quick way to see what the machine exposes. It is read only: to close a port, stop its service or add a firewall rule.

### Security note
- A new root helper, `adminpanel-ports`, only runs `ss` to list sockets (root is needed to see which program owns each one). It takes no address, port or name from anyone and changes nothing. The remote-management account (Servers page) does **not** get this rule.

---

## v3.8.0: Blocked addresses tab (2026-11-12)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_3.8.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Blocked addresses** (a tab beside *Firewall*). Shows the fail2ban jails on the machine, how many failures and blocks each has seen, its settings (failures allowed, time window, block length) and the addresses it is blocking right now. **Lift** removes one block, which helps if you locked yourself out with wrong passwords. If fail2ban is not installed, or its service is stopped, the page says so and what to do (install `fail2ban` on the Packages page, or start the `fail2ban` service).

### Security note
- A new root helper, `adminpanel-f2b`, allows only `list` and `unban`, with exact sudo rules. It cannot block an address, change a jail or edit any fail2ban setting. The jail must be one fail2ban itself lists and the address must be a valid IPv4 or IPv6 address.
- Lifting a block is written to the audit log. The remote-management account (Servers page) does **not** get these rules.

---

## v3.7.0: Containers tab (2026-11-11)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_3.7.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Containers** (a tab beside *Services* and *Cron jobs*). Lists the Docker containers on the machine with their image, state, status and ports. You can **start, stop and restart** a container (stop and restart ask first) and read the **last 300 lines of its log**. If Docker is not installed, or its service is stopped, the page says so and what to do (install `docker.io` on the Packages page, or start the `docker` service).

### Security note
- Access to Docker is the same as root, so a new root helper, `adminpanel-docker`, allows only `list`, `start`, `stop`, `restart` and `logs`, with exact sudo rules. It cannot run, create, remove or copy into a container, or run commands inside one: that stays on the command line on purpose.
- A container is named by its full 64-letter id, and the helper only acts on an id that Docker itself lists. Names, images and logs are shown as plain text (control and colour codes removed).
- The remote-management account (Servers page) does **not** get these rules.

---

## v3.6.0: NFS shares (2026-11-11)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_3.6.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **NFS shares** on the *Network shares* page, next to SMB. Pick the type, enter the server and the export folder on it (for example `/srv/backups`) and choose NFS 4.2, 4.1, 4.0 or 3. Test, Connect, Disconnect and Remove work the same way, and a share is again either for **Backups** (root only) or for the **File manager** (read only for everyone).
- Backups can store copies on an NFS share exactly like an SMB one, with the same safety: nothing is written unless the share is really mounted.
- The package now also recommends `nfs-common` (needed for NFS). If it is missing the page says so and links to the Packages page.

### Notes
- NFS has no password in this panel. The server decides who may mount an export, usually by this machine's address, so allow this machine in the server's exports. If the server squashes root, writing a backup may be refused; use `no_root_squash` on the backup export.
- No new root helper and no new sudo rules: the existing `adminpanel-share` helper checks the export path again as root (a full path with no `..`, no trailing `/` and only letters, digits and `. _ - /`), so nothing can add a mount option.

---

## v3.5.0: Backups to any mounted disk (2026-11-11)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_3.5.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Backups can be stored on any disk mounted under `/mnt`**, including an iSCSI disk. Connect the iSCSI target, then format and mount the disk on the *Storage* page as before (it appears under `/mnt/NAME`); it is then listed in the new *Store copies on* choice on the Backups page, with its file system and free space.
- Only a whole disk with a file system that keeps Unix permissions (ext2/3/4, XFS, Btrfs, F2fs) is offered, so copies stay readable by root only. Bind mounts, network shares and FAT/NTFS disks are not offered.
- A backup only writes when the disk really is mounted. If the disk is missing (for example the iSCSI session is down after a reboot), the backup fails with a clear message instead of filling this machine's own disk, and the Backups page says to mount it on the Storage page.

### Notes
- iSCSI itself (discovery, login, reconnect, start-up login) was already on the Storage page; this release connects it to Backups.
- No new root helper and no new sudo rules: the existing backup helper reads `/proc/self/mountinfo` and re-checks the choice as root.

---

## v3.4.0: Network shares tab (2026-11-11)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_3.4.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Network shares** (a tab beside *Storage*). Connect Windows (SMB) file shares, such as a NAS or another computer's shared folder: add a share with its server, share name, user and password, then **Test**, **Connect**, **Disconnect** or **Remove** it. Shares are mounted under `/mnt/adminpanel/NAME`.
- Each share is used either for **Backups** (only root can see inside it) or for the **File manager** (everyone with an account can read it, nobody can change it from here). It cannot be both, because a world-readable mount would let any local user read the backup copies.
- **Backups can now be stored on a network share.** A new *Store copies on* choice on the Backups page lists the shares set up for backups. The share is connected automatically when a backup starts, copies are kept and pruned the same way as before, and the page shows free space on the share and the right restore path.
- Safety: a backup never writes unless the share is really mounted, so a missing mount cannot fill this machine's own disk. A share that is the backup destination cannot be removed until you pick another destination.
- The package now recommends `cifs-utils` (needed for SMB). If it is missing, the page says so and links to the Packages page.

### Security note
- A new root helper, `adminpanel-share`, with seven exact sudo rules (`list`, `add`, `check`, and `mount`, `unmount`, `test`, `remove` with a name). It checks every value again as root: names, server (a host name or IPv4 address), share, user and domain are matched against strict patterns, so nothing can add mount options.
- Passwords are sent on standard input (never on a command line), kept in a root-only file per share, and never sent back to the browser. Shares are mounted `nosuid,nodev,noexec`; File manager shares are also read-only.
- The remote-management account (Servers page) does **not** get these rules.

---

## v3.3.1: Terminal remembers last username (2026-11-11)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_3.3.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed
- **Terminal: the "Log in as" box no longer starts with a fixed name.** It used to be pre-filled with one built-in user name on every machine. It now starts with the account you connected with last time in this browser, and is empty (with a "username" hint) on a first visit. Pressing Enter in the box connects.

---

## v3.3.0: Disk usage tab (2026-11-11)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_3.3.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Disk usage** (a tab beside *Storage*). Shows what is taking the space inside any folder: each item directly inside it with its size, a share bar and file count, biggest first. Click a folder to look inside it; breadcrumbs and an *Up* button move around, and the header shows how full the filesystem is.
- Sizes are the disk space actually used, hard-linked files are counted once, and only the filesystem the folder is on is counted (other mounted filesystems are marked, not added in).
- Very large folders stop after about 25 seconds and say the sizes are a lower bound, so the page never hangs.

### Security note
- A new read-only root helper, `adminpanel-du`, with two exact sudo rules (`scan *` and `check`), because ordinary accounts cannot read most system folders. It reads **metadata only**: it never opens a file and never follows a symlink. It refuses a path that is relative or goes through a symlink, and only lists a folder's items; nothing is changed, deleted or downloaded.
- The remote-management account (Servers page) does **not** get these rules.

---

## v3.2.0: Packages page (2026-11-11)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_3.2.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Packages** (a tab beside *Updates*). Search for software, install it, and remove installed packages, with a filter over everything already installed.
- **Look before you change.** Before an install or a removal the page shows apt's own dry run: what will be installed or upgraded, what will be removed, and the disk space involved. Nothing happens until you confirm.
- Changes run in the same background job as updates (they survive a panel restart), with the same live log. Only one job runs at a time. Every change is written to the audit log with the package name.

### Safety
- `adminpanel-apt` (the existing root helper) gains `install NAME` and `remove NAME`. The name is checked again as root: lower-case letters, digits and `+ . -` only, and it must be a real installable package.
- **Removal is refused** if apt's dry run shows it would take out anything the machine needs: the panel itself, `sudo`, SSH, nginx, systemd, apt, dpkg, the C library, Python, networking, boot loader or kernel packages, and any essential or required package. The check is on everything the removal would take with it, not just the name you asked for.
- **An install is refused** if it would remove other packages.
- Packages the system needs show as *Needed by the system* and have no Remove button.
- The sudo rule allows `install *` and `remove *` for this one helper only; the helper rejects anything else. The remote-management account does **not** get these rules.

---

## v3.1.0: Sudo activity tab (2026-11-10)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_3.1.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Sudo activity** (a tab under *Accounts*, beside *Login history*). Shows who used `sudo` in the last 24 hours, 7 days or 30 days, what they ran, in which directory, and as which user. A summary by person shows how many commands each ran and how many were refused.
- Refusals are marked: *Not allowed* (the user may not use sudo, or not that command) and *Wrong password* with the number of attempts.
- A filter box for the recent list.
- The panel's own use of `sudo` (its fixed root helpers, many times a day) is hidden by default, with a count of how many were hidden; a checkbox shows them.

### Notes
- Read only, from the system journal, which the panel already reads for logs and failed logins. No new root helper and no sudo rule.
- Commands are shown exactly as sudo logged them, as plain text.

---

## v3.0.0: Kernel tab (2026-11-10)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_3.0.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Kernel** (a tab beside *Hardware*). Shows the running kernel, whether it is *tainted* (with each reason in words, such as an out-of-tree or proprietary module), and every loaded module with its size and what uses it, with a filter box.
- **Security settings.** A short table of kernel settings that matter on a server (address-space randomisation, kernel pointer and log restrictions, symlink and hard-link protection, SYN cookies, reverse-path filtering, redirects and others), each marked *As recommended*, *Different* (with the suggested value) or *Info* where the right value depends on the machine's job, such as IP forwarding.

### Notes
- Read only, with no new root helper and no sudo rule: everything comes from `/proc`, which any account can read. Nothing here changes a setting.
- A setting marked *Different* is a prompt to check, not proof of a problem.

---

## v2.9.0: Restart status (2026-11-10)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.9.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Restart status** on the *Software updates* page. It says whether a reboot is needed, how long it has been waiting, which packages asked for it, the running kernel compared with the newest one installed, and how long the machine has been up.
- **Alerts.** A reboot that has been waiting for 7 days or more raises a warning, because the updates are not fully in effect until the machine restarts.

### Notes
- Read only, and no new root helper or sudo rule: everything comes from files any account can read (`/run/reboot-required`, `/run/reboot-required.pkgs`, `/boot`).
- Only kernels of the same flavour as the running one (for example `-generic` or `-aws`) are compared.

---

## v2.8.0: Certificates page (2026-11-10)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.8.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Certificates** (new sidebar entry). A read-only list of the TLS certificates this machine serves: the panel's own, Let's Encrypt, and any that nginx points to. Each shows its names, who issued it (or *Self-signed*), when it expires, how many days are left, and where the file is.
- **Alerts.** A certificate that expires within 21 days raises a warning, within 7 days (or already expired) a critical alert, on the Alerts page and by email if you set that up. The reading is refreshed about once an hour; *Check again* reads it now.
- This page changes nothing and does not renew certificates.

### Security note
- A new read-only root helper, `adminpanel-certs`, with two exact sudo rules (`report` and `check`). It finds the certificate files itself and takes no path from the caller. It only uses the first certificate block of a file and never reads or outputs a private key, and it only follows paths that end up inside `/etc/letsencrypt`, `/etc/ssl`, `/etc/nginx` or `/etc/pki`.
- The remote-management account (Servers page) does **not** get these rules.

---

## v2.7.0: Date & time page (2026-11-10)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.7.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Date & time** (new sidebar entry). Shows the live clock in the machine's time zone, whether network time (NTP) is on and synchronised, and the hostname.
- **Change the time zone** from the list the system knows (with a filter box), **turn network time on or off**, and **change the hostname**. Every change is written to the audit log.
- The time itself cannot be typed in: with network time on the machine keeps it right, and a hand-set clock is a common cause of certificate and login problems.
- Changing the hostname also updates the machine's own `127.0.1.1` line in `/etc/hosts`, so `sudo` does not start complaining that it cannot resolve the new name.

### Security note
- A new root helper, `adminpanel-time`, with exact sudo rules (`timezone *`, `ntp on`, `ntp off`, `hostname *`, `check`). The helper checks every value itself as root: a time zone must be one that `timedatectl` lists, a hostname must be a valid name, and nothing goes through a shell.
- The remote-management account (Servers page) does **not** get these rules.

---

## v2.6.0: Cron jobs view under Services (2026-11-10)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.6.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Cron jobs** (*Services* → *Cron jobs*). A read-only list of everything scheduled through cron: `/etc/crontab`, the files in `/etc/cron.d`, and the personal crontab of every account. Each job shows its schedule in plain English (for example "At 03:17 on Monday and Friday"), the raw schedule, the next time it will run, who it runs as, the command and where it came from.
- A filter box, the daily/weekly/hourly/monthly scripts in `/etc/cron.*` (with a note if a script is not executable and so is skipped), and the anacron jobs that catch up after downtime.
- A warning when the cron service is not running.
- This page changes nothing. Systemd timers stay on the *Timers* tab of Services.

### Security note
- A new read-only root helper, `adminpanel-cron`, with two exact sudo rules (`list` and `check`). It takes no names from the caller: it lists the crontab directory itself, accepts only plain file names, refuses symlinks and other non-regular files, and caps how much it reads.
- The remote-management account (Servers page) does **not** get these rules.

---

## v2.5.1: Clearer remote connection errors (2026-11-10)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.5.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept.

### Improved
- **Clearer errors when a remote server can't be reached** (Servers → Remote services, remote reboot, logs). The panel used to say "Could not sign in to that server" for many different problems. It now says what happened: the server refused the panel's key, accepted the connection but didn't answer in time, refused the connection (SSH not running or wrong port), reset or closed the connection, or didn't answer at all (busy, starting up, or a firewall dropping it). Nothing about how the panel connects or what it is allowed to do has changed.

---

## v2.5.0: Disk health (2026-11-09)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.5.0_all.deb
sudo apt install smartmontools      # needed to read disk health; the package only recommends it
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Disk health** (*Storage* → *Health* tab). One row per physical disk with a Good, Warning, Failing, Asleep or Not available badge, the model, type (hard disk, SSD, NVMe), size, temperature, time powered on and, for NVMe, wear. The reasons are shown in plain words, for example "24 reallocated sectors" or "The drive is 93% worn".
- **Alerts.** A failing disk raises a critical alert and a disk with warning signs raises a warning on the Alerts page (and by email if you set that up). The reading is refreshed in the background about once an hour; *Check again* reads it now.
- Disks that are asleep are not woken just to read their health. Virtual and cloud disks usually don't report SMART and show *Not available*.

### Security note
- A new read-only root helper, `adminpanel-smart`, with two exact sudo rules (`report` and `check`). It takes no disk names from the caller: it lists the disks itself and runs `smartctl` with fixed options.
- The remote-management account (Servers page) does **not** get these rules.
- Package: `smartmontools` is now a *recommended* package (not required).

---

## v2.4.0: Processes (2026-11-09)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.4.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Processes** (new sidebar entry, under *Services*). A live list of every process: number, name, user, CPU share, memory, state, start time and command line. Sort by any column, filter by name, user, number or command, hide root and system accounts, and refresh every 3 seconds (stops when the tab is hidden). The top shows totals and the load average.
- **End** and **Force quit** for ordinary programs: *End* asks the program to stop (TERM), *Force quit* stops it at once (KILL). Each asks for confirmation and is written to the audit log with the process, user and signal.

### Security note
- A new root helper, `adminpanel-proc`, with exact sudo rules (`signal *` and a self-check). It refuses processes owned by root or by the panel, core system processes (`systemd`, `sshd`, `dbus-daemon` and similar), the helper itself and process 1. Services are stopped from the Services page, not here.
- The panel sends the process number **and its start time**. The helper opens a handle on the process, checks that it is still the same process, and sends the signal through that handle, so if a program ended and another reused its number, nothing is signalled.
- The remote-management account (Servers page) does **not** get this rule.

---

## v2.3.1: Login history works when the last command is missing (2026-11-09)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.3.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept.

### Fixed
- **Login history** showed "The 'last' command is not installed" as an error and left the whole Sign-ins tab empty. Now the panel looks for `last` on the normal system paths, and when it is missing the *Signed in now* list still works and a note under *History* says how to install it (`sudo apt install util-linux-extra`, or `util-linux` on older Ubuntu). The *Failed attempts* tab never depended on it.

---

## v2.3.0: Backups (2026-11-09)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.3.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Backups** (new sidebar entry, under *Storage*). Choose the folders to save, a schedule (off, every day or every week, from an hour you pick) and how many copies to keep. *Back up now* starts a copy at once; each copy can be checked (the archive is read back to make sure it is not damaged) or deleted.
- Copies are `.tar.gz` files in `/var/backups/adminpanel`, readable only by root. The panel can list, check and delete them but cannot read what is inside, and the page shows the console command to restore.
- The schedule runs from a systemd timer that checks every hour whether a copy is due, so a machine that was off at the chosen hour makes its copy when it is next running. If a backup fails, the existing *failed service* alert on the Alerts page reports it, and the Backups page shows the reason.

### Security note
- A new root helper, `adminpanel-backup`, with exact sudo rules (`status`, `set`, `start`, `verify NAME`, `delete NAME`). The helper checks everything again as root: full paths only, no `..`, the folder must exist, `/proc`, `/sys`, `/dev`, `/run` and the backup folder itself are refused, and file names must match the backup pattern exactly. Settings are saved only by the helper, in a root-only file.
- The remote-management account (Servers page) does **not** get these rules.
- A copy on the same disk does not protect against losing the disk: copy `/var/backups/adminpanel` somewhere else as well.

---

## v2.2.0: Groups (2026-11-09)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.2.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Groups** (under *Accounts*, next to *Users* and *Login history*). See every group with its members, create a group, add an ordinary user to it, remove a user from it, and delete an empty group.
- **Locked on purpose.** Groups that give control of the machine (`sudo`, `adm`, `docker`, `shadow` and similar), system groups (group number below 1000) and administrator accounts cannot be changed from the panel; they show as *manage from console*. A user's main group cannot be removed.
- Every change is written to the audit log (user, group, who did it).

### Security note
- The accounts helper gets four new commands (`mkgroup`, `rmgroup`, `addgroup`, `delgroup`) and a list command (`groups`), each with its own exact sudo rule. The helper checks every name again as root, so a forged request cannot touch a privileged group or an administrator.

---

## v2.1.0: Login history (2026-11-09)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.1.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Login history** (under *Accounts*, next to *Users*). A read-only page with two tabs:
  - *Sign-ins*: who is signed in on a terminal now, and a filterable history of past logins (user, terminal, address, time, duration, and whether a session ended in a crash or shutdown).
  - *Failed attempts*: failed SSH password and key attempts over the last 24 hours, 7 days or 30 days, grouped by source address with the user names tried, plus the latest individual attempts.
- No new permissions: it reads the system login record and the journal that the panel already reads. Nothing is changed by this page.

---

## v2.0.1: Smoother network graphs (2026-11-09)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.0.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Changed
- **Smoother network graphs.** The Network card on Overview and the Network chart under *History* now draw smooth curves with a soft fade under the *Down* line, instead of jagged straight segments. The curve never dips below zero or overshoots a spike, and gaps in the history still show as breaks.
- The Network card now uses the same colours as the History chart: blue for *Down*, green for *Up*.

---

## v2.0.0: Hardware information (2026-11-09)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_2.0.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Hardware page** (System, after Storage): what the machine is made of, all in one place.
  - **System:** vendor, model, board, firmware version and date, and whether it is a physical machine or a virtual one.
  - **Processor:** model, sockets, cores, threads, speed range and caches.
  - **Memory:** total, available and swap, and (on real hardware) each **memory module** with its slot, size, type, speed and maker.
  - **Disks:** every disk and its partitions as a tree, with size, model, bus (NVMe, SATA, USB), file system and where it is mounted; SSD/flash and hard disks are told apart.
  - **Temperatures and sensors:** every temperature with its warning and critical limits (a value above its warning limit turns amber, above critical red), fans and battery. Refreshes by itself every five seconds.
  - **PCI devices** (with a filter box, so you can find "ethernet" or "nvidia" quickly) and **USB devices**.
- Where a machine has no such hardware, or a tool is missing, the section says so and how to install it, instead of staying blank. Virtual machines and cloud servers usually show no temperatures and no memory modules; that is normal.

### Security notes
- The page only **reads**. The one thing that needs root, listing the memory modules, goes through a new sudo rule that allows exactly `dmidecode -t memory` and nothing else. The rule is not given to the remote-management user created by `adminpanel-setup remote-enable`.
- Needs the standard tools `pciutils` and `usbutils` (installed by default on Ubuntu Server); `dmidecode` for the memory modules.

---

## v1.9.0: History graphs (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.9.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **History graphs on the Overview page.** Under the four cards there are now four charts: **CPU**, **Memory**, **Disk (/)** and **Network** (down and up). Choose the last hour, 6 hours, 24 hours or 7 days. Hover a chart to read the exact value and time; the latest value is shown at the top right of each chart.
- The panel records **one sample a minute** and keeps **seven days** (about 10,000 small rows in the panel database, well under 1 MB). Longer ranges show averages, so a short spike can look lower on the 7-day view.
- **Gaps are real.** While the panel or the machine is not running nothing is recorded, and the chart shows a break instead of a made-up line. After an install or a reboot the charts start filling within a couple of minutes.

### Notes
- Nothing leaves the machine; the history lives in the panel's own database, and the new `/api/metrics` endpoint needs a signed-in session like every other one.
- The CPU history is calculated separately from the live CPU card, so the two do not disturb each other.

---

## v1.8.1: Email notifications for alerts (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.8.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Email notifications for alerts.** On the Alerts page, under *Email*, enter your mail server, port, user name, password, a *From* address and up to five *To* addresses, tick **Send alert emails**, and press **Send test email** to check that it works.
- While it is on, the panel checks every two minutes and sends **one message** when new problems appear and one when they clear. It does not repeat itself while a problem stays. Muted services are not mailed.
- Works with any mail server that offers STARTTLS (port 587) or SSL (port 465); for Gmail and similar, use an app password.

### Security notes
- The connection **must be encrypted** and the server's certificate is checked; unencrypted mail is refused, so the password never crosses the network in the clear.
- The password is stored in its own file in the data folder (readable only by the panel account), is never sent back to the browser, and is never written to the audit log. Leave the field empty to keep the saved password.
- Addresses, server name and port are validated, so a crafted value cannot add extra mail headers or recipients.
- Saving the settings, test emails and failed sends are written to the audit log.

---

## v1.8.0: Alerts (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.8.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Alerts.** A new page (System, after Logs) lists problems found on the machine right now:
  - a **disk** that is filling up (warning at 85 %, critical at 95 % by default; each real disk is checked once),
  - **memory** running out (warning at 90 % used),
  - **failed services** (a failed `.service` is critical).
- **An alert count in the top bar** on every page (for example "3 alerts", red when anything is critical). It refreshes once a minute and links to the Alerts page.
- **Settings on the page:** change the three thresholds, and **mute** a service you know is failing and have decided to ignore. Muted services are not counted. Saving settings is written to the audit log.

### Notes
- Alerts only read the machine; nothing is changed or restarted by this page. There is no separate alert history, so the list is always the current state.
- Email notifications are not part of this release. They need mail-server settings and a stored password, so they will come separately.

---

## v1.7.0: A proper Logs page (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.7.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Logs is now in the sidebar** (System, after Accounts). The journal viewer already existed but had no menu entry, so it could only be reached by typing `/logs.html`.

### Changed
- **The Logs page is rebuilt** to read like a log browser:
  - Newest entries first, grouped under a heading for each day, with a *Reboot* marker where the machine restarted.
  - **Priority** works as "X and above" (Only emergency … Debug and above), so choosing *Error and above* shows errors, critical, alert and emergency together. The default is *Info and above*.
  - **Identifier** drop-down lists every source that has written to the journal (`sshd-session`, `kernel`, `systemd`, …), so you no longer type unit names.
  - Search as you type, and a **Pause** / **Resume** button instead of the Follow checkbox. New entries arrive automatically unless paused.
  - Identical lines that follow each other are folded into one row with a count.
  - Warnings and errors have a warning icon; Download still saves what is shown.
- The journal API gains `ident` (filter by identifier) and `/api/journal/identifiers`. All input is validated as before.

---

## v1.6.1: Remote services under Servers (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.6.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Changed
- **Remote services now lives under Servers.** The sidebar has one *Servers* entry with two tabs at the top of the page: **AdminPanel servers** (the list of other AdminPanel servers, as before) and **Remote services** (services, boot state and power for machines you manage over SSH). Both pages work exactly as before; only where you reach them changed.
- *Servers* stays highlighted on both pages, and the sidebar search finds it for `remote`, `ssh`, `bridge`, `reboot` and `shut down`.
- Old bookmarks to `/remote.html` keep working.

---

## v1.6.0: VPN and Proxy under Networking (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.6.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Changed
- **VPN and Proxy now live under Networking → Configuration.** The sidebar has one *Networking* entry. Its *Configuration* tab has three sub-tabs: **Interfaces**, **VPN** and **Proxy**. The VPN and Proxy pages work exactly as before; only where you reach them changed.
- The *Networking* entry stays highlighted while you are on VPN or Proxy, and the sidebar search still finds them (typing `vpn`, `proxy` or `wireguard` shows *Networking*).
- Old bookmarks to `/vpn.html` and `/proxy.html` keep working.

---

## v1.5.1: Fix false update-running refusal (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.5.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed
- **Reboot and Shut down said "A software update is running" when none was.** On Ubuntu a background program, `unattended-upgrade-shutdown`, runs all the time, waiting for the machine to shut down. It has the same short process name as a real unattended upgrade, so the check mistook it for one. The check now tells them apart by their command line. This affected the buttons on the Overview page, the *Reboot required* chip, and rebooting other machines; the other machines need the new package too, because the check runs there.
- The refusal now names the process that is running (for example `dpkg`), so you can see what it is waiting for.

### Still protected
A real update (`apt`, `apt-get`, `dpkg` or an unattended upgrade in progress) still blocks Reboot and Shut down until it has finished.

---

## v1.5.0: Reboot and shut down other machines (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.5.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New
- **Reboot and Shut down for other machines.** On the Remote services page, a new *Power* row under the machine's services. Each button asks you to type the machine's name from the list before it does anything. The panel writes `remote_power` (and `remote_power_failed` if it did not work) to the audit log with who, from where and which machine.
- The machine refuses while a software update (`apt` or `dpkg`) is running there, and says so.
- A machine that is shut down must be started again from outside (power button, or your hosting provider's console).

### To use it on a managed machine
The other machine needs the new package and a refreshed sudo rule:
```bash
sudo apt install ./adminpanel_1.5.0_all.deb
sudo adminpanel-setup remote-enable 'ssh-ed25519 AAAA... adminpanel-central'
```
(the same `remote-enable` line as before; run `sudo adminpanel-setup remote-key` on the central panel to print it again). If you skip this, the button explains what is missing instead of failing silently.

### Under the hood
- The bridge has one new operation, `power.act`, which accepts only `reboot` or `poweroff`. It checks everything first (update running, sudo rule present), sends its answer, and only then starts the shutdown, so the central panel always gets a clear reply.
- The sudo rules are the two added in 1.4.0 (`systemctl --no-block reboot` and `poweroff`, exact arguments); `remote-enable` copies them for the bridge's account.
- The update check and the command now live in `actions.py` and are shared by the local Power buttons and the bridge.

---

## v1.4.1: Reboot from the Reboot required chip (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.4.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Changed
- **The "Reboot required" chip in the top bar now reboots.** After updates that need a restart, click it on any page, type the machine's name and confirm. Before, it only linked to the software updates page. It uses the same confirmation, update check and audit entry as the Reboot button on the Overview page.

---

## v1.4.0: Reboot and Shut down buttons (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.4.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New
- **Reboot and Shut down buttons** in a new *Power* section at the bottom of the Overview page. Each asks you to type the machine's own name before it does anything, so a stray click cannot restart a server. A machine that is shut down has to be started again from outside (power button, or your hosting provider's console).
- The buttons refuse while a software update (`apt` or `dpkg`) is running, because stopping one half way can leave packages broken.
- Every attempt is written to the audit log first (`power_action`, `power_refused`, `power_failed`), with who, from where and which machine.

### Under the hood
- New module `power.py` with `POST /api/power/reboot` and `POST /api/power/poweroff`. The command runs after the answer has been sent.
- Two new sudo rules: `systemctl --no-block reboot` and `systemctl --no-block poweroff`, with those exact arguments.
- This works on the machine the panel runs on. Other machines on the Remote services page are not affected.

---

## v1.3.1: Append-only audit log (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.3.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Security
- **The audit log is append-only.** `/opt/adminpanel/data/audit.log` is marked append-only (`chattr +a`), so the panel account can add lines but cannot erase, rewrite, rename or delete them, even if the panel is taken over. Only root can lift the mark (`sudo chattr -a /opt/adminpanel/data/audit.log`). The copy in the system journal stays as a second safeguard.
- Weekly log rotation lifts the mark for a moment and sets it again afterwards. Removing the package does the same before it deletes the folder.
- `adminpanel-selfcheck` reports whether the audit log is append-only. On a file system that does not support the mark (rare) it shows a warning and the journal copy remains the safeguard.

---

## v1.3.0: Root-owned program files (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.3.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Security
- **The panel can no longer rewrite its own program.** Until now the service account owned `/opt/adminpanel`, so anyone who found a flaw in the panel could change the panel's code and make the change survive a restart. The program files (and the Python environment) are now owned by root. The panel account can write only in `/opt/adminpanel/data`.
- **Everything the panel saves lives in `/opt/adminpanel/data`:** `users.json`, `panel.db` and `audit.log`. The upgrade moves your existing files there by itself (the panel is stopped for a moment while it does), so your administrators, 2FA, sessions and audit history stay as they were.
- `adminpanel-selfcheck` now checks that the panel account cannot change its own program files, and reports data files left in the old place.
- Log rotation of `audit.log` follows the new location.

### For developers
`deploy.sh` keeps the program files root-owned and leaves `data/` alone. `ADMINPANEL_DATA` points the panel at another data folder.

---

## v1.2.2: Require 2FA and tighten sign-in (2026-11-08)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.2.2_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

**Before you upgrade:** every panel administrator now needs two-step verification. Check with `sudo adminpanel-selfcheck` after upgrading; if it lists an account, run `sudo adminpanel-setup 2fa` on the server (SSH still works, so you cannot be locked out of the machine).

### Security
- **Two-step verification is required to sign in.** An account without it is refused with a message that says what to run. A wrong password still counts as a failed attempt; a right password on an account without 2FA does not.
- **Admin passwords must contain at least one symbol** (for example `!`, `@`, `#`, `-`, `_`). The minimum length stays at 8. This applies when you create an administrator or reset a password; existing passwords keep working.
- **Per-account sign-in limit.** Besides the existing 5 failures per address and user in 5 minutes, an account is now paused after 20 wrong attempts from all addresses together, so guessing from many addresses at once no longer gets unlimited tries.
- **Stricter service settings.** The panel's systemd unit now also blocks kernel module loading, kernel log access, cgroup and clock changes, hostname changes, new namespaces and non-native system calls, and creates files private to the panel by default.
- `adminpanel-selfcheck` reports any administrator without two-step verification.

### Emergency switch
If you ever lose the authenticator and the recovery codes, run `sudo adminpanel-setup 2fa` on the server. As a last resort, set `Environment=ADMINPANEL_ALLOW_NO_2FA=1` in a drop-in for `adminpanel.service`; remove it again afterwards.

---

## v1.2.1: Hide the boot state of ssh (2026-11-07)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.2.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Changed
- **No boot state for `ssh`.** On Ubuntu 24.04 SSH starts through `ssh.socket`, so the `ssh` service itself reads "disabled" even though SSH comes up at boot. The Services tables no longer show a boot state for `ssh`, because it only looked like a problem.
- **Remote services page text** now says that services can also be set to start at boot.

Nothing needs to be done on the other machines: only the panel machine changes.

---

## v1.2.0: Enable and disable services at boot (2026-11-07)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.2.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Enable and disable at boot.** The Services table on the Overview page and the Remote services page now show whether each service starts at boot ("active/running · boot: enabled") and offer one button to change it: "disable at boot" for an enabled service, "enable at boot" for a disabled one. These only change what happens at the next boot. They never start or stop the service now.
- Works for `nginx` and `cron`, on this machine and on other machines through the bridge. `ssh` is deliberately left out, so a mistake cannot stop you signing in after a reboot.
- Every change is written to the audit log like the other service actions (`service_action`, with `host` and `host_name` for other machines).

### Upgrade notes
- **This machine:** nothing to do. The package installs the new sudo rule.
- **Other machines you manage:** install 1.2.0 there, then run `sudo adminpanel-setup remote-enable 'ssh-ed25519 AAAA... adminpanel-central'` once more. Without it the new buttons answer "This machine's sudo rule is older. Run 'sudo adminpanel-setup remote-enable' there again"; everything else keeps working. The key is the line already in `/var/lib/adminpanel-remote/.ssh/authorized_keys` (its last two fields).

---

## v1.1.1: Audit log names the remote machine (2026-11-06)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.1.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Changed
- **Audit log shows the machine's name.** Entries for actions on another machine (`service_action`, `remote_logs_read`) now carry `host_name` (for example `"host_name": "ubuntu"`) next to the short `host` id, so the log can be read without looking the id up. Entries for this machine are unchanged.

Nothing needs to be done on the other machines: only the panel machine changes.

---

## v1.1.0: Run the remote bridge from a root-owned folder (2026-11-06)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.1.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed
- **Remote machines answered "No usable answer from that server".** On a machine set up with `remote-enable`, the bridge could not start, because it was run from `/opt/adminpanel`, a folder only the panel's own account may enter. The bridge now has its own root-owned folder, `/usr/lib/adminpanel-bridge/`, and `remote-enable` points the key there. The panel's account can no longer change the code the bridge runs either.

### Changed
- `remote-enable` needs the 1.1.0 package on the machine (it checks for the new folder) and removes the `adminpanel-remote` user from the `adminpanel` group if an earlier workaround added it.
- **For every machine you set up before:** install 1.1.0 on it and run the same `sudo adminpanel-setup remote-enable '...'` line again. See [docs/REMOTE.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/REMOTE.md).

---

## v1.0.9: Fix button labels (2026-11-06)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.0.9_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed
- **Button labels showing codes.** In the File manager the buttons showed the text `…`, `←`, `→`, `↑` and `⟳` instead of "Connect another…" and the back, forward, up and refresh arrows. The same happened to "Unlock…" and "Create volume group…" on the Storage page and "Import a client config…" on the VPN page. The labels now show the right characters.

---

## v1.0.8: Remote server facts and service logs (2026-11-06)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.0.8_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Machine facts on the Remote services page.** Choosing a machine now shows its name, system, kernel, uptime, load, memory and disk, read through the same restricted bridge.
- **Service logs.** Each service has a **log** button that shows the last 50, 100, 200 or 500 journal lines of that service on the other machine, with Reload and Close. Only nginx, cron and ssh can be read, nothing else from the journal. Every read is written to the audit log (`remote_logs_read`).
- New bridge operations `system.info` and `logs.tail`; new endpoints `GET /api/remote/info` and `GET /api/remote/logs` (panel login needed).

### Changed
- `adminpanel-setup remote-enable` adds the bridge user to the `systemd-journal` group so logs can be read. **For a machine you already set up, run the same `remote-enable` command once more.**

### Known limitations
- Still read-only apart from the start, stop and restart of the three allowed services. The Terminal, File manager and other pages work on this machine only.

---

## v1.0.7: Remote services page (2026-11-06)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.0.7_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Remote services page.** Pick a machine you listed with `adminpanel-setup add-host` and see its allowed services (nginx, cron, ssh), with start, stop and restart buttons. Every action asks first ("restart nginx on web1?"), runs on that machine through its bridge, and is written to the audit log with the machine's name. If a machine cannot be reached, or its host key has changed, the page says so in plain words. If no machine is listed yet, the page shows the three setup steps. See [docs/REMOTE.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/REMOTE.md).
- `GET /api/remote/hosts` returns the listed machines (id, name, address, port only; never the key or user name). It needs a panel login.

### Known limitations
- Only the Services actions work on other machines so far. The other pages, including the Terminal and File manager, still work on this machine only.

---

## v1.0.6: Remote setup commands (2026-11-06)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.0.6_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Set up other machines with `adminpanel-setup`.** Three steps: `sudo adminpanel-setup remote-key` on the central panel prints a command; run it on the other machine (`remote-enable`) to let the panel's key run the bridge and nothing else; then `sudo adminpanel-setup add-host NAME ADDRESS` on the central panel shows the other machine's SSH host key fingerprint, asks you to confirm it, pins it and tests the connection. Also `list-hosts`, `remove-host NAME` and `remote-disable`. The Servers and Services pages do not use this yet; a host selector comes next. See [docs/REMOTE.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/REMOTE.md).

### Security
- The panel's key for other machines and the pinned host keys are root-owned: the panel can read them but cannot change them.
- `remote-enable` accepts only a plain `ssh-ed25519` key line, creates a user with no password, and gives the key a forced command with `restrict`. `add-host` changes nothing unless the fingerprint is confirmed.

---

## v1.0.5: Bridge foundation (2026-11-06)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.0.5_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Foundation for managing other machines from one panel (not visible yet).** A small program, `bridge.py`, can run on another machine over SSH and do only a fixed list of operations (`ping`, `services.list`, `services.act`). The panel has a client for it (`remote.py`) and the Services routes accept `?host=<id>`. There is no host selector and no add-host command yet; they come in the next releases. See [docs/REMOTE.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/REMOTE.md).

### Changed
- The service list and the start/stop/restart logic moved from `services.py` into `actions.py` so the panel and the bridge share one copy. On this machine the commands, the checks and the audit entries are unchanged.

### Security
- The bridge refuses unknown operations, extra arguments, malformed requests and requests over 64 KB, and re-checks the service name and action itself. A remote host's SSH key is checked against a root-owned list of pinned host keys that the panel cannot change.

---

## v1.0.4: Servers page (2026-11-06)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.0.4_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Servers page (System > Servers).** List the other AdminPanel servers you manage, see at a glance whether each one is up and which version it runs, and open its panel in a new tab. Each server keeps its own administrators, 2FA and audit log; nothing is shared or proxied. Add a server by its address, then confirm its certificate fingerprint against the other machine; if that certificate ever changes the row turns red and has to be accepted again by hand. See [docs/FLEET.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/FLEET.md).
- **`GET /api/health`.** Needs no login and returns only `{"app": "adminpanel", "version": "..."}`. It is what the Servers page asks the other servers.

### Security
- The page only makes `https://` requests, refuses link-local addresses, gives up after 4 seconds, reads at most 4 KB, never follows redirects, and writes every change to the audit log.

### Known limitations
- Panels older than 1.0.4 show as "Not AdminPanel" until they are upgraded.

---

## v1.0.3: File manager review fixes (2026-11-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.0.3_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Security
- **The File manager no longer shows whether a Linux account exists.** A name that did not exist was turned away at once, while a real account took a moment longer to check, so the difference in time gave the name away. Both now go to the SSH server the same way and answer with the same message.

### Fixed
- **The File manager works when the account's login shell is not bash.** Commands such as copy, move, delete, folder size and free space were sent through the account's login shell with bash-style quoting. In `tcsh` a name containing `!` made them fail, and other shells can treat other characters differently. The commands are now sent as plain letters and digits and run by `/bin/sh`, so every login shell handles them the same way.
- **A file whose name contains a line break can be downloaded.** Before, the download failed because the line break ended up in the response header.
- **Opening a folder with a very large number of files no longer loads the whole folder at once.** The panel reads the listing as it arrives and stops after 100,000 entries (it still shows at most 5,000 and says the list is cut short).

---

## v1.0.2: Terminal SSH key sign-in fix (2026-11-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.0.2_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed
- **Signing in to the Terminal with an SSH key now works.** The Terminal showed `no such identity: /dev/fd/16` and `Permission denied`. The key was handed to `ssh` as an open file, but `ssh` closes every file it did not open itself when it starts, so it never saw the key. The key is now written to a private file (mode 600, in its own mode 700 folder, in RAM under `/dev/shm`) just before `ssh` starts, and removed after 30 seconds or when the session ends, whichever comes first. The File manager's key sign-in was not affected.

### Changed
- The key is no longer described as "held in memory only": for up to 30 seconds it exists as a RAM-backed file readable only by the panel's own account. It is still never logged, and never written to a disk.

---

## v1.0.1: File manager sign-in wait (2026-11-05)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.0.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed
- **A wrong password in the File manager no longer sends you back to the main panel login.** The server answered "wrong password" with the same code it uses for "your panel session has ended", so the browser logged you out of the page. A wrong Linux password now stays on the File manager sign-in card and shows an error. The main panel login only appears when your panel session really ended.

### Changed
- **Three tries, then a 30-second wait.** After 3 wrong passwords in a row the File manager sign-in form pauses for 30 seconds. The Connect button counts the seconds down and nothing is sent to the SSH server while you wait (not even a correct password). Each wrong password shows how many tries are left. A correct password resets the count, and the same wait applies to the SSH-key form.
- The existing limit still applies on top: 5 failed sign-ins in 5 minutes (per browser address and panel user), and 10 in 5 minutes per Linux account, lock sign-in for a few minutes. So after the first 3 wrong passwords and the wait, 2 more wrong ones reach that lock.

---

## v1.0.0: File manager security fixes (2026-11-04)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_1.0.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Security
- **A successful File manager sign-in no longer resets the failed-sign-in counter.** The counter is shared with the Terminal, so someone with a panel session and one account they knew the password for could wipe it between guesses at another account. Failures now stay counted until their 5-minute window ends.
- **A burst of simultaneous guesses can no longer get past the limit.** The File manager now counts an attempt before it tries the password (and gives it back if the password turns out to be right, or the SSH server could not be reached), so 30 requests sent at once get at most 5 guesses, not 30.
- **The File manager now uses the per-account limit too.** 10 failures in 5 minutes against one Linux account lock it for the File manager as well as the Terminal, from any browser address.
- **Simultaneous File manager sign-ins can no longer exceed the connection limits** (3 accounts per browser session, 8 in total). Sign-ins still in progress now count towards the limits.
- **Free disk space in a folder is now read as the signed-in account**, not by the panel itself, so it can no longer reveal the free space of folders that account cannot open.

### Fixed
- **File manager sign-in accepts account names with capital letters and dots** (for example `john.doe`). Release 0.9.9 said it did, but the sign-in form still used the old lowercase-only rule. The Terminal was not affected.
- **Saving a file you opened through a symbolic link no longer replaces the link with a regular file.** The editor now writes to the file the link points to and leaves the link alone.
- **Saving a file keeps its owner.** When saving through a temporary file would give the file a different owner, the editor writes the file in place instead.

### Known limitations
- Saving through a temporary file (used when the folder is writable and the owner stays the same) does not carry over extended attributes or ACLs.
- A file whose name contains a line break cannot be downloaded: the server refuses the header and the download fails. It is not a security problem.

---

## v0.9.9: optional SSH group limit, more account names (2026-11-03)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_0.9.9_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Limit password sign-in over SSH to one group (optional).** `adminpanel-setup` allows password sign-in over SSH from this machine only, so the Terminal and File manager can work. By default that applies to every account. You can now limit it to the members of one group:

  ```bash
  sudo adminpanel-setup ssh-restrict adminpanel-ssh     # creates the group if it does not exist
  sudo usermod -aG adminpanel-ssh YOURNAME              # add each account that needs the Terminal / File manager
  ```

  Accounts that are not in the group can then no longer sign in to the Terminal or File manager. To go back to "every account", run `sudo adminpanel-setup ssh-restrict off`. The change is checked with `sshd -t` before it is applied and is undone automatically if the SSH server rejects it. Nothing changes unless you run this command, and running `adminpanel-setup` again does not undo it.

### Changed
- **Terminal and File manager accept more Linux account names.** Names with capital letters and dots (for example `john.doe`) now work. A name still has to start with a letter or `_`, so it can never be read as an SSH option.

### Known limitations
- Any panel administrator can still try any non-root account in the Terminal; the account's password is the only gate. With the group limit above, only group members can sign in.

---

## v0.9.8: Terminal security fixes (2026-11-03)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_0.9.8_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Security
- **The pinned SSH host key can no longer be changed by the panel.** The Terminal and File manager check that they are talking to this machine's own SSH server by comparing its host key with a saved copy. That copy was kept in the panel's own folder, so anything that took over the panel could swap it and read passwords typed into the Terminal. It now lives in `/var/lib/adminpanel/ssh_known_hosts`, owned by root, which the panel can read but not change. Upgrading moves it automatically and re-reads the key from the machine's real host key; `adminpanel-selfcheck` fails if the old location is still in use.
- **The Terminal session limit now holds when connections arrive at the same moment.** Before, several simultaneous connections could all pass the limit check, so more than 2 per user (3 in total) could open. The slot is now reserved before the connection is accepted.
- **A failed Terminal sign-in now also counts against the Linux account being tried**, from any browser address: 10 failures in 5 minutes locks that account in the Terminal. The existing limit (5 per browser address and panel user) stays.
- **The Terminal now gives up after 10 seconds** if it cannot reach the SSH server (`ConnectTimeout`).

### Fixed
- A malformed message from the browser (for example a window size of `Infinity`) no longer ends the Terminal session. It is ignored.
- The audit log entry `terminal_close` now includes `auth_failures`, the number of failed sign-ins in that session. The authoritative record of a successful sign-in remains the SSH server's own log (`/var/log/auth.log` or `journalctl -u ssh`).

### Known limitations
- Password sign-in over SSH is still allowed from this machine for every account (the `Match Address 127.0.0.1,::1` rule written by `adminpanel-setup`). Restricting it to a group needs a setup step that adds users to that group, so it is planned for a later release.
- Linux account names with capital letters or dots are not accepted by the Terminal.

---

## v0.9.7: web console address at login (2026-11-03)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_0.9.7_all.deb
sudo adminpanel-setup          # first install only
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Login message with the web console address.** After you sign in to the server (SSH or console) on Ubuntu, it shows, for example: `AdminPanel Web console: https://testserver1:8443/ or https://192.168.109.133:8443/`. It reads the current port and addresses each time, so it stays correct if you change them. It is installed as `/etc/update-motd.d/90-adminpanel`; edit or delete that file to change or hide the message (your edit is kept on upgrade). On Debian, which does not run `update-motd.d`, the message does not appear.

---

## v0.9.6: security follow-ups (2026-11-03)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_0.9.6_all.deb
sudo adminpanel-setup          # first install only
sudo adminpanel-setup tls      # existing installs: turns on the new security header (keeps your certificate)
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Security
- **Terminal sign-in lockout.** Wrong passwords typed into the Terminal now count against the same budget as the File manager: 5 failures in 5 minutes per browser address and panel user, kept across restarts. When the limit is reached the session is closed and new ones are refused until the window passes. Each failure is written to the audit log (`terminal_auth_failed`).
- **Software updates survive a panel restart.** `apt update` and `apt upgrade` now run as their own systemd unit (`adminpanel-apt-job`), so restarting or crashing the panel can no longer kill apt halfway through a package change. A restarted panel re-attaches to the running job and shows its log.
- **Content-Security-Policy.** The panel's pages now run only scripts served by the panel itself (inline scripts were moved to `static/page/*.js`). An existing install gets the header after `sudo adminpanel-setup tls`; `adminpanel-selfcheck` warns until then.

### Changed
- `adminpanel-selfcheck` also checks for `systemd-run` and the CSP header.
- HSTS is not enabled (browsers ignore it for IP addresses, and it would block the self-signed-certificate warning bypass). A commented example is in the nginx site file for use with a real certificate.

---

## v0.9.5: live traffic graph (2026-11-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_0.9.5_all.deb
sudo adminpanel-setup          # first install only
sudo adminpanel-selfcheck
```

Upgrading from any earlier version: the same `apt install` line, then `sudo adminpanel-selfcheck`. Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Live traffic graph on the Networking tab.** A large graph of the last 3 minutes with a labelled rate axis, smooth download (green) and upload (blue) curves with a soft fill, an interface picker (it starts on the interface that carries the default route) and a hover read-out showing the exact rates. It follows the Dark and Light themes. The small per-interface graphs in the table stay.

---

## v0.9.4: Dark and Light themes (2026-11-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_0.9.4_all.deb
sudo adminpanel-setup          # first install only
sudo adminpanel-selfcheck
```

Upgrading from any earlier version: the same `apt install` line, then `sudo adminpanel-selfcheck`. Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Dark and Light themes.** Press the **Light** / **Dark** button in the top bar (or in the corner of the sign-in page). Your choice is remembered in that browser; Dark stays the default. The Terminal, the overview and network charts, the log viewer and the file manager follow the theme too, and a change in one browser tab updates the others.
- The package build now checks that `theme.js` is present.

---

## v0.9.3: Systemd units start/stop fixed (2026-11-02)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_0.9.3_all.deb
sudo adminpanel-setup          # first install only
sudo adminpanel-selfcheck
```

Upgrading from 0.9.0, 0.9.1 or 0.9.2: the same `apt install` line, then `sudo adminpanel-selfcheck`. Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed
- **Starting and stopping system units from the Systemd units page now works.** The page called a root helper, `adminpanel-units`, that was missing from the package, so every action failed. The helper, its sudo rule, and its entries in the build, self-check and uninstall steps are now included.

### Safety rules of the new helper
- It accepts only two requests: `policy NAME` and `act ACTION NAME`. Names and actions are checked again as root, and actions are serialised with a lock.
- Protected units cannot be controlled from the web: the panel itself (`adminpanel*`), D-Bus, the journal, login, udev, networkd and resolved. Targets are view-only.
- `ssh` and `nginx` can be started, restarted or reloaded, but not stopped or disabled, so a click cannot lock you out.
- Every action is written to the system journal (`journalctl -t adminpanel-units`) and to the panel's audit log.
- `adminpanel-selfcheck` now checks that the helper is present and answers.

---

## v0.9.2: security and setup fixes (2026-11-01)

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_0.9.2_all.deb
sudo adminpanel-setup          # first install only
sudo adminpanel-selfcheck
```

Upgrading from 0.9.0 or 0.9.1: the same `apt install` line, then `sudo adminpanel-selfcheck`. Your accounts, certificate, port and settings are kept. Then open `https://SERVER-IP:8443` (or tunnel with `ssh -L 8443:127.0.0.1:8443 USER@SERVER-IP` and use `https://localhost:8443`). Full guide: [docs/INSTALL.md](docs/INSTALL.md).

### Security
- **The Terminal now refuses `root`** (and any account with UID 0), like the File manager. Opening terminals is limited to 10 per panel user per 5 minutes, which slows password guessing.
- The interactive API docs (`/docs`, `/redoc`, `/openapi.json`) are switched off.
- The audit log is also written to the system journal (`journalctl -t adminpanel-audit`), which the panel account cannot edit, and is rotated weekly (`/etc/logrotate.d/adminpanel`).
- A one-time 2FA code can no longer be used twice by two simultaneous sign-ins.

### Changed
- The panel administrator password needs at least 8 characters (was 12). Setup states the rule before asking, and asks again (up to 3 tries) instead of stopping.
- Removed the unused legacy `/api/files` module, which exposed `/var/log` read-only and pointed at a folder nothing creates.
- `adminpanel-setup` uses private temporary files.
- The package build now fails if the network-manager guard cannot be added.
- `deploy.sh` no longer copies docs, packaging files or machine-specific files into `/opt/adminpanel`.

### Known issues
- The Systemd units page can list units, but starting and stopping them needs a root helper that is not yet packaged. Use the Services page or the command line for now.

---

## v0.9.1: SSH key sign-in

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_0.9.1_all.deb
sudo adminpanel-setup          # first install only
sudo adminpanel-selfcheck
```

Then open `https://SERVER-IP:8443` (or tunnel with `ssh -L 8443:127.0.0.1:8443 USER@SERVER-IP` and use `https://localhost:8443`). Full guide: [docs/INSTALL.md](docs/INSTALL.md).

### Added
- **SSH key sign-in for the Terminal and File manager.** Both pages now offer **Sign in with: Password / SSH key**. Needed on VPS images that allow only key login.
- **Key pair generator** in the page: Ed25519, optional passphrase, shows the private key once, and gives a ready command that authorizes a restricted public key (`from="127.0.0.1,::1"`, no forwarding), so a stolen copy is useless from any other machine.
- Support for Ed25519, RSA and ECDSA keys in OpenSSH or PEM format, with passphrases. Clear messages for common mistakes: public key pasted by accident, PuTTY `.ppk` file, damaged or oversized key.
- Audit entries record the sign-in method (`key` or `password`), never the key.

### Security
- The key is used once: it is never stored or logged. In the Terminal it is held in an anonymous in-memory file (never written to disk) and passed to a single `ssh` process; a passphrase is typed into the terminal and never passes through the panel.
- Same protections as password sign-in: pinned SSH host key, no `root`, failed-attempt lockout, idle timeout, limits on concurrent terminals. A key that cannot be read does not count toward the lockout.
- The panel does not install keys into accounts on its own. You authorize the key as that account.

### Packaging
- New module `sshkeys` is included in the package (`MODULES` list in `packaging/build.sh`).

### Not included
- FIDO (`sk-`) and DSA keys, ssh-agent forwarding, and remembering keys between sessions.

---

## v0.9.0: first public release

**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_0.9.0_all.deb
sudo adminpanel-setup
sudo adminpanel-selfcheck
```

### Highlights
- **Sign-in:** argon2 passwords, TOTP two-step verification with replay protection, one-time recovery codes, persistent sessions with a session list, lockout counters, HttpOnly / SameSite=Strict / Secure cookies.
- **Dashboard, Services** (system and per-user systemd units with System / User switch), **Logs** (live viewer and journal), **Updates** (APT), **Firewall** (UFW), **Users**.
- **Terminal** (xterm.js over SSH to this machine) and **File manager** (explorer-style SFTP, as a chosen non-root account).
- **Storage administration:** partitions, LVM, RAID (mdadm), LUKS encryption, iSCSI initiator and target, background secure-erase jobs. Destructive actions need password + authenticator unlock, typed confirmations and a preview of the exact commands; one rule protects the system disk.
- **Network manager:** activity, IP configuration, bridges, VLANs, bonds, WireGuard VPN (full tunnel, peer config generator), gateway/NAT, proxies, with automatic rollback.
- **Audit trail** of administrative actions.
- **Modern UI** with a sidebar layout shared by every page.

### Architecture and security
- The API runs as the unprivileged `adminpanel` user on `127.0.0.1:8000`; nginx provides HTTPS (self-signed certificate, login rate limit).
- Privileged work happens in small root-owned helpers in `/usr/local/sbin`, allowed through narrow sudoers rules, each re-validating its input. `adminpanel-selfcheck` verifies that the panel account cannot run arbitrary root commands.

### Packaging
- Debian package for Ubuntu and Debian-based systems (Python 3.10+, systemd), with `adminpanel-setup` (first-run setup) and `adminpanel-selfcheck` (installation check).
- `remove` keeps your data; `purge` deletes the panel's files and account but leaves settings it made for the machine (network files, `/etc/fstab` and `/etc/crypttab` lines marked `adminpanel`, RAID and VPN data).

### Known limitations
- Self-signed certificate (browser warning on first visit).
- The application code under `/opt/adminpanel` is owned by the service account, not root.
- Needs internet during install to download Python packages.
