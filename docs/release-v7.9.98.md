**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.98_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## A check of what other accounts can reach

7.9.97 found that any account could sign out an administrator. This release checks the whole panel for the same kind of hole. Nothing else was found, and there is no change to how the panel works. What was checked:

- **What other accounts can read.** With a mail password, chat tokens, an administrator's two-step secret and recovery codes, a phone and a session in place, a viewer and an operator called every readable route: 192 answered. None held a secret, another account's session, a phone's token, or an administrator's sign-in address.
- **What a viewer can change (77 routes).** Each was read. They keep to the person's own account (password, two-step, sessions, phones, known sign-ins, tours), or ask for a capability. Two are read-only lookups that every role may use.
- **Every change from the phone.** Each one asks for a capability, except five that only touch the asking phone or account: its notification settings, its device, what it has read, and its certificate proof.

All of this is now a test that runs on every release check. It fails when a new route gives away a secret, when a viewer can reach a change no one has looked at, or when a phone change does not ask for a capability. Putting back the bug fixed in 7.9.97 makes it fail.

## Under the hood
- New test `tests/test_role_reach.py`.
