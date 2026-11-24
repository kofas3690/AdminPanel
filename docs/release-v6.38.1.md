**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.38.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: typing in the Quick VPN card was wiped
The Quick VPN card refreshes every 10 seconds, and each refresh redrew it, which emptied the password, 2FA code and join code fields while you were filling them in. The card now waits while you are typing, or while any of those fields has something in it. The status still updates in the background.

### Fixed: a false "kernel may not support WireGuard" warning
The panel's service runs sandboxed (`ProtectKernelModules=yes`), so it cannot look at the kernel's module folder. Ubuntu's kernels have WireGuard as a module that loads only when the first WireGuard interface is made, so the check said "may not support" on servers that support it fine. The card no longer guesses. If WireGuard really is missing, turning the VPN on says so. To load the module ahead of time anyway: `sudo modprobe wireguard`.
