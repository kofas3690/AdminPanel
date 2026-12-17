**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.39_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Recreate carries devices over (hardware transcoding)
Jellyfin, Plex and Emby use the server's graphics chip to convert video (hardware transcoding), run with `--device /dev/dri:/dev/dri` and often `--group-add render`. Until now **Recreate** refused such a container ("because it has devices"), so it could not be updated from the panel, from the phone, by Update all or by automatic updates.

Now Recreate (and **Make it a service**) carries a container's devices and extra groups over to the new container, as they were. Since 7.9.38 the page says before you press Recreate if anything still blocks it.

What stays as it was:
- **A new container** from the Run form still cannot ask for a device or an extra group. Only a container that has them already keeps them; the helper refuses them in a new description.
- **A device must be under /dev** on this machine, with r, w and m permissions or none said. Anything else is refused by name, with nothing changed.
- **GPUs given with --gpus** (Docker's device requests, such as NVIDIA's) are still refused.

### Under the hood
- `adminpanel-docker`: `devices_of()`, `groups_of()` and `device_ok()`; `build_run` takes `devices` and `group_add` (checked again there) and passes `--device` and `--group-add`; `cmd_run` refuses both in a new description. Devices and GroupAdd are off the list of what Recreate refuses.
- A service's unit file (Podman) carries them in PodmanArgs.
- New test: `tests/test_recreate_devices.py`. `tests/test_container_page.py` and `tests/test_recreate_blocked.py` now use other examples of what blocks Recreate.
