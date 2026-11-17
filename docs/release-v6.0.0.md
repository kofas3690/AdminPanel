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
