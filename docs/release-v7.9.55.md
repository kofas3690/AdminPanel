**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.55_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: changing the panel's port broke the phone app
`adminpanel-setup tls --port N` made a new certificate every time on servers that have an IPv6 address. Every paired phone then refused the panel with "Certificate check failed".

The cause: the script checks whether the certificate still covers the server's addresses before it makes a new one. openssl writes IPv6 addresses in capitals and in full, so the text match never found them. The addresses are now compared as addresses, so the existing certificate is kept.

After a port change, or when a new certificate really is made, the script now reminds you to re-pair phones: in the app, More, Servers, the server, Re-pair, then scan a new code from the panel's Mobile page. Phones remember the port as well as the certificate.

`tests/test_tls_keep_cert.py` checks this with a real certificate.

### Fixed: the Hang guard page said "command not found"
7.9.48 added the Hang guard's root helper and its sudo rule, but not the helper to the package's list of helpers, so it was never installed and the page showed `sudo: '/usr/local/sbin/adminpanel-hangguard': command not found`.

This update installs it. The page then works without anything else to do, and so does its alert after a boot that ended without shutting down.

The self-check now:
- looks for the helper and runs it once (`hang guard helper answers`);
- also checks the owner and permissions of the Docker clean-up and off-site backup helpers, which it had skipped.

Removing the package (.deb or .rpm) also removes the Hang guard's sudo rule.

**So this cannot happen again**, a new test (`tests/test_packaging_helpers.py`) fails the build when:
- a sudo rule names a helper that the package does not install;
- the self-check misses a helper or a sudo rule;
- removing the package would leave a sudo rule behind.
