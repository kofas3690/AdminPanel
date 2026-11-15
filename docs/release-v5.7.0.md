**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.7.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Kernel settings** (a tab in the *Hardware* group, after *Kernel*). A short list of 24 kernel (sysctl) settings that matter for security and for server tuning: IP forwarding, SYN cookies, reverse-path filtering, ICMP redirects, source routing, martian logging, `dmesg` and kernel-pointer restrictions, ASLR, `ptrace` scope, protected links, core dumps, open-file and inotify limits, connection backlog, memory map count and memory overcommit. Each row shows what the setting does, the value now (green when it matches the recommended value, amber when it differs), the value saved by the panel and the recommended value. **Set** applies a value at once and saves it in `/etc/sysctl.d/90-adminpanel.conf` so it survives a reboot; **Forget** removes the saved value. A setting the running kernel does not have is shown as not available.

### Security note
- A new root helper, `adminpanel-sysctl`, accepts only `list`, `set`, `forget` and `check`. It can read and write only the 24 listed keys, each with its own allowed values (a fixed set or a numeric range), so it cannot write anywhere else under `/proc/sys`. It changes nothing outside the file `/etc/sysctl.d/90-adminpanel.conf`, which it replaces atomically. The sudo rules use a single trailing `*` per command, which both classic sudo and sudo-rs accept. Every change is recorded in the audit log. The remote-management account (Servers page) does **not** get these rules.
