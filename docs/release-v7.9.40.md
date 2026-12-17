**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.40_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a failed job's output in the alert email
Since 7.9.29 a container job on a schedule whose run fails (or, since 7.9.34, takes longer than its time limit) is an alert, and the panel already sends every new alert by email: one message when it fails, one when a later run ends well. Now that email also shows **the last 20 lines the run wrote**, under the alert, so you can see why without opening the panel:

```
New problems on testserver1:
  [WARNING] The job nightly failed its last run (code 2) - Its run at ... did not end well. ...

    The last lines it wrote:
    | copying part 29
    | ERROR: disk full
```

The lines are the ones the Runs tab shows: what the container wrote, or systemd's own lines when it wrote nothing, without terminal colours. If they cannot be read, the email goes as before.

**Email only.** Telegram, WhatsApp and ntfy keep the one-line alert: they pass through other companies' servers, and a job's output can hold things you would not post there.

### Under the hood
- `containerhealth.py`: `job_output()` (the helper's `runs` and `runlog`, as the Runs tab uses), and the job alert carries `job_id`.
- `alerts.py`: `compose()` and `deliver()` take `lines_for`, which only the email channel is given; the lines are read once per check.
- New test: `tests/test_job_failure_email.py`.
