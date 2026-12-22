"""7.9.70: fix a clock that is far off. Every page compares the browser's clock with the server's; past 2 minutes it
offers Fix the clock, which sets the server's clock to the browser's time through a systemd job (the panel runs with
ProtectClock=yes), turns network time on and saves the time to the hardware clock. Administrators only."""
import json, os, subprocess, sys, tempfile, time, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

# ---- the helper, with fake system tools
src = open("packaging/live/sbin/adminpanel-time").read()
assert src.rstrip().endswith("main()")
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-time", "exec"), H)
calls, STATE = [], {"have": {"/usr/sbin/chronyd"}, "fail": set()}
def fake_run(args, **kw):
    calls.append(list(args))
    rc = 1 if any(f in args for f in STATE["fail"]) else 0
    return subprocess.CompletedProcess(args, rc, "", "boom" if rc else "")
H["subprocess"] = types.SimpleNamespace(run=fake_run, TimeoutExpired=subprocess.TimeoutExpired, CompletedProcess=subprocess.CompletedProcess, DEVNULL=subprocess.DEVNULL)
real_exists, real_isdir = os.path.exists, os.path.isdir
H["os"] = types.SimpleNamespace(path=types.SimpleNamespace(
    exists=lambda p: p in STATE["have"] or p in (H["SYSTEMD_RUN"], H["HWCLOCK"], H["CHRONYC"]),
    isdir=lambda p: True if p == "/run/systemd/system" else real_isdir(p)), getpid=lambda: 77)
class Died(Exception):
    pass
def die(msg, code=2):
    raise Died(msg)
H["die"] = die
out = []
H["print"] = lambda s, **k: out.append(s)

T = 1797900000                                   # 2026-12-22
H["cmd_fix"](str(T))
check(calls[0][:5] == [H["SYSTEMD_RUN"], "--wait", "--pipe", "--quiet", "--collect"] and calls[0][-4:] == [H["DATE"], "-u", "-s", f"@{T}"],
      f"the clock is set by a systemd job of its own (ProtectClock): {calls[0]}")
check([H["TIMEDATECTL"], "set-ntp", "true"] in calls and [H["CHRONYC"], "makestep"] in calls, "network time is turned on, and chrony steps at once")
check(calls[-1][-2:] == [H["HWCLOCK"], "--systohc"] and calls[-1][0] == H["SYSTEMD_RUN"], "the hardware clock is saved, also as a job")
r = json.loads(out[-1])
check(r == {"ok": True, "set": T, "ntp": "on", "service": "chrony", "rtc": True}, f"the answer: {r}")
calls.clear(); STATE["have"] = set()
H["cmd_fix"](str(T))
r = json.loads(out[-1])
check(r["ntp"] == "missing" and r["service"] == "" and not any(c[:2] == [H["TIMEDATECTL"], "set-ntp"] for c in calls), "no time service installed: said, not tried")
calls.clear(); STATE["have"] = {"/lib/systemd/systemd-timesyncd"}; STATE["fail"] = {"--systohc"}
H["cmd_fix"](str(T))
r = json.loads(out[-1])
check(r["service"] == "systemd-timesyncd" and r["ntp"] == "on" and r["rtc"] is False and [H["CHRONYC"], "makestep"] not in calls,
      f"systemd-timesyncd; a hardware clock that cannot be written is reported, not fatal: {r}")
STATE["fail"] = set()
for bad, why in (("123", "usage"), ("12345678901", "usage"), ("1200000000", "plausible"), ("abcdefghij", "usage"), ("", "usage")):
    calls.clear()
    try:
        H["cmd_fix"](bad); ok = False
    except Died as e:
        ok = why in str(e)
    check(ok and not calls, f"refused before anything runs: {bad!r} ({why})")
STATE["fail"] = {"@%d" % T}; calls.clear()
try:
    H["cmd_fix"](str(T)); ok = False
except Died as e:
    ok = "could not be set" in str(e)
check(ok and len(calls) == 1, "if the clock cannot be set, nothing else is done")
STATE["fail"] = set()
sudo = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-time").read()
check("/usr/local/sbin/adminpanel-time fix *" in sudo, "sudo allows the helper's fix")

# ---- the route
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "ops": {"hash": ph.hash("Ops!pass1234"), "totp": "x", "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import clock
from app import app
sent = []
def fake(args, **kw):
    sent.append(args)
    return subprocess.CompletedProcess(args, 0, json.dumps({"ok": True, "set": int(args[-1]), "ntp": "on", "service": "chrony", "rtc": True}), "")
clock.subprocess = types.SimpleNamespace(run=fake, TimeoutExpired=subprocess.TimeoutExpired, DEVNULL=subprocess.DEVNULL)
def login(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss = login("boss", "Boss!pass123")
ahead = int((time.time() + 6 * 3600) * 1000)
for who, pw in (("ops", "Ops!pass1234"), ("eye", "Eye!pass1234")):
    r = login(who, pw).post("/api/clock/fix", json={"now": ahead})
    check(r.status_code == 403 and not sent, f"{who}: refused ({r.status_code}), the helper never ran")
r = boss.post("/api/clock/fix", json={"now": int(time.time() * 1000) + 5000})
check(r.status_code == 409 and not sent, "within a minute: nothing is changed")
check(boss.post("/api/clock/fix", json={"now": 5}).status_code == 422, "an impossible time is refused by the API")
r = boss.post("/api/clock/fix", json={"now": ahead})
j = r.json()
check(r.status_code == 200 and sent and sent[-1][-2] == "fix" and abs(int(sent[-1][-1]) - ahead // 1000) <= 1, f"an administrator: the helper gets the browser's time in seconds: {sent[-1:]}")
check(abs(j["offset"] - 6 * 3600) <= 2 and j["ntp"] == "on" and j["service"] == "chrony" and j["rtc"] is True, f"the answer says by how much and what else was done: {j}")
log = open(os.path.join(d, "audit.log")).read() if os.path.exists(os.path.join(d, "audit.log")) else ""
check('"event": "clock_fix"' in log, "it is in the audit log")

# ---- the pages
shell = open("static/shell.js").read()
js = open("static/clockfix.js").read()
check("(sent + got) / 2000 - d.time" in shell and "Math.abs(skew) > 120" in shell and '"/clockfix.js"' in shell,
      "every page measures the difference (the middle of the request) and loads the offer only past 2 minutes")
check("innerHTML" not in js and "insertAdjacentHTML" not in js, "the offer writes text only")
check('"/api/clock/fix"' in js and "Date.now()" in js and "c.admin" in js and "sessionStorage" in js, "it sends this computer's time; administrators only; Not now lasts the tab")
check("apInstallBtn(\"chrony\"" in js, "with no time service it offers to install chrony")
if fails:
    raise SystemExit(f"{len(fails)} failed")
print("ALL OK")
