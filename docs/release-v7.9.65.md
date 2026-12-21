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
