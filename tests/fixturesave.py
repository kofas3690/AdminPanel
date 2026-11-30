"""Writing the phone app's fixtures (6.67.1). Tests that talk to the phone API save the real answers as JSON for the app's
own tests when FIXDIR points at the app's test/fixtures folder:

    FIXDIR=../mob/adminpanel_mobile/test/fixtures python3 tests/test_clock_v1.py

A fixture that is already there is a RECORDING of what some older panel sent, and the app's tests check that the app
still understands it (an older panel offers fewer features, says another version, and so on). So an existing file is
never overwritten: only new names are written. On 30 Nov 2026 a run like the one above rewrote seven recordings of
panel 6.6.0 with today's answers, and three of the app's tests failed. To record one again on purpose, name it:

    FIXTURES_REFRESH=clock_far_666,clock_ok_666 FIXDIR=... python3 tests/test_clock_v1.py      (or FIXTURES_REFRESH=all)

A name written earlier in the same run may be written again (some tests save the same answer as it changes)."""
import atexit, json, os

_mine = set()            # paths this run wrote
_kept = []               # names left as they were


def _refresh(name):
    want = {x.strip() for x in os.environ.get("FIXTURES_REFRESH", "").split(",") if x.strip()}
    return "all" in want or name in want


def save(fix, name, r):
    """Write the answer r (a requests/TestClient response) as FIX/name.json, unless that file is a recording already.
    Returns the path written, or None."""
    if not fix:
        return None
    os.makedirs(fix, exist_ok=True)
    path = os.path.join(fix, f"{name}.json")
    if os.path.exists(path) and path not in _mine and not _refresh(name):
        _kept.append(name)
        return None
    with open(path, "w") as f:
        f.write(json.dumps({"status": r.status_code, "request_id_header": r.headers.get("x-request-id"), "body": r.json()}, indent=1, sort_keys=True))
    _mine.add(path)
    return path


@atexit.register
def _say():
    if _kept:
        names = sorted(set(_kept))
        print(f"fixtures: kept {len(names)} recorded file{'s' if len(names) != 1 else ''} as they are ({', '.join(names[:8])}"
              f"{', ...' if len(names) > 8 else ''}). To record one again: FIXTURES_REFRESH=name")
