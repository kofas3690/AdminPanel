**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.67.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: the panel's tests no longer overwrite the phone app's recorded answers
The tests that talk to the phone API can save the panel's real answers for the app's own tests (`FIXDIR=…/test/fixtures`). They used to overwrite whatever was there. On 30 Nov 2026 that replaced seven answers recorded from panel 6.6.0 with today's, and three of the app's tests failed. Those tests check that the app still understands older panels.

Now:
- **A file that is already there is a recording and is kept as it is.** Only new names are written.
- At the end, the run says how many it kept.
- **To record one again on purpose,** name it: `FIXTURES_REFRESH=clock_far_666 FIXDIR=… python3 tests/test_clock_v1.py`, or `FIXTURES_REFRESH=all`.

Nothing changes on a server. This release only changes the tests.

### Under the hood
- **New `tests/fixturesave.py`.** All 26 tests that write fixtures now go through it.
- **New `tests/test_fixturesave.py`** checks:
  - a recording is kept;
  - a new name is written;
  - a name written earlier in the same run is written again;
  - `FIXTURES_REFRESH` works;
  - every fixture-writing test uses `fixturesave.py`;
  - a real run of `test_clock_v1.py` leaves a recorded file untouched.
- **A full run of all 26 tests** against a copy of the app's fixtures changed none of the recorded files.
