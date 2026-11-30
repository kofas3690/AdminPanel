"""tests/fixturesave.py (6.67.1): a recorded fixture of the phone app is never overwritten; only new names are written,
unless FIXTURES_REFRESH names them; a name written earlier in the same run may be written again."""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.getcwd(), "tests"))
import fixturesave as F

fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

class R:
    def __init__(self, body, status=200):
        self.status_code, self.headers, self._b = status, {"x-request-id": "rid12345"}, body
    def json(self):
        return self._b

d = tempfile.mkdtemp()
old = os.path.join(d, "capabilities_admin_phone.json")
open(old, "w").write('{"recorded": "6.6.0"}')
check(F.save(d, "capabilities_admin_phone", R({"server_version": "6.67.1"})) is None and json.load(open(old)) == {"recorded": "6.6.0"}, "a recording is kept")
p = F.save(d, "clock_new", R({"a": 1}))
check(p and json.load(open(p))["body"] == {"a": 1} and json.load(open(p))["request_id_header"] == "rid12345", "a new name is written")
check(F.save(d, "clock_new", R({"a": 2})) and json.load(open(p))["body"] == {"a": 2}, "written earlier in this run: written again")
os.environ["FIXTURES_REFRESH"] = "capabilities_admin_phone"
check(F.save(d, "capabilities_admin_phone", R({"v": 2})) and json.load(open(old))["body"] == {"v": 2}, "FIXTURES_REFRESH=name records it again")
del os.environ["FIXTURES_REFRESH"]
check(F.save(None, "x", R({})) is None and F.save("", "x", R({})) is None, "no FIXDIR: nothing written")
F._kept.clear()

# every test that writes fixtures goes through it
here = os.getcwd()
for t in sorted(os.listdir("tests")):
    if t.startswith("test_") and t.endswith(".py") and t != "test_fixturesave.py":
        s = open(os.path.join("tests", t)).read()
        if "FIXDIR" in s:
            check("fixturesave.save(" in s and 'open(f"{FIX}' not in s, f"{t} writes fixtures through fixturesave")

# and a real run: the recorded files in a copy of a fixtures folder stay exactly as they were
d2 = tempfile.mkdtemp()
open(os.path.join(d2, "capabilities_admin_phone.json"), "w").write("recorded")
r = subprocess.run([sys.executable, "tests/test_clock_v1.py"], capture_output=True, text=True, timeout=170,
                   env={**os.environ, "FIXDIR": d2, "PYTHONPATH": "."})
check(r.returncode == 0, f"test_clock_v1 runs: {r.stdout[-300:]} {r.stderr[-300:]}")
check(open(os.path.join(d2, "capabilities_admin_phone.json")).read() == "recorded" and os.path.exists(os.path.join(d2, "clock_far_666.json")),
      "kept the recording, wrote the new ones")
print("\n".join(fails) if fails else "fixture saving ok")
sys.exit(1 if fails else 0)
