**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.4.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Network tools** (a tab in the *Networking* group, after *Hosts file*). Checks connectivity from this machine: **Ping** a host, **DNS lookup** (A, AAAA, MX, NS, TXT, CNAME, SOA, or PTR for an IP address), **Port check** (does a TCP port answer: open, closed or filtered, with the time it took) and **Trace route**. They run on the server, so they can reach networks your own computer cannot. If a program is missing the page says which package to install (`iputils-ping`, `bind9-dnsutils`, `iputils-tracepath`); without `dig` the A and AAAA lookups still work.

### Security note
- These tools need no root rights and no new sudo rules: they run as the panel's own account. A host must be a plain host name or IP address (nothing that could be read as a command option), the commands are started without a shell, each run has a time limit, only one runs at a time, and every use is recorded in the audit log, because the panel can reach networks a browser cannot. Like the rest of the panel it is for signed-in administrators only.
