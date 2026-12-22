"""Update this server from the phone (6.62.0): POST and GET /api/mobile/v1/panel-update/run and the new fields of GET /panel-update. The update job is simulated: the helper, its files and systemd are stand-ins."""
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
import json as J, subprocess as SP, urllib.request as UR
import updatecheck as U
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

import mobileselfupdate as M, mobileapprovals, updates, fleet
M.POLL = 0.01
fleet.own_version = lambda: "6.61.0"
pa = mk(boss, "Boss!pass123"); po = mk(ops, "Ops!pass1234", name="Ops phone"); pv = mk(eye, "Eye!pass1234", name="Viewer phone"); pro = mk(boss, "Boss!pass123", ro=True, name="Look only")
HOST = M.host()
class Job:
    """The server's update job, as its files and systemd show it."""
    def __init__(s, fail=None, hold=2):
        s.files, s.active, s.fail, s.hold, s.looks, s.kinds = {}, False, fail, hold, 0, []
    def start(s, kind, request, user):
        if s.active:
            raise M.HTTPException(409, "A job is already running")
        s.kinds.append(kind)
        s.files = {"apt-job.id": str(len(s.kinds)), "apt-job.kind": kind}
        s.active, s.looks = True, 0
        return {"id": s.files["apt-job.id"]}
    def read(s, name):
        return s.files.get(name, "")
    def unit_active(s):
        if s.active:
            s.looks += 1
            if s.looks > s.hold:
                s.active = False
                s.files["apt-job.rc"] = "100" if s.fail == s.files["apt-job.kind"] else "0"
        return s.active
def use(job):
    updates.start, updates.read, updates.unit_active = job.start, job.read, job.unit_active
    updates.read_log = lambda: [f"{job.files.get('apt-job.kind', '')} line {i}" for i in range(20)]
def follow(c, limit=5):
    t = time.time()
    while time.time() - t < limit:
        st = c.get("/api/mobile/v1/panel-update/run").json()["data"]
        if st["state"] != "running":
            return st
        time.sleep(0.02)
    return st
K = [0]
def key():
    K[0] += 1; return {"Idempotency-Key": f"selfupd-{K[0]:04d}-x"}
def run(c, confirm, headers=None):
    return c.post("/api/mobile/v1/panel-update/run", json={"confirm": confirm}, headers=headers or key())

job = Job(); use(job)
mobileapprovals.required = lambda a: False
j = pa.get("/api/mobile/v1/panel-update").json()["data"]
check(j["host"] == HOST and j["can_update"] is True and j["needs_approval"] is False and j["run"] == {"state": "none"}, f"GET /panel-update tells the phone it may update: {j}")
check(pv.get("/api/mobile/v1/panel-update").json()["data"]["can_update"] is False and pro.get("/api/mobile/v1/panel-update").json()["data"]["can_update"] is False, "a viewer's or read-only phone may not")
check(run(pv, HOST).status_code == 403 and run(pro, HOST).status_code == 403, "and is refused")
check(run(pa, "wrong").status_code == 400, "the name must be typed")
check(pa.post("/api/mobile/v1/panel-update/run", json={"confirm": HOST}).status_code == 400, "an Idempotency-Key is required")
r = run(po, " " + HOST.upper() + " ")
check(r.status_code == 202 and r.json()["data"]["started"] is True, f"an operator's phone starts it: {r.text}")
check(run(pa, HOST).status_code == 409, "a second start while it runs: 409")
st = follow(pa)
check(st["state"] == "done" and st["from"] == "6.61.0" and st["by"] == "ops" and st["words"] == "Done" and st["tail"] == [], f"done: {st}")
check(job.kinds == ["update", "upgrade"], f"refresh, then install: {job.kinds}")
import mobileevents as EVM
EV = lambda: EVM.q("SELECT type, severity, title, detail, screen FROM events WHERE type LIKE 'self_update_%' ORDER BY seq")
ev = EV()
check(len(ev) == 1 and ev[0][:2] == ("self_update_done", "ok") and ev[0][2] == f"{HOST} updated to AdminPanel 6.61.0" and "ops" in ev[0][3] and ev[0][4] == "updates",
      f"6.62.2: one ok alert, opening Updates: {ev}")
follow(pa)
check(len(EV()) == 1, "told once, not on every look")
check(pa.get("/api/mobile/v1/panel-update").json()["data"]["run"]["state"] == "done", "GET /panel-update shows the result too")
save("panel_update_run_662", pa.get("/api/mobile/v1/panel-update"))         # a finished update, for the app's tests

# replay: the same key does not start it again
job = Job(); use(job); h = key()
r1 = run(pa, HOST, h); follow(pa)
r2 = run(pa, HOST, h)
check(r1.status_code == 202 and r2.status_code == 202 and r2.headers.get("Idempotent-Replay") == "true" and job.kinds == ["update", "upgrade"], "the same Idempotency-Key replays, nothing runs twice")

# a failed refresh installs nothing
job = Job(fail="update"); use(job)
run(pa, HOST); st = follow(pa)
check(st["state"] == "failed" and "Nothing was installed" in st["error"] and job.kinds == ["update"] and len(st["tail"]) == 15, f"a failed refresh: {st}")
ev = EV()
check(ev[-1][:2] == ("self_update_failed", "warning") and "Nothing was installed" in ev[-1][3], f"6.62.2: a warning alert with the reason: {ev[-1:]}")
# a failed install
job = Job(fail="upgrade"); use(job)
run(pa, HOST); st = follow(pa)
check(st["state"] == "failed" and "exit status 100" in st["error"] and job.kinds == ["update", "upgrade"], f"a failed install: {st}")
# a job already running on the server
job = Job(); use(job); job.active = True; job.hold = 10 ** 6
r = run(pa, HOST)
check(r.status_code == 409 and M.view()["state"] != "running", f"an update job already running there: 409, nothing recorded as running: {r.text}")

# the panel restarts during the install (AdminPanel is being upgraded): the result is read from the job's files later
job = Job(hold=10 ** 6); use(job)
run(pa, HOST)
t = time.time()
while time.time() - t < 15 and not (job.kinds == ["update"] and job.active):
    time.sleep(0.01)
job.active = False; job.files["apt-job.rc"] = "0"; job.hold = 10 ** 6    # the refresh ends
# 7.9.68: wait for the step to be recorded, not only for the install to start; the record comes a moment after the start,
# and on a slower machine the check could come between the two (it failed so in a release check)
t = time.time()
while time.time() - t < 15 and not (job.kinds == ["update", "upgrade"] and M.view().get("step") == "upgrade"):
    time.sleep(0.01)
check(M.view()["state"] == "running" and M.view()["step"] == "upgrade", "installing")
M._thread[0] = None                                      # as after a restart: no thread here any more
fleet.own_version = lambda: "6.62.0"
job.active = False; job.files["apt-job.rc"] = "0"
n0 = len(EV())
EVM._sweep_selfupdate()                                  # nobody asks: the event check finishes it
check(len(EV()) == n0 + 1 and EV()[-1][2] == f"{HOST} updated to AdminPanel 6.62.0", f"6.62.2: after the restart the event check records the result: {EV()[-1:]}")
st = pa.get("/api/mobile/v1/panel-update/run").json()["data"]
check(st["state"] == "done" and st["from"] == "6.61.0" and st["version"] == "6.62.0", f"after the restart: done, with the new version: {st}")
check(len(EV()) == n0 + 1, "and not twice")
check("_sweep_selfupdate()" in open("mobileevents.py").read().split("def sweep")[1].split("\ndef ")[0], "the event check runs it")

# a restart during the refresh: said, nothing installed
job = Job(hold=10 ** 6); use(job)
M.POLL = 1.5
run(pa, HOST); time.sleep(0.1)
t0 = M._thread[0]; M._thread[0] = None                  # as after a restart: the follower is gone
job.active = False; job.files["apt-job.rc"] = "0"
st = pa.get("/api/mobile/v1/panel-update/run").json()["data"]
check(st["state"] == "failed" and ("nothing was installed" in st["error"].lower()), f"a restart during the refresh: {st}")
updates.start = lambda *a: (_ for _ in ()).throw(M.HTTPException(409, "x"))   # let the old follower end quietly
t0.join(5); M.POLL = 0.01

# approval-only for phones: refused here, the phone is told to ask
mobileapprovals.required = lambda a: True
j = po.get("/api/mobile/v1/panel-update").json()["data"]
check(j["can_update"] is False and j["needs_approval"] is True, f"approval needed: {j}")
r = run(po, HOST)
check(r.status_code == 403 and "needs an approval" in r.text, f"refused with the reason: {r.text}")
mobileapprovals.required = lambda a: False

caps = pa.get("/api/mobile/v1/capabilities").json()["data"]
check(caps["features"].get("panel_update_run") is True, "features.panel_update_run")
check(pv.get("/api/mobile/v1/panel-update/run").status_code == 200, "a viewer may look at it")
print("\n".join(fails) if fails else "phone self-update ok")
sys.exit(1 if fails else 0)
