**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.19.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Create command presets in the web panel
- New page **Tools, Command presets**: add, edit, reorder and delete the fixed commands the phone app can run, with no JSON editing. Type the command as one line; the page shows how it is split into parts (no shell, so `|`, `&&`, `>` and `$VAR` are plain text). Examples can be filled in with one click. Each save checks every entry and keeps the previous list as `presets.json.bak`.
- **Safety:** administrators only, in the browser only (the phone is refused, as for every administrators-only page). The panel account still cannot write the file; the root helper `adminpanel-presets` has new `dump` and `save` commands that re-check each entry (full program path, root-owned and not writable by others, 1 to 25 seconds, at most 20 presets) and replace `/etc/adminpanel/presets.json` atomically, owned by root. Every save is in the audit log.
- Presets made in the editor cannot start a shell or interpreter (`sh`, `bash`, `python`, `env`, `sudo` and similar); use a root-owned script instead. Presets you wrote by hand keep working exactly as before, and hand-editing the file is still supported.
- New module `presetsadmin.py`; the sudoers entry for the helper gains `dump` and `save`. The phone app is unchanged (it still only lists and runs presets).
