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
