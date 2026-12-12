**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.16_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: containers and SELinux (RHEL, Fedora, AlmaLinux, Rocky Linux)
The first container started from the panel on RHEL 10, code-server with a folder and a port on the VPN, ran into SELinux twice.

**Folders.** SELinux refused the container its folder (`denied { write } ... container_t ... var_t`), so code-server failed with "permission denied" on everything in `/config`. On a system where SELinux is enforcing, folder mounts from the Run form are now relabelled for containers: Podman's `relabel=shared`, Docker's `-v ...:z`. The label is shared, so two containers can use the same folder. A home folder itself (like `/home/kali`) is never relabelled, because sshd must still read its `.ssh`; a folder inside it is. Podman's storage, `/var/lib/containers`, and the panel account's home are now refused as mounts, like Docker's own folders already were.

**VPN ports.** SELinux refused the forwarder that puts a container's port on the Quick VPN (`denied { name_bind } ... systemd_socket_proxyd_t`): `systemd-socket-proxyd` may only use a few ports. On SELinux systems the panel now turns on the two booleans RHEL provides for this, `systemd_socket_proxyd_bind_any` and `systemd_socket_proxyd_connect_any`, kept after a reboot. Only the panel's VPN port units run that forwarder here.

That was not yet enough: the forwarder then stayed in SELinux's general `init_t` domain, which may not connect to the container (`denied { name_connect } ... init_t`). Its unit used `DynamicUser` and other sandbox options that switch on "no new privileges", and with that set SELinux does not move a program into its own domain. On SELinux systems the forwarder now runs as its own system account, `adminpanel-vpnfwd`, without those options, so it runs in `systemd_socket_proxyd_t`, the domain made for it, and that domain confines it. Its file-system sandbox (`ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`) stays. Ubuntu and Debian keep the unit exactly as before.

**On update** the package rewrites the VPN ports you already have this way and restarts their forwarders. If you made the drop-in `adminpanel-vpnport-PORT.service.d/selinux.conf` by hand (`DynamicUser=no`, `User=nobody` ...), it is removed, because the new unit does the same. A drop-in with other settings is left alone.

- **A clearer error:** if listening still fails, the message now gives systemd's own reason instead of "See journalctl -xe", and on an SELinux system says how to see what SELinux refused.
- **Readable unit files:** the VPN ports' unit files are no longer root-only, which systemd warned about on every start.
- **The self-check** reports when VPN ports exist but SELinux would keep their forwarder from its ports, with the command that fixes it.
- **Removal** also removes the `adminpanel-vpnfwd` account.

**Already set up by hand?** If you labelled a folder with `semanage fcontext ... container_file_t`, or set the two booleans yourself, that stays as it is and keeps working.

### Fixed: File manager "Request failed (504)"
On Kali the File manager could again stop with "Request failed (504)" (nginx gave up), after its SSH connection went quiet.
- **Opening a session** on the connection now gives up after 15 seconds. Before, it had no limit at all (paramiko's own is an hour), so nginx answered 504 first.
- **Each file request** now gives up after 25 seconds, not 60. 60 was exactly nginx's own limit, so nginx's 504 came before the panel's message.
- **Either way** the panel now answers "The SSH connection stopped answering. Connect again.", and Connect makes a new connection.
- **Long jobs:** copying, moving or deleting a large folder, and adding up a folder's size, may take up to 15 minutes. nginx waits that long for these, and the package updates its nginx snippet on update too.

### Under the hood
- `adminpanel-docker`: `selinux_enforcing()` and `relabel_ok()`; `build_run()` relabels folder mounts.
- `adminpanel-vpnports`: `selinux_proxyd()`, unit files 0644, and systemd's reason in the error; `service_text()` writes the SELinux variant, `ensure_user()` makes `adminpanel-vpnfwd`, and the new `upgrade` command, run by the package, rewrites existing units.
- `fs.py`: `open_channel()` and `new_sftp()` open sessions through the transport with `OPEN_TIMEOUT`; `IO_TIMEOUT` 25; `run()` 840 s.
- nginx `adminpanel-upload.conf`: `/api/fs/(copy|move|delete|info)` with 900 s; postinst and post.sh refresh the snippet (checked with `nginx -t`, the old one put back if it fails).
- `adminpanel-selfcheck`: the two booleans, in its SELinux part.
- New test: `tests/test_selinux_containers.py`. `tests/test_fs_sessions.py` covers the session time limits; `tests/test_fs_links.py` follows the new SFTP opening.
