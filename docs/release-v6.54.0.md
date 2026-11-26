**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.54.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: your Terminal snippets on the phone
With phone app **0.41.0**, an administrator on a full phone sees their saved Terminal snippets (6.53.0) under **More, Snippets**. Tapping one copies the command, for example to paste into an SSH app.

- **Look and copy only.** The phone cannot add, change or delete snippets, and it has no Terminal, so nothing runs from it.
- **Your own list only,** for the panel user the phone was paired as.
- **Administrators on a full phone only.** A read-only phone and operators' and viewers' phones get no access, because a command can hold something private.

### Under the hood
- `GET /api/mobile/v1/snippets` in `termsnips.py`; the capability `snippets` and `features.snippets` in `mobileapi.py`. Contract: `docs/mobile-api-v1.md`, section 28.
- Tests: `tests/test_snippets_v1.py`.
