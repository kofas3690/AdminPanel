**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.46.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a warning before Lightsail's browser SSH stops working
On a Lightsail server, **Connect using SSH** in the Lightsail console doesn't use your key pair. It signs in with a short-lived certificate. The SSH server only accepts that certificate if its settings contain
```
TrustedUserCAKeys /etc/ssh/lightsail_instance_ca.pub
```
Lightsail adds that line when it creates the instance. An Ubuntu or Debian upgrade that replaces `/etc/ssh/sshd_config` with the package's own copy removes it. From then on the console only says **CLIENT_UNAUTHORIZED**, often just when you need it because the VPN or your own key is not working.

The **Security check** page and `sudo adminpanel-selfcheck` now warn when a server has Lightsail's certificate-authority file but the SSH server does not trust it. The warning gives the one-line fix, which puts the setting in its own file so a future upgrade cannot remove it again:
```bash
echo 'TrustedUserCAKeys /etc/ssh/lightsail_instance_ca.pub' | sudo tee /etc/ssh/sshd_config.d/50-lightsail.conf && sudo sshd -t && sudo systemctl reload ssh
```
On servers that are not on Lightsail, the check doesn't appear at all.

### Under the hood
- **Security check:** `adminpanel-audit` gets `check_cloud_ssh`, which reads `TrustedUserCAKeys` from `sshd -T`. Checks that do not apply to a server are now left out of the list instead of shown.
- **Self-check:** `adminpanel-selfcheck` does the same check with `sshd -T`.
- **Tests:** new `tests/test_cloud_ssh.py` covers trusted, not trusted, another CA, unreadable settings and a non-Lightsail server, for both checks. Accepting any CA, or any `trustedusercakeys` line, makes it fail.
