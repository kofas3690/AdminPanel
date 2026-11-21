# Tests

Every `test_*.py` here is a plain script: it prints `ok` lines and exits non-zero on failure. Run one from the repo root:

    PYTHONPATH=. python3 tests/test_panel.py

Run all of them, plus the other release checks, with:

    bash tools/release-check.sh --no-build
