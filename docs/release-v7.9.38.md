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
