**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.6.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Password aging** (a tab in the *Accounts* group, between *SSH keys* and *Security check*). Shows, for every ordinary login account, when its password was last changed, the date it must be changed by (and how many days are left, in amber under 8 days and red when overdue), the warning period and the date the account expires. **Change rules** lets you set how many days a password may be used before it must be changed (or never), how many days before that the user is warned, and an optional date when the whole account stops working. The rules take effect the next time the user signs in. Useful on shared machines such as school or institution servers.

### Security note
- A new root helper, `adminpanel-aging`, accepts only `list`, `set` and `check`, with exact sudo rules. It never prints a password hash (only whether the password is locked). It touches ordinary login accounts only: user ids from 1000 up, never `root` and never system accounts. The values are checked before `chage` is called with fixed options: days must be numbers in range, and an expiry must be a future date (to lock an account now use the Users page), so this page cannot lock someone out by accident. Every change is recorded in the audit log. The remote-management account (Servers page) does **not** get these rules.
