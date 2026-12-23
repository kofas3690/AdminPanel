**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.82_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## A faster release check that shows it is still moving

- **Tests run several at a time.** As many as the machine has cores (at least 2), as long as there is about 200 MB of free memory for each (a test peaks near 155 MB), and at most 4. On a 2-core machine the tests took 308 seconds instead of 488. On a single core they take as long as before, since the tests need the processor, not waiting. `RELEASE_JOBS=N tools/release.sh` sets the number, and `RELEASE_JOBS=1` runs them one at a time, as before.
- **Progress every 20 seconds**, such as `... 120 of 189 tests done (141 s)`, and the total time at the end.
- **The tests that build packages or run the release tools** (9 of them), and the one that uses the repo's own data folder, run alone after the others, so nothing they do collides.
- **A test that fails while others run beside it is run once more on its own.** If it passes then, it is a WARN naming it ("it may depend on timing"), not a FAIL, so a slow moment does not stop a release. A test that fails on its own too is still a FAIL, with its FAIL lines.
- The results are listed in name order, as before. Nothing changes on a server.

## Under the hood
- `tools/release-check.sh`: the Tests part (`run_one`, `xargs -P`, the must-run-alone list).
- New test `tests/test_release_parallel.py`: it runs that part on small tests of its own, one of each kind.
