**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.20_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: the SELinux page
On Fedora, RHEL, AlmaLinux and Rocky Linux, the Firewall page has a new tab, **SELinux**. When SELinux refuses something, the program usually just says "permission denied", and finding out why means `ausearch`, `audit2why` and `semanage` on the command line. This page does that for you, in four parts.

**Mode.** It shows whether SELinux is Enforcing, Permissive or Disabled, and which mode it uses at boot.
- **Permissive until reboot:** SELinux then only reports what it would refuse. Use it briefly to see whether SELinux is what stops a program, then press **Enforcing**.
- The page never turns SELinux off and never changes the mode at boot.

**What the panel needs.** It checks four things the panel relies on, each with a fix button:
- the web server may pass requests on to the panel (`httpd_can_network_connect`);
- container ports on the Quick VPN may be forwarded (the two `systemd_socket_proxyd` switches);
- the panel's port is a web port (`http_port_t`);
- the Quick VPN's keys may be read by systemd-networkd (`etc_t`).

**Folders containers use.** It lists every folder of this server that a container uses, with its label.
- A folder without the container label gets a **Label for containers** button. The label is kept, also after a full relabel of the system (`semanage fcontext`, then `restorecon`).
- System folders, and a home folder itself, are never relabelled.

**Refused lately.** It shows what SELinux refused in the last day or two, from the audit log, or from the kernel log when auditd is not running.
- The same refusal is counted, not repeated.
- Each one is explained in plain words, with the full path where the log has it, and the log line itself for the curious.
- **Known cases point to their fix:** a container refused its folder, the VPN forwarder refused its port, the forwarder stuck in `init_t`, nginx refused a connection.
- **Anything else** gets SELinux's own advice (`audit2why`). When that advice is a switch, there is a **Turn on** button, which asks first and says that a switch allows more than the one case.

Changing anything on the page is for administrators, and is recorded in the audit log. On Debian and Ubuntu, which use AppArmor, the tab is hidden.

**Packages:** the .rpm now also recommends `audit`, for `ausearch`. The self-check says when `audit` or `policycoreutils-python-utils` is missing.

### Fixed: the File manager on Kali (newer OpenSSH)
On Kali the File manager showed an empty folder and "The operation failed (it may already exist, or a folder may not be empty)", and sometimes waited until it gave up.
- **The cause:** the panel listed a folder with paramiko's `listdir_iter`. That sends 50 reading requests at once, and at the end of the folder leaves the other answers unread. With OpenSSH 10's SFTP server it then waited forever, and the next request on that connection read a leftover answer.
- **The fix:** a folder is now read one request at a time, which works with every SFTP server. It still copes with a folder of millions of files, and the folder is closed again even when listing stops early.
- **Better errors:** when an SFTP request fails, the message now gives the SSH server's own words, and the panel's log records the error.

### Under the hood
- New root helper `adminpanel-selinux` (`status`, `fix ITEM`, `switch NAME on|off`, `relabel PATH`, `mode enforcing|permissive`, `check`), with its own sudo rule. It runs only fixed programs (`getsebool`, `setsebool -P`, `semanage`, `restorecon`, `setenforce`, `ausearch`, `audit2why`). `relabel` accepts only a folder that a container uses.
- New module `selinuxpage.py` (`/api/selinux`). It is named so that it never hides the system's own `selinux` Python module.
- Page `static/selinux.html` and `static/page/selinux.js`, as a tab beside Firewall.
- `fs.py`: `iter_dir()` replaces `listdir_iter`, and `fail()` logs the error.
- New tests: `tests/test_fs_listing.py`, and `tests/test_selinux_page.py`, with the denials a RHEL 10 server really logged while code-server was set up with a VPN port.
