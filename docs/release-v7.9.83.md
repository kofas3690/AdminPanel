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
