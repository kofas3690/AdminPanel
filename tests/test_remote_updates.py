"""Updating a server from the Servers page (6.61.0): the bridge operations updates.start and updates.job on the managed machine, the central panel following both steps in the background, roles, the typed name, the opt-in sudo rule, and the page."""
import os, sys, tempfile, json, time, re
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth, roles
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile, ipallow
paneladmin.check_totp = auth.check_totp
# a throw-away certificate to fingerprint
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
fp = os.popen(f"openssl x509 -in {d}/c.pem -noout -fingerprint -sha256").read().split("=")[1].strip().replace(":", "")
from app import app
def web(u, p, ip="203.0.113.7"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text; return c
boss, ops, eye = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234")
def start(c, pw, name="Pixel", ro=False):
    r = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": name, "read_only": ro}); return r
def phone_client(token, ip="198.51.100.9"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 5555)); c.headers.update({"Authorization": "Bearer " + token}); return c
def pair(code, ip="198.51.100.9"):
    return TestClient(app, base_url="https://testserver", client=(ip, 5555)).post("/api/mobile/pair", json={"code": code, "device": "Pixel 8"})
import fixturesave                 # 6.67.1: writes new fixtures only, never over a recorded one
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    fixturesave.save(FIX, name, r)
def mk(c, pw, ro=False, name="Pixel"):
    j = start(c, pw, name=name, ro=ro).json(); return phone_client(pair(j["code"]).json()["token"])
import mobileevents as E, alerts, reboot, store
import subprocess as SP, threading
from types import SimpleNamespace
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

# ---- on the managed machine: actions and the bridge
import actions, bridge
runs = []
def fake_run(rc=0, err="", out=""):
    def f(args):
        runs.append(args)
        if args[:2] == [actions.SYSTEMCTL, "is-active"]:
            return SimpleNamespace(returncode=0, stdout=STATE.get("active", "inactive") + "\n", stderr="")
        return SimpleNamespace(returncode=rc, stdout=out, stderr=err)
    return f
STATE = {}
def ask(op, **args):
    return bridge.handle(json.dumps({"id": 7, "op": op, "args": args}))
actions._run = fake_run(0)
r = ask("updates.start", kind="update")
check(r == {"id": 7, "ok": True, "result": True} and runs[-1] == ["sudo", "-n", "/usr/local/sbin/adminpanel-apt", "update"], f"updates.start update: only the helper, with sudo -n: {r} {runs[-1:]}")
ask("updates.start", kind="upgrade")
check(runs[-1] == ["sudo", "-n", "/usr/local/sbin/adminpanel-apt", "upgrade"], "and upgrade")
n = len(runs)
for bad in ("install", "remove nginx", "update; reboot", "", 5):
    r = ask("updates.start", kind=bad)
    check(r["ok"] is False and r["status"] == 403, f"kind {bad!r} is refused: {r}")
check(len(runs) == n, "nothing ran for a refused kind")
check(ask("updates.start", kind="update", extra=1)["status"] == 400, "an extra argument is refused")
actions._run = fake_run(3, "A job is already running")
r = ask("updates.start", kind="upgrade")
check(r["status"] == 409 and "already running" in r["error"], f"a job already running: 409: {r}")
actions._run = fake_run(1, "sudo: a password is required")
r = ask("updates.start", kind="upgrade")
check(r["status"] == 403 and "remote-updates on" in r["error"], f"no sudo rule: says how to allow it: {r}")
actions._run = fake_run(100, "E: something broke")
check(ask("updates.start", kind="update")["status"] == 500, "another failure: 500")
# updates.job reads the job's files
sd = tempfile.mkdtemp(); actions.APT_STATE = sd
actions._run = fake_run(0)
r = ask("updates.job")["result"]
check(r["id"] == "" and r["rc"] is None and r["running"] is False and r["tail"] == [], f"no job yet: {r}")
open(sd + "/apt-job.id", "w").write("123\n"); open(sd + "/apt-job.kind", "w").write("upgrade\n")
open(sd + "/apt-job.log", "w").write("".join(f"line {i}\n" for i in range(40)) + "Setting up adminpanel (6.61.0) ...\x1b[0m\n")
STATE["active"] = "active"
r = ask("updates.job")["result"]
check(r["id"] == "123" and r["kind"] == "upgrade" and r["running"] is True and r["rc"] is None and len(r["tail"]) == 15
      and r["tail"][-1] == "Setting up adminpanel (6.61.0) ...[0m", f"a running job, last 15 lines, control characters out: {r}")
STATE["active"] = "inactive"; open(sd + "/apt-job.rc", "w").write("0\n")
r = ask("updates.job")["result"]
check(r["running"] is False and r["rc"] == 0, "a finished job")

# ---- on the central panel: following both steps
import remote
remote.POLL = 0.01
remote.hosts["0123abcd"] = {"name": "debian1", "address": "10.77.0.130", "port": 22, "user": "adminpanel-remote", "key": "remote_key"}
class Machine:
    """A managed machine as the bridge shows it."""
    def __init__(s, fail_kind=None, rcs=None, unknown=False, lost=0):
        s.id, s.running, s.rc, s.kind, s.calls, s.fail_kind, s.unknown, s.lost, s.version = "1", False, 0, "", [], fail_kind, unknown, lost, "6.60.2"
        s.looks = 0
    def __call__(s, hid, op, args=None):
        s.calls.append((op, (args or {}).get("kind")))
        if s.unknown and op != "ping":
            raise remote.RemoteError(404, "unknown operation")
        if op == "updates.start":
            s.id = str(int(s.id) + 1); s.kind = args["kind"]; s.running = True; s.rc = None; s.looks = 0
            return True
        if op == "updates.job":
            if s.lost and s.running:
                s.lost -= 1; raise remote.RemoteError(502, "That server did not answer in time")
            s.looks += 1
            if s.running and s.looks >= 2:
                s.running = False; s.rc = 100 if s.kind == s.fail_kind else 0
                if s.kind == "upgrade" and s.rc == 0: s.version = "6.61.0"
            return {"id": s.id, "kind": s.kind, "running": s.running, "rc": s.rc, "tail": [f"{s.kind} line"], "busy": ""}
        if op == "ping":
            return {"app": "adminpanel-bridge", "version": s.version}
        raise AssertionError(op)
def wait_done(host="0123abcd", limit=10):
    t = time.time()
    while time.time() - t < limit:
        st = boss.get(f"/api/remote/updates?host={host}").json()
        if st.get("state") != "running":
            return st
        time.sleep(0.02)
    return st
m = Machine(); remote.call = m
check(boss.get("/api/remote/updates?host=0123abcd").json() == {"state": "none"}, "nothing yet")
r = boss.post("/api/remote/updates", json={"host": "0123abcd", "confirm": "debian"})
check(r.status_code == 400 and "debian1" in r.json()["detail"], "the name must be typed")
check(ops.post("/api/remote/updates", json={"host": "0123abcd", "confirm": "debian1"}).status_code == 403, "an operator may not start it")
check(eye.post("/api/remote/updates", json={"host": "0123abcd", "confirm": "debian1"}).status_code == 403, "a viewer may not start it")
check(boss.post("/api/remote/updates", json={"host": "ffffffff", "confirm": "x"}).status_code == 404, "an unknown machine")
r = boss.post("/api/remote/updates", json={"host": "0123abcd", "confirm": " Debian1 "})
check(r.status_code == 200 and "Updating debian1" in r.json()["message"], f"started: {r.text}")
r2 = boss.post("/api/remote/updates", json={"host": "0123abcd", "confirm": "debian1"})
check(r2.status_code == 409 or wait_done() and True, "a second start while running: refused (or it had already finished)")
st = wait_done()
check(st["state"] == "done" and st["version"] == "6.61.0", f"done, with the new version: {st}")
ops_seq = [c for c in m.calls if c[0] != "updates.job"]
# 7.9.15: when the first run had already finished, the second start above really ran (both answers are right there),
# so the same three steps come twice; on a fast machine that happened and this check failed
once = [("updates.start", "update"), ("updates.start", "upgrade"), ("ping", None)]
check(ops_seq == once * (1 if r2.status_code == 409 else 2), f"refresh, then install, then ask the version: {ops_seq}")
check(ops.get("/api/remote/updates?host=0123abcd").json()["state"] == "done", "an operator may look")
EV = lambda: E.q("SELECT type, severity, title, detail FROM events WHERE type LIKE 'fleet_update_%' ORDER BY seq")
def wait_event(etype, after=0, limit=10):
    """7.9.79: the job is marked finished a moment before its alert is recorded (the same thread, one step later), so on
    a slow machine the alert could still be missing when the test looked; wait for it as wait_done() waits for the job."""
    t = time.time()
    while time.time() - t < limit:
        ev = EV()
        if len(ev) > after and ev[-1][0] == etype:
            return ev
        time.sleep(0.02)
    return EV()
ev = wait_event("fleet_update_done")
check(ev and ev[-1][:3] == ("fleet_update_done", "ok", "debian1 updated to AdminPanel 6.61.0") and "boss" in ev[-1][3], f"6.62.2: an ok alert names the server and version: {ev[-1:]}")
m = Machine(fail_kind="upgrade"); remote.call = m
n_before = len(EV())
boss.post("/api/remote/updates", json={"host": "0123abcd", "confirm": "debian1"})
st = wait_done()
check(st["state"] == "failed" and "Installing the updates failed" in st["error"] and "exit status 100" in st["error"] and st["tail"] == ["upgrade line"], f"a failed upgrade: said, with its last lines: {st}")
ev = wait_event("fleet_update_failed", n_before)
check(ev[-1][:3] == ("fleet_update_failed", "warning", "Updating debian1 failed") and "exit status 100" in ev[-1][3], f"6.62.2: a warning alert with the reason: {ev[-1:]}")
m = Machine(fail_kind="update"); remote.call = m
boss.post("/api/remote/updates", json={"host": "0123abcd", "confirm": "debian1"})
st = wait_done()
check(st["state"] == "failed" and "Refreshing the package lists failed" in st["error"] and ("updates.start", "upgrade") not in m.calls, "a failed refresh: the install is not started")
m = Machine(unknown=True); remote.call = m
boss.post("/api/remote/updates", json={"host": "0123abcd", "confirm": "debian1"})
st = wait_done()
check(st["state"] == "failed" and "older AdminPanel (before 6.61.0)" in st["error"], f"an older machine: says to update it once by hand: {st}")
m = Machine(lost=3); remote.call = m
boss.post("/api/remote/updates", json={"host": "0123abcd", "confirm": "debian1"})
st = wait_done()
check(st["state"] == "done", f"a few looks without an answer (the machine busy) are waited through: {st}")
remote.LOST_LIMIT = 3
m = Machine(lost=50); remote.call = m
boss.post("/api/remote/updates", json={"host": "0123abcd", "confirm": "debian1"})
st = wait_done()
check(st["state"] == "failed" and "Lost contact" in st["error"], f"no answer for long: failed, saying it may still run: {st}")
remote.LOST_LIMIT = 24

# ---- 6.62.1: update all behind, one after another
remote.hosts["4567cdef"] = {"name": "hub", "address": "10.77.0.1", "port": 22, "user": "adminpanel-remote", "key": "remote_key"}
remote.hosts["89abcdef"] = {"name": "member", "address": "10.77.0.129", "port": 22, "user": "adminpanel-remote", "key": "remote_key"}
machines = {}
def many(hid, op, args=None):
    return machines[hid](hid, op, args)
def wait_batch(limit=10):
    t = time.time()
    while time.time() - t < limit:
        b = boss.get("/api/remote/updates/all").json()
        if b.get("state") != "running":
            return b
        time.sleep(0.02)
    return b
remote.call = many
machines.update({"0123abcd": Machine(), "4567cdef": Machine(), "89abcdef": Machine()})
ALL = ["0123abcd", "4567cdef", "89abcdef"]
check(boss.post("/api/remote/updates/all", json={"hosts": ALL, "confirm": "yes"}).status_code == 400, "update all must be typed")
check(ops.post("/api/remote/updates/all", json={"hosts": ALL, "confirm": "update all"}).status_code == 403, "an operator may not start it")
check(boss.post("/api/remote/updates/all", json={"hosts": ["0123abcd", "nope"], "confirm": "update all"}).status_code == 404, "an unknown machine: refused before anything")
check(boss.post("/api/remote/updates/all", json={"hosts": [], "confirm": "update all"}).status_code == 400, "no machines")
r = boss.post("/api/remote/updates/all", json={"hosts": ALL + ["0123abcd"], "confirm": " Update All "})
check(r.status_code == 200 and "3 machines" in r.json()["message"], f"started, a repeat counted once: {r.text}")
b = wait_batch()
check(b["state"] == "finished" and b["note"] == "All 3 updated." and b["names"] == ["debian1", "hub", "member"], f"all three, in order: {b}")
check(all(machines[h].version == "6.61.0" for h in ALL) and all(boss.get(f"/api/remote/updates?host={h}").json()["state"] == "done" for h in ALL), "each one done")
# the second fails: the third is not started
machines.update({"0123abcd": Machine(), "4567cdef": Machine(fail_kind="upgrade"), "89abcdef": Machine()})
boss.post("/api/remote/updates/all", json={"hosts": ALL, "confirm": "update all"})
b = wait_batch()
check(b["state"] == "finished" and b["note"].startswith("hub: Installing the updates failed") and "the others were not started" in b["note"], f"stops at the first failure: {b['note']}")
check(machines["89abcdef"].calls == [], "the one after it was never touched")
# stop after this server
machines.update({"0123abcd": Machine(), "4567cdef": Machine(), "89abcdef": Machine()})
remote.POLL = 0.05
boss.post("/api/remote/updates/all", json={"hosts": ALL, "confirm": "update all"})
r = ops.post("/api/remote/updates/all/stop")
check(r.status_code == 403, "an operator may not stop it either")
r = boss.post("/api/remote/updates/all/stop")
check(r.status_code == 200, f"stop: {r.text}")
b = wait_batch()
check(b["note"] == "Stopped after 1 of 3." and machines["4567cdef"].calls == [] and machines["0123abcd"].version == "6.61.0", f"the current one finishes, no further one starts: {b}")
remote.POLL = 0.01
check(boss.post("/api/remote/updates/all/stop").status_code == 409, "stop with nothing running: 409")
# one already being updated on its own: refused
machines["0123abcd"] = Machine(); machines["0123abcd"].hold = True
remote._jobs["0123abcd"] = {"state": "running"}
r = boss.post("/api/remote/updates/all", json={"hosts": ALL, "confirm": "update all"})
check(r.status_code == 409 and "debian1" in r.text, f"one is being updated already: 409: {r.text}")
remote._jobs["0123abcd"] = {"state": "done"}
remote.call = Machine()

# ---- 6.63.0: the machine says whether the central panel may update it (sudo -l, runs nothing)
actions._run = fake_run(0)
runs.clear()
r = ask("updates.job")["result"]
check(r["allowed"] is True and ["sudo", "-n", "-l", "/usr/local/sbin/adminpanel-apt", "upgrade"] in runs, f"allowed: asked with sudo -n -l: {runs}")
actions._run = fake_run(1, "sudo: a password is required")
check(ask("updates.job")["result"]["allowed"] is False, "not allowed")

# ---- 6.63.0: on a schedule
import fleet
S = "/api/remote/updates/schedule"
check(boss.get(S).json()["enabled"] is False and boss.get(S).json()["next"] is None, "off at first")
check(boss.put(S, json={"enabled": True, "day": "funday", "time": "03:00"}).status_code == 400, "an unknown day")
check(boss.put(S, json={"enabled": True, "day": "sun", "time": "25:00"}).status_code == 400 and boss.put(S, json={"enabled": True, "day": "sun", "time": "3am"}).status_code == 400, "a bad time")
check(ops.put(S, json={"enabled": True, "day": "sun", "time": "03:00"}).status_code == 403, "an operator may not set it")
j = boss.put(S, json={"enabled": True, "day": "daily", "time": "03:00"}).json()
check(j["enabled"] and j["day"] == "daily" and j["time"] == "03:00" and isinstance(j["next"], int) and j["next"] > time.time(), f"set: every day at 03:00: {j}")
# due() at the slot, within 30 minutes after, not twice, not outside
def at(y, mo, d, h, mi):
    return time.mktime((y, mo, d, h, mi, 0, 0, 0, -1))
remote.schedule["slot"] = ""
check(remote.due(at(2026, 12, 6, 2, 59)) is None, "a minute before: not due")
check(remote.due(at(2026, 12, 6, 3, 0)) == "2026-12-06 03:00" and remote.due(at(2026, 12, 6, 3, 29)) == "2026-12-06 03:00", "at 03:00 and until 03:29: due")
check(remote.due(at(2026, 12, 6, 3, 30)) is None, "after 30 minutes: missed")
remote.schedule["slot"] = "2026-12-06 03:00"
check(remote.due(at(2026, 12, 6, 3, 5)) is None and remote.due(at(2026, 12, 7, 3, 1)) == "2026-12-07 03:00", "once per slot; the next day again")
boss.put(S, json={"enabled": True, "day": "sun", "time": "03:00"})
check(remote.due(at(2026, 12, 7, 3, 1)) is None and remote.due(at(2026, 12, 13, 3, 1)) == "2026-12-13 03:00", "a weekday: only that day (13 Dec 2026 is a Sunday)")
boss.put(S, json={"enabled": False, "day": "sun", "time": "03:00"})
check(remote.due(at(2026, 12, 13, 3, 1)) is None and boss.get(S).json()["next"] is None, "off: never due")
# run_scheduled: behind + on the remote list + allowed are updated; the rest are left out and named
remote.hosts["4567cdef"] = {"name": "hub", "address": "10.77.0.1", "port": 22, "user": "adminpanel-remote", "key": "remote_key"}
remote.hosts["89abcdef"] = {"name": "member", "address": "10.77.0.129", "port": 22, "user": "adminpanel-remote", "key": "remote_key"}
fleet.list_hosts = lambda user: {"hosts": [
    {"name": "debian1", "behind": True, "remote": "0123abcd"}, {"name": "hub", "behind": True, "remote": "4567cdef"},
    {"name": "member", "behind": True, "remote": "89abcdef"}, {"name": "uptodate", "behind": False, "remote": "x"},
    {"name": "noremote", "behind": True, "remote": ""}]}
class M2(Machine):
    def __init__(s, allowed=True, down=False, **k):
        super().__init__(**k); s.allowed, s.down = allowed, down
    def __call__(s, hid, op, args=None):
        if s.down:
            raise remote.RemoteError(502, "That server did not answer in time")
        r = super().__call__(hid, op, args)
        if op == "updates.job" and s.allowed is not None:
            r = {**r, "allowed": s.allowed}
        return r
machines.update({"0123abcd": M2(), "4567cdef": M2(allowed=False), "89abcdef": M2(down=True)})
remote.call = many
remote._batch.clear(); remote._batch.update(state="none")
for h in ("0123abcd", "4567cdef", "89abcdef"):
    remote._jobs[h] = {"state": "done"}
n_sched = len(EV())
remote.run_scheduled("2026-12-13 03:00")
b = wait_batch()
last = boss.get(S).json()["last"]
check(b["state"] == "finished" and b["names"] == ["debian1"] and b.get("scheduled") is True and b["by"] == "schedule", f"only the allowed one is updated: {b}")
check(last["slot"] == "2026-12-13 03:00" and last["count"] == 1 and "Started: debian1." in last["note"] and "hub (not allowed there" in last["note"] and "member (did not answer" in last["note"], f"the others are named: {last}")
check(remote.schedule.get("slot") == "2026-12-13 03:00", "the slot is marked run")
ev = wait_event("fleet_update_done", n_sched)             # 7.9.79: the alert comes a moment after the job ends
check(ev[-1][0] == "fleet_update_done" and "(on schedule)" in ev[-1][3], f"the result alert says it ran on schedule: {ev[-1:]}")
# a machine older than 6.63.0 (no "allowed" in its answer) is named as such
machines.update({"0123abcd": M2(allowed=None), "4567cdef": M2(allowed=False), "89abcdef": M2(allowed=False)})
remote.run_scheduled("2026-12-14 03:00")
check("debian1 (its AdminPanel is older than 6.63.0" in boss.get(S).json()["last"]["note"], "an older machine: said why")
# nothing allowed: one warning, nothing started
machines.update({"0123abcd": M2(allowed=False), "4567cdef": M2(allowed=False), "89abcdef": M2(allowed=False)})
remote.run_scheduled("2026-12-20 03:00")
last = boss.get(S).json()["last"]
ev = E.q("SELECT type, title FROM events ORDER BY seq DESC LIMIT 1")
check(last["count"] == 0 and last["note"].startswith("Nothing to update") and ev[0] == ("fleet_update_skipped", "Scheduled update: nothing was updated"), f"none allowed: {last} {ev}")
# nothing behind: quiet
fleet.list_hosts = lambda user: {"hosts": [{"name": "uptodate", "behind": False, "remote": "x"}]}
n = len(E.q("SELECT seq FROM events"))
remote.run_scheduled("2026-12-27 03:00")
check(boss.get(S).json()["last"]["note"] == "Nothing to update: no server here is behind and allowed." and len(E.q("SELECT seq FROM events")) == n, "nothing behind: no alert")
check("_remote.start_schedule()" in open("app.py").read(), "the panel starts the schedule")
js = open("static/page/fleet.js").read()
check("/api/remote/updates/schedule" in js and 'id="schedbox"' in open("static/fleet.html").read(), "the page has the schedule")
import importlib; importlib.reload(fleet)

# ---- the Servers page knows which servers it can update
import fleet
fleet.hosts["f1"] = {"name": "debian1", "url": "https://10.77.0.130:8443", "fp": "ab" * 32, "by": "boss", "added": 1}
fleet.hosts["f2"] = {"name": "other", "url": "https://other.example:8443", "fp": "cd" * 32, "by": "boss", "added": 1}
check(fleet.remote_match("https://10.77.0.130:8443") == "0123abcd" and fleet.remote_match("https://other.example") == "", "a fleet server matches the remote machine with its address")
fleet.status_of = lambda hid, rec, fresh=False: {"status": "up", "version": "6.60.2" if hid == "f1" else "6.61.0", "error": ""}
j = boss.get("/api/fleet/hosts").json()
row = {h["name"]: h for h in j["hosts"]}
check(row["debian1"]["remote"] == "0123abcd" and row["debian1"]["behind"] and row["other"]["remote"] == "", f"the list says which can be updated: {row}")

# ---- the opt-in sudo rule
setup = open("packaging/files/usr/sbin/adminpanel-setup").read()
m2 = re.search(r"printf '(# Installed by: adminpanel-setup remote-updates on[^']*)' \"\$REMOTE_USER\"", setup)
check(m2 is not None, "remote-updates on writes one rule")
if m2:
    rule = m2.group(1).replace("\\n", "\n").replace("%s", "adminpanel-remote")
    check(rule.splitlines()[1] == "adminpanel-remote ALL=(root) NOPASSWD: /usr/local/sbin/adminpanel-apt update, /usr/local/sbin/adminpanel-apt upgrade", f"only update and upgrade: {rule}")
    vis = "/usr/sbin/visudo" if os.path.exists("/usr/sbin/visudo") else None
    if vis:
        f = d + "/rule"; open(f, "w").write(rule)
        check(SP.run([vis, "-cf", f], capture_output=True).returncode == 0, "the rule passes visudo")
check("remote-updates) step_remote_updates" in setup and 'rm -f "/etc/sudoers.d/$REMOTE_USER" "$REMOTE_APT_RULE"' in setup, "remote-disable removes it too")
check("adminpanel-remote-apt" in open("packaging/debian/postrm").read(), "removing the package removes it")
check("adminpanel-remote-apt" not in " ".join(os.listdir("packaging/files/usr/share/adminpanel/sudoers")), "it is never installed by the package itself (off until switched on)")
js = open("static/page/fleet.js").read()
check("/api/remote/updates" in js and "Type its name" in js and "innerHTML" not in js, "the page: typed name, text only")
check("/api/remote/updates/all" in js and "Type update all to confirm" in js and 'id="updall"' in open("static/fleet.html").read(), "the page: update all behind")
print("\n".join(fails) if fails else "remote updates ok")
sys.exit(1 if fails else 0)
