**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.23.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: a release checklist script for maintainers
- `bash tools/release-check.sh` runs every check before you tag a release: git state (clean tree, tag not already used, commit author, no co-author trailers), version numbers agree across `packaging/VERSION`, the release notes, the install guide and the README, every Python file compiles, pyflakes finds no undefined names, shell scripts and page scripts parse, the sudoers files pass `visudo`, all panel tests pass, bandit scan, and the .deb builds with every module, page and the self-check inside it.
- It prints PASS, WARN or FAIL for each check, saves the same text to `release-check-report.txt`, and ends with the tag and release commands. It never changes files, commits, tags or pushes.
- `--no-build` skips the package build; `--selfcheck` also runs `adminpanel-selfcheck` when the package is installed on that machine.
- The panel tests now live in the repository under `tests/` (run one with `PYTHONPATH=. python3 tests/test_panel.py`). Nothing changes for people running the panel.
