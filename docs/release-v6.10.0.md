**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.10.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: two-person approval for the phone app
A risky action can now need two people. An operator or admin **requests** it from the app; a **different administrator approves** it, and only then does the panel run it, under the approver's name.
- Actions are a fixed list: reboot, install updates, run a backup. No free text, no commands.
- Nobody can approve their own request, a request expires after 10 minutes, and each approved request runs at most once.
- A phone can reboot the machine **only** through an approval.
- An administrator can make "install updates" and "run a backup" approval-only for phones (the policy, off by default). The web panel is not affected by the policy.
- Every step is in the audit log with the phone and request ID.

Details: [docs/mobile-api-v1.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/mobile-api-v1.md), section 15. The capabilities answer now says `"approvals": true` and has `approval_request`, `approval_decide`, `approval_needed_updates` and `approval_needed_backup`.

### Good to know
- No new package is needed. Older app versions keep working and simply do not show the new screen.
- With the policy on, an older app that still shows a Backup or Install button gets a clear "needs a second administrator's approval" refusal instead of the action.
