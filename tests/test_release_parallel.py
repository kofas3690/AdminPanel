"""7.9.82: the release check runs its tests several at a time. This runs the real "Tests" part of tools/release-check.sh
on a few small tests of its own: one that passes, one that fails, one that fails only while another runs beside it (it
must pass on its own, with a WARN), one that is skipped (exit 77), one on the must-run-alone list, and one that checks
it really ran alone. The results must be in name order, with the progress line and the count."""
import os, re, subprocess, sys, tempfile, textwrap
from pathlib import Path
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

src = Path("tools/release-check.sh").read_text()
part = src[src.index('section "Tests"\n'):src.index('section "Security scan"')]
check("xargs -0 -n 1 -P" in part and "RELEASE_JOBS" in part and "test_rhel.py" in part, "the Tests part runs them side by side, with RELEASE_JOBS and a must-run-alone list")
R = Path(tempfile.mkdtemp())
(R / "tests").mkdir()
mark = R / "busy"
def test(name, body):
    (R / "tests" / name).write_text(textwrap.dedent(body))
test("test_a_pass.py", "print('ok   fine')\n")
test("test_b_fail.py", "print('ok   one'); print('FAIL two went wrong'); print('ok   three'); raise SystemExit(1)\n")
# fails when it sees another test running (the marker file), passes alone
test("test_c_flaky.py", f"""
    import os, time, sys
    end = time.time() + 4                       # waits up to 4 s for the slow test to start beside it
    while time.time() < end and not os.path.exists({str(mark)!r}):
        time.sleep(0.05)
    sys.exit(1 if os.path.exists({str(mark)!r}) else 0)
    """)
test("test_d_skip.py", "print('needs root: run it with sudo'); raise SystemExit(77)\n")
test("test_e_slow.py", f"""
    import time, pathlib
    p = pathlib.Path({str(mark)!r}); p.write_text('x'); time.sleep(5); p.unlink()
    """)
# on the must-run-alone list: nothing else may be running (no marker), and it may write in the repo
test("test_rhel.py", f"""
    import os, sys
    sys.exit(3 if os.path.exists({str(mark)!r}) else 0)
    """)
# 7.9.85: each test has a temporary folder of its own, removed when it ends (tests leave theirs behind, and filled /tmp)
left = R / "left.txt"
test("test_f_tmp.py", f"""
    import os, tempfile, pathlib
    d = tempfile.mkdtemp(); pathlib.Path(d, "big").write_text("x" * 1000)
    pathlib.Path({str(left)!r}).write_text(d)
    """)
script = textwrap.dedent('''\
    set -u
    pass=0; warns=0; fails=0
    ok()  { printf 'PASS  %s\\n' "$*"; pass=$((pass+1)); }
    wn()  { printf 'WARN  %s\\n' "$*"; warns=$((warns+1)); }
    bad() { printf 'FAIL  %s\\n' "$*"; fails=$((fails+1)); }
    section() { printf '\\n== %s ==\\n' "$*"; }
    TMPD="$(mktemp -d)"; trap 'rm -rf "$TMPD"' EXIT
    PY=''' + sys.executable + '''
    ''') + part + 'echo "COUNTS $pass $warns $fails"\n'
(R / "check.sh").write_text(script)
TB = R / "tmpbase"; TB.mkdir()         # a /tmp of its own: the real one may hold many folders from earlier runs (a WARN)
r = subprocess.run(["bash", "check.sh"], cwd=R, capture_output=True, text=True, timeout=120, env={**os.environ, "RELEASE_JOBS": "3", "TMPDIR": str(TB)})
out = r.stdout + r.stderr
print(out)
lines = [l for l in out.splitlines() if re.match(r"^(PASS|WARN|FAIL)  ", l)]
names = [re.sub(r"^(PASS|WARN|FAIL)  (\S+).*", r"\2", l) for l in lines]
check(names == ["test_a_pass.py", "test_b_fail.py", "test_c_flaky.py", "test_d_skip.py", "test_e_slow.py", "test_f_tmp.py", "test_rhel.py"], f"in name order: {names}")
st = {n: l[:4] for n, l in zip(names, lines)}
check(st["test_a_pass.py"] == "PASS" and st["test_e_slow.py"] == "PASS", "passing tests pass")
check(st["test_b_fail.py"] == "FAIL" and "        FAIL two went wrong" in out, "a failing test fails, with its FAIL line shown")
check(st["test_c_flaky.py"] == "WARN" and "passed on its own" in out, f"a test that failed beside another and passes alone: a WARN, not a FAIL: {st}")
check(st["test_d_skip.py"] == "WARN" and "needs root" in out, "exit 77: skipped, with its reason")
check(st["test_rhel.py"] == "PASS", "a must-run-alone test ran with nothing beside it")
check("7 tests, 3 at a time; 1 of them alone at the end" in out and re.search(r"\(all 7 run in \d+ s\)", out), "says how it runs them, and how long it took")
check("COUNTS 4 2 1" in out, f"the counts: {out.strip().splitlines()[-1]}")
tdir = left.read_text()
check(tdir.startswith(str(TB) + "/") and "/run." in tdir and not os.path.exists(tdir),
      f"a test's temporary files go in a folder of its own inside the check's own, removed after it: {tdir}")
check("mktemp" not in out and "Permission denied" not in out, "no complaints from mktemp (7.9.85 asked for /run.* when run as a normal user)")
check(re.search(r'tt="\$\(mktemp -d "\$TD/run', part) and "export PY TD" in part, "the folder is made in $TD, which the side-by-side runs are given")
r1 = subprocess.run(["bash", "check.sh"], cwd=R, capture_output=True, text=True, timeout=120, env={**os.environ, "RELEASE_JOBS": "1", "TMPDIR": str(TB)})
check("7 tests, 1 at a time" in r1.stdout and "COUNTS 5 1 1" in r1.stdout, f"RELEASE_JOBS=1: one at a time, so the timing test passes outright: {r1.stdout.strip().splitlines()[-1]}")

# 7.9.85: no room for temporary files (a full /tmp, or the user's limit on it): one clear FAIL, no tests run
shim = R / "bin"; shim.mkdir()
(shim / "dd").write_text("#!/bin/sh\necho 'dd: error writing: Disk quota exceeded' >&2\nexit 1\n"); (shim / "dd").chmod(0o755)
old = Path(tempfile.mkdtemp(prefix="tmp", dir=R)); os.utime(old, (1, 1))
r2 = subprocess.run(["bash", "check.sh"], cwd=R, capture_output=True, text=True, timeout=120,
                    env={**os.environ, "PATH": f"{shim}:{os.environ['PATH']}", "TMPDIR": str(R)})
check("FAIL  no room for the tests' temporary files" in r2.stdout and "COUNTS 0 0 1" in r2.stdout and "test_a_pass.py" not in r2.stdout,
      f"no room: one FAIL that says why, and the tests are not run: {r2.stdout.strip()[-400:]}")
check("1 temporary folder(s) of yours from earlier runs" in r2.stdout and "-mmin +60 -exec rm -rf {} +" in r2.stdout, "and it says how to clear what earlier runs left")
check("no tests found" not in r2.stdout, "without claiming there are no tests")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
