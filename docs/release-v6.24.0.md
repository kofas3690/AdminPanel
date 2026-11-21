**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.24.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: edit command presets from the phone app (with app 0.24.0)
- Administrators on a full phone can add, edit, reorder and delete command presets in the app. The phone calls `GET` and `PUT /api/mobile/v1/presets/manage` (contract section 20); the panel saves through the same root helper as the web editor, which checks every entry again (full program path, no shells or interpreters, limits).
- **It is off by default.** Presets are commands that run as root, so you turn it on yourself: web panel, Command presets, tick "Let administrators edit these presets from the phone app". That switch can only be changed from the web panel, never from a phone. Operators, viewers and read-only phones never get the editor, and untick the box to close it again.
- Every save from a phone is in the audit log with the phone and request ID (`presets_save`, `presets_save_refused`); switching the option is logged as `presets_phone_edit`.
- New module `presetsphone.py` (included in the package); new capability `presets_edit` and feature flag `presets_edit`.
