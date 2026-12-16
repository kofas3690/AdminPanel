"""7.9.37: a job's time limit and retries (7.9.34) on the phone. The schedule on the list rows and the details carries
timeout, retries, retry_wait, timed_out and retry_at; POST /api/mobile/v1/containers/{id}/joblimits {timeout, retries,
retry_wait} sets them (container_schedule: administrators on a full phone; Idempotency-Key; audit with the phone). A run
stopped by its time limit has the reason "timeout". Fixtures for the app (0.63.0)."""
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


import containers, audit as A
A_, B_ = "a" * 64, "b" * 64
SCHED = {"calendar": "*-*-* 03:00:00", "next": "Wed 2026-12-16 03:00:00 UTC", "last": "Tue 2026-12-15 03:00:00 UTC", "on": True,
         "running": False, "last_ok": False, "exit_code": None, "timed_out": True, "timeout": 30, "retries": 2, "retry_wait": 5,
         "retry_at": "Tue 2026-12-15 03:35:00 UTC"}
ST = {"sched": dict(SCHED)}
calls = []
class R:
    def __init__(self, out): self.stdout = out
def fake_run(*args, timeout=100):
    calls.append(args)
    if args[0] == "list":
        return R(json.dumps({"installed": True, "running": True, "version": "27.3.1", "containers": [
            {"id": A_, "name": "jellyfin", "image": "lscr.io/linuxserver/jellyfin:latest", "state": "running", "status": "Up 3 hours",
             "ports": "0.0.0.0:8096->8096/tcp", "project": "", "health": "", "schedule": None},
            {"id": B_, "name": "nightly", "image": "alpine:3.20", "state": "exited", "status": "Exited (143) 30 minutes ago", "ports": "",
             "project": "", "health": "", "schedule": ST["sched"]}]}))
    if args[0] == "joblimits":
        t, r, w = map(int, args[2:5])
        if t == 7:
            from fastapi import HTTPException
            raise HTTPException(400, "Podman 4.5 or newer runs a time limit")
        ST["sched"] = dict(ST["sched"], timeout=t, retries=r, retry_wait=w if r else 0, retry_at=ST["sched"]["retry_at"] if r else "")
        return R(json.dumps({"ok": True, "timeout": t, "retries": r, "retry_wait": w}))
    if args[0] == "runs":
        return R(json.dumps({"name": "nightly", "runs": [
            {"run": "1" * 32, "status": "failed", "start": 1765769400, "end": 1765771200, "seconds": 1800, "exit_code": None, "signal": "SIGTERM",
             "reason": "timeout", "lines": 12},
            {"run": "2" * 32, "status": "ok", "start": 1765683000, "end": 1765683062, "seconds": 62, "exit_code": 0, "signal": "", "reason": "", "lines": 40}]}))
    raise AssertionError(args)
containers.run = fake_run

boss_ph, ops_ph, eye_ph, ro_ph = mk(boss, "Boss!pass123"), mk(ops, "Ops!pass1234"), mk(eye, "Eye!pass1234"), mk(boss, "Boss!pass123", ro=True, name="RO")
cap = boss_ph.get("/api/mobile/v1/capabilities").json()["data"]
check(cap["features"]["container_joblimits"] is True and cap["capabilities"]["container_schedule"] is True, "the feature; an administrator may")

# the list carries the limits and how the last run ended
r = eye_ph.get("/api/mobile/v1/containers"); save("containers_joblimits_7937", r)
row = {x["name"]: x for x in r.json()["data"]["containers"]}["nightly"]
check(row["schedule"]["timeout"] == 30 and row["schedule"]["retries"] == 2 and row["schedule"]["retry_wait"] == 5 and row["schedule"]["timed_out"] is True
      and row["schedule"]["retry_at"] == "Tue 2026-12-15 03:35:00 UTC", f"the row: {row['schedule']}")
M = __import__("mobilecontainers")
s0 = M._sched({"calendar": "daily", "timeout": "30", "retries": 9, "retry_wait": True, "timed_out": "yes", "retry_at": "n/a"})
check(s0["timeout"] == 0 and s0["retries"] == 0 and s0["retry_wait"] == 0 and s0["timed_out"] is False and s0["retry_at"] == "", f"odd values: none: {s0}")
s1 = M._sched({"calendar": "daily"})
check(s1["timeout"] == 0 and s1["retries"] == 0 and s1["timed_out"] is False, "an older helper (before 7.9.34): no limits")
r = eye_ph.get(f"/api/mobile/v1/containers/{B_}/runs"); save("container_runs_timeout_7937", r)
check(r.status_code == 200 and r.json()["data"]["runs"][0]["reason"] == "timeout", f"a run stopped by its time limit: {r.text[:200]}")

# setting them
url = f"/api/mobile/v1/containers/{B_}/joblimits"
for who, c in (("operator", ops_ph), ("viewer", eye_ph), ("look-only phone", ro_ph)):
    check(c.post(url, json={"timeout": 60, "retries": 1, "retry_wait": 5}, headers={"Idempotency-Key": "k-no-000001"}).status_code == 403, f"a {who}: 403")
check(not [x for x in calls if x[0] == "joblimits"], "nothing was asked of the helper")
check(boss_ph.post(url, json={"timeout": 60, "retries": 1, "retry_wait": 5}).status_code == 400, "no Idempotency-Key: 400")
for bad in ({"timeout": 1441}, {"retries": 4}, {"retries": 1, "retry_wait": 0}, {"timeout": -1}):
    check(boss_ph.post(url, json=bad, headers={"Idempotency-Key": "k-bad-00001"}).status_code == 422, f"refused before the helper: {bad}")
r = boss_ph.post(url, json={"timeout": 60, "retries": 3, "retry_wait": 15}, headers={"Idempotency-Key": "k-boss-0001"}); save("container_joblimits_set_7937", r)
dd = r.json().get("data") or {}
check(r.status_code == 200 and dd["schedule"]["timeout"] == 60 and dd["schedule"]["retries"] == 3 and dd["schedule"]["retry_wait"] == 15
      and dd["container"]["name"] == "nightly" and ("joblimits", B_, "60", "3", "15") in calls, f"set: {r.text[:300]}")
n = len([x for x in calls if x[0] == "joblimits"])
r2 = boss_ph.post(url, json={"timeout": 60, "retries": 3, "retry_wait": 15}, headers={"Idempotency-Key": "k-boss-0001"})
check(r2.headers.get("Idempotent-Replay") == "true" and len([x for x in calls if x[0] == "joblimits"]) == n, "the same key: replayed, not done twice")
r = boss_ph.post(url, json={"timeout": 0, "retries": 0, "retry_wait": 30}, headers={"Idempotency-Key": "k-boss-0002"}); save("container_joblimits_none_7937", r)
dd = r.json().get("data") or {}
check(r.status_code == 200 and dd["schedule"]["timeout"] == 0 and dd["schedule"]["retries"] == 0 and dd["schedule"]["retry_wait"] == 0
      and dd["schedule"]["retry_at"] == "" and calls[-2] == ("joblimits", B_, "0", "0", "5"), f"none: the wait is not sent without retries: {calls[-2:]}")
r = boss_ph.post(url, json={"timeout": 7, "retries": 0}, headers={"Idempotency-Key": "k-boss-0003"})
check(r.status_code == 400 and "Podman" in r.json()["error"]["message"], "the helper's refusal: 400 with its words")
r = boss_ph.post(f"/api/mobile/v1/containers/{A_}/joblimits", json={"timeout": 30}, headers={"Idempotency-Key": "k-boss-0004"})
check(r.status_code == 400 and "does not run on a schedule" in r.json()["error"]["message"], "a container not on a schedule: 400")
check(boss_ph.post(f"/api/mobile/v1/containers/{'c' * 64}/joblimits", json={"timeout": 30}, headers={"Idempotency-Key": "k-boss-0005"}).status_code == 404, "unknown: 404")
src = open("mobilecontainers.py").read()
check('"container_joblimits", target=name[:100], ok=True, timeout=body.timeout' in src and 'phone=ph.get("id", ""))' in src, "audited with the phone")
doc = open("docs/mobile-api-v1.md").read()
check("POST /containers/{id}/joblimits" in doc and "`retry_at`" in doc, "in the contract")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
