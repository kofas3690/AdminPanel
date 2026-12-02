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
