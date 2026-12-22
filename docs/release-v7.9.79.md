**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.79_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Phones keep their pairing through a new certificate

A phone trusts exactly the certificate it saw when it paired. When the panel made a new one, every phone stopped connecting and had to pair again. `adminpanel-setup tls` makes a new certificate when the old one is about to expire, or lacks an address the server has now: a Quick VPN joined later, a new network card.

Now a phone with AdminPanel Mobile 0.75.6 asks the panel to prove the new certificate is its own, and keeps its pairing when it does:

- **The proof uses a secret only the phone and the panel have**: the hash of the phone's sign-in, which the panel already stores. The phone never sends its sign-in on that connection.
- **The proof names the exact certificate**, and the phone checks it against the one it actually sees. Someone in between, with a certificate of their own, cannot make a proof for it, and replaying or relaying the panel's own proof does not help them.
- **Unknown phones get nothing**: an unpaired, revoked or long-unused phone gets no proof, and guessing phone ids is slowed down.
- **Each proof is in the audit log** (`phone_cert_proof`), with the phone and the start of the new fingerprint.

The note `adminpanel-setup` prints after making a new certificate says so. Phones with an older app still need Re-pair.

## Fix for the release check
- **`test_remote_updates.py` could fail on a slow machine.** When a remote update ends, the panel marks the job finished and then, a moment later, records its alert. The test looked for the alert as soon as the job was finished. Now it waits for the alert, as it already waits for the job. The panel itself was not affected.

## Under the hood
- New `mobilecert.py`: `POST /api/mobile/v1/cert/proof` (contract section 52), feature `cert_proof`.
- New test `tests/test_cert_proof.py`, with the same test numbers as the app's own test, so both sides are checked to compute the same proof.
- `tests/test_remote_updates.py`: `wait_event()`.
