**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.63.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: typing yes in tools/release.sh
Keys pressed while the release check was running stayed waiting in the terminal and came before the answer. An arrow key, for example, became `^[[B`. So typing **yes** could be read as `^[[Byes` and refused with *you did not type yes*. Now:
- keys pressed before the question are thrown away;
- what is left of arrow and other special keys in the answer is ignored;
- capital letters and spaces around the answer do not matter;
- a refusal shows what was read: *the answer was "..."*.

### Fixed: tools/apply-kit.sh --release after a stopped release
When the release stopped (for example at the question), running `tools/apply-kit.sh --release` again said the kit was already applied and released nothing. Now the newest kit, already applied, is released too. `tools/release.sh` says *is released already* when it is. Older kits are never released, because a release is always the current commit.

The panel itself is unchanged.

### Under the hood
- `tools/release.sh` and `tools/apply-kit.sh`.
- Tests: `tests/test_release.py` now answers in a real terminal, with arrow keys pressed during the check and inside the answer. `tests/test_apply_kit.py` covers `--release` run again.
