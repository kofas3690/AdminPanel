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
