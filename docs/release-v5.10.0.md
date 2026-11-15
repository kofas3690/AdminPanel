**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.10.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Block and unblock an address.** The *Blocked addresses* page (Firewall group) now has a **Blocked by you** section. Type an IP address (`203.0.113.5`) or a network (`203.0.113.0/24`, an IPv6 address or prefix also works) and press **Block**; every block you made is listed with an **Unblock** button. A block is a firewall (UFW) rule that refuses all traffic from that address, placed at the top of the rule list so that it wins over any allow rule. If the firewall is switched off the page says the blocks are saved but do nothing until it is turned on. The fail2ban part of the page is unchanged and now sits under its own heading.
- **Protected against mistakes.** The panel refuses to block the address you are using right now (also when it is inside a network you typed), any address of this machine, loopback and multicast addresses, and networks larger than IPv4 `/8` or IPv6 `/16`. It will not add the same block twice, and **Unblock** removes only the blocks this page made (their rules carry the comment `adminpanel block`), so your other firewall rules cannot be removed from here.

### Security note
- The existing root helper `adminpanel-ufw` gained three commands: `blocks`, `block ADDRESS` and `unblock ADDRESS`. The address is parsed with Python's `ipaddress` module and rewritten in canonical form before it reaches `ufw`, so nothing else can be passed through. Up to 200 blocks are allowed. The sudo rules still use a single trailing `*` per command. Every block and unblock, including a refused one, is recorded in the audit log.
- A UFW rule does not cover ports that Docker publishes to the world (Docker adds its own firewall rules ahead of UFW's). Blocking an address does not stop it from reaching such a container port.
