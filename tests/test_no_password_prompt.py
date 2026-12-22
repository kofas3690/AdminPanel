"""7.9.73: a release check never stops at a password prompt. In 7.9.72 test_firewalld started the real firewalld through
systemctl, and run as a normal user on a terminal, polkit asked for a password (Ctrl+C does not leave that prompt).
The test now uses a stand-in systemctl, and the release check runs every test with stdin from /dev/null, so polkit and
sudo can never ask."""
import re, sys
from pathlib import Path
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

rc = Path("tools/release-check.sh").read_text()
runs = [l for l in rc.splitlines() if '"$PY" "$t"' in l]
check(len(runs) == 1 and "</dev/null" in runs[0], f"the release check runs each test with stdin from /dev/null: {runs!r}")

# 7.9.78: a failing test shows its FAIL lines, not only its last lines (which were often checks that passed)
check("grep -E '^(FAIL|Traceback" in rc, "the release check shows the lines that failed")

fw = Path("tests/test_firewalld.py").read_text()
check("'\"/usr/bin/systemctl\"', f'\"{fake_systemctl}\"'" in fw, "test_firewalld swaps the helper's systemctl for a stand-in")
check("the test's helper can never reach the real systemctl" in fw, "and checks the swap took")

# any test that runs a copy of the firewall helper as a process must swap systemctl too
for t in sorted(Path("tests").glob("test_*.py")):
    s = t.read_text()
    if 'Path("packaging/live/sbin/adminpanel-ufw")' in s and re.search(r"subprocess\.run\(\[sys\.executable", s):
        check('"/usr/bin/systemctl"' in s, f"{t.name} runs the firewall helper with a stand-in systemctl")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
