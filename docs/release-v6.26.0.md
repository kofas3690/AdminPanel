**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.26.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Free up space (Storage > Free up space)
A page for when the disk is nearly full. It shows how much room is left and what can safely be given back:
- **Package cache**: empties the downloaded `.deb` files (`apt-get clean`).
- **Unused packages and old kernels**: shows the exact list first, then removes them (`apt-get autoremove --purge`). The list is refused if it holds the running kernel, the panel, nginx, ssh, sudo, Python or the boot loader.
- **Grow the root volume**: on LVM systems with free room in the volume group, extends the root volume and its file system in one step.
- Only administrators can change anything; every action is written to the audit log with the space freed. One cleanup runs at a time.
- A root helper (`adminpanel-freespace`) does the work; the panel never runs apt itself. The self-check tests it.
- New test `tests/test_freespace.py` (verified with stubbed commands; try it on a real machine first).
