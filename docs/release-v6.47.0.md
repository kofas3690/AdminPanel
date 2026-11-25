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
