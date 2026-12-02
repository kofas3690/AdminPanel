"""Restarting another server's network time from the Servers page (6.68.0): the bridge operations clock.info and
clock.resync on the managed machine (only the time helper's "resync", only when `remote-clock on` allowed it), the
central panel's routes (administrators only), the audit log, the setup command, the package and the page."""
import os, sys, tempfile, json, subprocess
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from types import SimpleNamespace
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

# ---- on the managed machine
import actions, bridge, clockhealth
SLOW = {"available": True, "ntp": True, "synced": False, "service": "chrony", "rtc_offset": -18332, "sources": {"usable": 0, "total": 5},
        "problem": "far", "title": "The clock is 5.1 hours behind the hardware clock and not synchronized", "hint": "Sign-in codes fail..."}
GOOD = dict(SLOW, synced=True, rtc_offset=0, sources={"usable": 1, "total": 5}, problem="", title="", hint="")
NOW = [SLOW]
clockhealth.info = lambda now=None: NOW[0]
ALLOWED = [False]
runs = []
def fake_run(args):
    runs.append(args)
    if args[:3] == ["sudo", "-n", "-l"]:
        return SimpleNamespace(returncode=0 if ALLOWED[0] else 1, stdout="", stderr="")
    return SimpleNamespace(returncode=0, stdout="", stderr="")
actions._run = fake_run
def fake_sub(args, **kw):
    runs.append(args)
    if not ALLOWED[0]:
        return SimpleNamespace(returncode=1, stdout="", stderr="sudo: a password is required\n")
    NOW[0] = GOOD
    return SimpleNamespace(returncode=0, stdout="", stderr="")
actions.subprocess = SimpleNamespace(run=fake_sub, TimeoutExpired=subprocess.TimeoutExpired)
def ask(op, **args):
    return bridge.handle(json.dumps({"id": 3, "op": op, "args": args}))

r = ask("clock.info")
check(r["ok"] and r["result"]["problem"] == "far" and r["result"]["allowed"] is False and r["result"]["sources"] == {"usable": 0, "total": 5}, f"clock.info: {r}")
check(runs[-1] == ["sudo", "-n", "-l", "/usr/local/sbin/adminpanel-time", "resync"], f"whether it is allowed: only asked: {runs[-1]}")
r = ask("clock.resync")
check(not r["ok"] and r["status"] == 403 and "remote-clock on" in r["error"], f"not allowed yet: says how: {r}")
ALLOWED[0] = True
r = ask("clock.resync")
check(r["ok"] and r["result"]["synced"] and r["result"]["allowed"] and ["sudo", "-n", "/usr/local/sbin/adminpanel-time", "resync"] in runs, f"allowed: resync, then the new state: {r}")
check(ask("clock.resync", how="from-rtc")["status"] == 400, "no arguments accepted")
check("from-rtc" not in open("actions.py").read().split("TIME_HELPER = ")[1].split("def clock_resync")[1], "setting the clock from the hardware clock is never offered over the bridge")

# ---- on the central panel
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, ops = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234")
import remote, fleet, audit as A
hid = remote.add_host("debian1", "10.77.0.130")
CALLS = []
MODE = ["ok"]
def fake_call(host, op, args=None, wait=None):
    CALLS.append((host, op, wait))
    if MODE[0] == "old":
        raise remote.RemoteError(404, "unknown operation")
    if MODE[0] == "denied":
        raise remote.RemoteError(403, "That machine does not let a central panel restart its network time. Run 'sudo adminpanel-setup remote-clock on' there to allow it.")
    return bridge.handle(json.dumps({"id": 1, "op": op}))["result"]
remote.call = fake_call
NOW[0] = SLOW
r = ops.get(f"/api/remote/clock?host={hid}")
check(r.status_code == 200 and r.json()["problem"] == "far", f"an operator may look: {r.text[:200]}")
check(ops.post("/api/remote/clock/resync", json={"host": hid}).status_code == 403 and len(CALLS) == 1, "an operator may not restart it")
r = boss.post("/api/remote/clock/resync", json={"host": hid})
j = r.json()
check(r.status_code == 200 and j["clock"]["synced"] and "debian1: network time restarted and the clock is synchronized." == j["message"]
      and CALLS[-1] == (hid, "clock.resync", 60), f"an administrator restarts it, waiting up to 60 seconds: {r.text[:300]} {CALLS[-1]}")
MODE[0] = "denied"
r = boss.post("/api/remote/clock/resync", json={"host": hid})
check(r.status_code == 403 and "remote-clock on" in r.json()["detail"], f"not allowed there: the way to allow it: {r.text[:200]}")
MODE[0] = "old"
r = boss.post("/api/remote/clock/resync", json={"host": hid})
check(r.status_code == 409 and "before 6.68.0" in r.json()["detail"], f"an older machine: update it first: {r.text[:200]}")
check(boss.get(f"/api/remote/clock?host={hid}").status_code == 409, "looking at an older machine: 409")
check(boss.post("/api/remote/clock/resync", json={"host": "zzzz"}).status_code in (400, 404), "an unknown host is refused")
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "remote_clock_resync"]
check([x["ok"] for x in rows] == [True, False, False] and all(x.get("host_name") == "debian1" for x in rows), f"each try is audited: {rows}")

# the cached look of its Servers-page entry is dropped, so the page shows the new difference
fleet.hosts["a1b2c3d4"] = {"name": "debian1", "url": "https://10.77.0.130:8443/", "fp": "x", "by": "boss", "added": 1}
fleet._cache["a1b2c3d4"] = (0, {"status": "up"}, "x")
fleet.forget_remote(hid)
check("a1b2c3d4" not in fleet._cache, "forget_remote drops the cached look")

# ---- setup, sudo, package, page
setup = open("packaging/files/usr/sbin/adminpanel-setup").read()
check("remote-clock)   step_remote_clock" in setup and "NOPASSWD: /usr/local/sbin/adminpanel-time resync\\n" in setup and '"$REMOTE_CLOCK_RULE"' in setup.split("step_remote_disable()")[1][:300]
      and "remote-clock on|off|show" in setup.split("set -euo")[0], "adminpanel-setup remote-clock on|off|show; remote-disable removes it; in the help")
rule = "adminpanel-remote ALL=(root) NOPASSWD: /usr/local/sbin/adminpanel-time resync\n"
vis = "/usr/sbin/visudo" if os.path.exists("/usr/sbin/visudo") else None
if vis:
    f = os.path.join(d, "rule"); open(f, "w").write(rule)
    check(subprocess.run([vis, "-cf", f], capture_output=True).returncode == 0, "the sudo rule parses")
check("adminpanel-remote-clock" in open("packaging/debian/postrm").read(), "removing the package removes the rule")
check("for m in bridge actions clockhealth;" in open("packaging/build.sh").read(), "clockhealth.py goes next to the bridge")
js = open("static/page/fleet.js").read()
check("/api/remote/clock/resync" in js and "Restart network time" in js and "innerHTML" not in js, "the Servers page has the button, text only")
check(bridge.OPS["clock.resync"][1] == () and bridge.OPS["clock.info"][1] == (), "the bridge takes no arguments for either")
print("\n".join(fails) if fails else "remote clock ok")
sys.exit(1 if fails else 0)
