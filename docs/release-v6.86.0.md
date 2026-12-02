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
