**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.9_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: help for small servers
Installing on a 1 GB AlmaLinux cloud server stopped with just `Killed`. dnf loads the full package lists into memory, and with no swap the kernel stops it. apt can hit the same on very small servers.

- **`sudo adminpanel-setup swap`** adds a 1 GB swap file at `/swapfile` (or `swap 2048` for another size, from 256 to 16384 MB). The file is readable only by root, kept after a restart through `/etc/fstab`, and gets its SELinux label on Fedora and the RHEL family. On Btrfs (Fedora's default) it is made with `btrfs filesystem mkswapfile`. The command checks the free space first. It never overwrites an existing file, and adds nothing when the server already has swap. If the kernel refuses the file, it is removed again.
- **`sudo adminpanel-setup swap show`** shows memory and swap. **`swap off`** removes the swap file again, but only one the panel made.
- **The first-run setup** asks once, on a server with less than 2 GB of memory and no swap, whether to add one. Without a terminal, it only says how.
- **The self-check** warns in the same case, with the command.
- **The install guide** has a new "Small servers: add swap first" section with the commands to run before the package is installed. Its troubleshooting table has a line for `Killed`, and the README links to the section.

### Under the hood
- `adminpanel-setup`: `step_swap`, `offer_swap`, `low_memory`. A failed offer never ends the setup.
- `adminpanel-selfcheck`: memory and swap from `/proc/meminfo` and `/proc/swaps`.
- New test: `tests/test_swap.py` runs the setup's own functions with stand-in system programs: ext4 and Btrfs, the sizes, too little space, an existing file, a refused swapon, removing, the offer and the self-check. The same functions were also run with the real `dd`, `mkswap`, `swapon` and `swapoff` on a scratch file.
