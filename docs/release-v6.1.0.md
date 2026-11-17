**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.1.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: Audit log (Accounts, then Audit log)
Every change made through the panel has always been written to `audit.log`, but the only way to read it was `tail` on the server. This page shows it in the browser:
- **Search and filter** by time (last hour, 24 hours, 7 days, 30 days, everything kept), by person, by event type, and by free text (an address, a path, a unit name).
- **Plain names** for the common events ("Sign-in failed", "Refused by role", "Role changed", "Person added"), with the raw event name always available. Failures and refusals are shown in red.
- **Older weeks.** The log is rotated weekly and twelve copies are kept. Tick **Include older weeks** to search them too (compressed copies are read automatically).
- **Download CSV** of exactly what the filters show (up to 50,000 rows). Cells that start with `=`, `+`, `-` or `@` are defused so a spreadsheet cannot run them as formulas.
- **Safe on big logs:** only the newest 12 MB of each file is read, at most 200,000 lines per search, and the page says when that limit was hit.

### Safety
- **Administrators only.** Operators and viewers cannot open the page or the export (the log holds everyone's addresses and what they changed).
- Read only: nothing on this page can edit or delete a log line. The file stays append-only, and a copy of each line still goes to the system journal.
- No new package and no root helper.
