"""7.9.30: the runs of a container on a schedule on the phone. GET /api/mobile/v1/containers/{id}/runs and
/containers/{id}/runs/{run} (anyone who may view), from the helper's runs and runlog (7.9.29); what one run wrote is
cut to its last 500 lines of 500 characters for the phone. Fixtures for app 0.60.0."""
import os, sys, tempfile, json
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
from app import app
def web(u, p, ip="203.0.113.7"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text; return c
boss, ops, eye = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234")
def phone_client(token, ip="198.51.100.9"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 5555)); c.headers.update({"Authorization": "Bearer " + token}); return c
def mk(c, pw, ro=False, name="Pixel"):
    j = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": name, "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel 8"}).json()["token"]
    return phone_client(t)
import fixturesave
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    fixturesave.save(FIX, name, r)
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)


import containers
A_, B_ = "a" * 64, "b" * 64
R1, R2, R3 = "1" * 32, "2" * 32, "3" * 32
T = 1_800_000_000
RUNS = [{"run": R3, "start": T + 172800, "end": T + 172802, "seconds": 2, "status": "running", "exit_code": None, "signal": "", "reason": "", "lines": 1},
        {"run": R2, "start": T + 86400, "end": T + 86402, "seconds": 2, "status": "failed", "exit_code": 2, "signal": "", "reason": "exit-code", "lines": 1},
        {"run": R1, "start": T, "end": T + 40, "seconds": 40, "status": "ok", "exit_code": None, "signal": "", "reason": "", "lines": 3}]
LOG = {R2: [{"t": T + 86400.12, "text": "Starting ap-nightly.service - AdminPanel scheduled run of the container nightly...", "systemd": True},
            {"t": T + 86401.5, "text": "error: /data is not mounted", "systemd": False},
            {"t": T + 86402.0, "text": "ap-nightly.service: Main process exited, code=exited, status=2/INVALIDARGUMENT", "systemd": True},
            {"t": T + 86402.0, "text": "ap-nightly.service: Failed with result 'exit-code'.", "systemd": True}],
       R1: [{"t": T + i, "text": ("line %d " % i) + "x" * 900, "systemd": False} for i in range(700)]}
asked = []
class R:
    def __init__(self, out): self.stdout = out
def fake_run(*args, timeout=100):
    asked.append(args)
    if args[0] == "runs":
        if args[1] == B_:
            from fastapi import HTTPException
            raise HTTPException(400, "This container does not run on a schedule.")
        return R(json.dumps({"name": "nightly", "unit": "ap-nightly.service", "runs": RUNS}))
    if args[0] == "runlog":
        if args[2] not in LOG:
            from fastapi import HTTPException
            raise HTTPException(400, "The journal has nothing of that run (it may be older than the journal keeps).")
        lines = LOG[args[2]]
        return R(json.dumps({"name": "nightly", "run": next(x for x in RUNS if x["run"] == args[2]), "lines": lines, "cut": 1500 if args[2] == R1 else 0}))
    raise AssertionError(args)
containers.run = fake_run

eye_ph, ro_ph, boss_ph = mk(eye, "Eye!pass1234"), mk(boss, "Boss!pass123", ro=True, name="RO"), mk(boss, "Boss!pass123")
cap = eye_ph.get("/api/mobile/v1/capabilities"); save("capabilities_container_runs_7930", cap)
check(cap.json()["data"]["features"]["container_runs"] is True, "the feature")
r = eye_ph.get(f"/api/mobile/v1/containers/{A_}/runs"); save("container_runs_7930", r)
d = r.json()["data"]
check(r.status_code == 200 and d["name"] == "nightly" and [x["status"] for x in d["runs"]] == ["running", "failed", "ok"] and asked[-1] == ("runs", A_),
      f"a viewer reads the runs, newest first: {r.status_code} {r.text[:200]}")
check(ro_ph.get(f"/api/mobile/v1/containers/{A_}/runs").status_code == 200, "a read-only phone too")
r = eye_ph.get(f"/api/mobile/v1/containers/{A_}/runs/{R2}"); save("container_runlog_failed_7930", r)
d = r.json()["data"]
check(r.status_code == 200 and d["run"]["exit_code"] == 2 and [x["systemd"] for x in d["lines"]] == [True, False, True, True] and d["cut"] == 0
      and asked[-1] == ("runlog", A_, R2), f"one run's lines, systemd's marked: {r.text[:200]}")
r = eye_ph.get(f"/api/mobile/v1/containers/{A_}/runs/{R1}"); save("container_runlog_long_7930", r)
d = r.json()["data"]
check(len(d["lines"]) == 500 and d["lines"][-1]["text"].startswith("line 699 ") and max(len(x["text"]) for x in d["lines"]) == 500 and d["cut"] == 1500 + 200,
      f"a long run: the last 500 lines of 500 characters, and how many were left out: {len(d['lines'])} {d['cut']}")
r = eye_ph.get(f"/api/mobile/v1/containers/{A_}/runs/{'9' * 32}"); save("container_runlog_gone_7930", r)
check(r.status_code == 400 and "older than the journal keeps" in r.text, "a run the journal no longer has: 400 with why")
r = eye_ph.get(f"/api/mobile/v1/containers/{B_}/runs"); save("container_runs_none_7930", r)
check(r.status_code == 400 and "does not run on a schedule" in r.text, "a container without a schedule: 400")
check(eye_ph.get(f"/api/mobile/v1/containers/{A_}/runs/../x").status_code in (400, 404), "not a run: refused")
check(eye_ph.get(f"/api/mobile/v1/containers/{A_}/runs/{'Z' * 32}").status_code == 400, "not a run id: 400")
check(eye_ph.get("/api/mobile/v1/containers/nope/runs").status_code == 400, "not a container id: 400")
doc = open("docs/mobile-api-v1.md").read()
check("GET /containers/{id}/runs` (7.9.30" in doc and "- `runs` (7.9.30)" in doc, "the contract, section 35")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
