**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.71_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Fix
- **The release check could fail on a small server** ("FAIL test_meters.py", "1 failed"). One of its checks counted the reasons behind the health score, and used the machine's real memory and disk: on a test server with little memory, under the load of the release check itself, memory reached 95%, and "Memory 96% used" outranked the warning the check looked for. That part of the test now uses fixed readings, so the machine it runs on no longer matters. The panel itself is unchanged.

## Under the hood
- `tests/test_meters.py`: fixed memory, disk and CPU readings for the health checks.
