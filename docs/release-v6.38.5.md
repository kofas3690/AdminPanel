**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.38.5_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the release check failed the VPN test when run as a normal user
`tools/release-check.sh` runs the tests as your own account. The VPN test runs the network helper, which makes its key folder and keys owned by root (so that only root and systemd-networkd can read them). A normal account may not hand a file to root, so the test stopped with "Operation not permitted" on the key folder. It only passed when run as root.

The test now lets the helper set the group as usual, keeps the owner as it is, and checks that the helper asked for root as the owner every time. The panel itself is unchanged: on the server the helper runs as root and keys are owned by root, group systemd-network, mode 0640, as in 6.38.2.

This release also carries 6.38.4 (adding or removing a VPN device no longer drops the others).
