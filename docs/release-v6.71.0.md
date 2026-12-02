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
