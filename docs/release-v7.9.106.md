**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.106_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Remove the "Not secure" warning

The panel makes its own certificate when it is set up, so browsers say **Not secure** until a device trusts it. This makes trusting it easy.

- **Certificates page:** a new **Remove the "Not secure" warning** card with **Download this certificate**, the names and addresses it covers, when it expires, and its SHA-256 fingerprint to check the file.
- **Steps for each device:** Windows (Chrome, Edge, Brave, with the one-line PowerShell way too), Mac, Linux (Fedora, Ubuntu, Debian, and Chrome's own list), Firefox, Android and iPhone/iPad.
- **Sign-in page:** a small "Browser says Not secure?" link to the download, so you can do it before signing in.
- **What is downloaded:** the certificate exactly as the panel sends it to browsers (read from the panel's own port), never its key. A certificate is public, so the download needs no sign-in; what it covers needs one.
- With a certificate from a real authority (Let's Encrypt), the card says browsers trust it already.
- New module: panelcert.py. New test: tests/test_panel_cert.py.
