"""7.9.27: a container's resource history and its schedule on the phone. GET /api/mobile/v1/containers/{id}/history
(anyone who may view; the History tab's numbers, gaps as nulls), schedule on the list rows and the details, and POST
/containers/{id}/schedule (container_schedule: administrators on a full phone; Idempotency-Key; audit with the phone).
Fixtures for the app (0.58.0)."""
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


import containers, containerhistory, audit as A
A_, B_ = "a" * 64, "b" * 64
SCHED = {"calendar": "*-*-* 03:00:00", "next": "Mon 2026-12-14 03:00:00 UTC", "last": "Sun 2026-12-13 03:00:00 UTC", "on": True,
         "running": False, "last_ok": True, "exit_code": 0}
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
            {"id": B_, "name": "nightly", "image": "alpine:3.20", "state": "exited", "status": "Exited (0) 9 hours ago", "ports": "",
             "project": "", "health": "", "schedule": ST["sched"]}]}))
    if args[0] == "inspect":
        return R(json.dumps({"id": B_, "name": "nightly", "image": "alpine:3.20", "created": "2026-12-13T10:00:00Z", "command": ["sh", "-c", "echo hi"],
                             "state": {"status": "exited", "started": "2026-12-13T03:00:00Z", "finished": "2026-12-13T03:00:02Z", "exit_code": 0,
                                       "error": "", "oom_killed": False, "pid": 0, "health": "", "failing_streak": 0, "health_log": []},
                             "restarts": 0, "restart_policy": "no", "user": "", "network_mode": "bridge", "memory_limit": 0, "cpus": 0,
                             "compose_project": "", "privileged": False, "size_rw": 0, "ports": [], "networks": [], "mounts": [], "env": [], "labels": [],
                             "schedule": ST["sched"]}))
    if args[0] == "schedule":
        if args[2] == "off":
            ST["sched"] = None
            return R("ok")
        if args[2] == "every full moon":
            from fastapi import HTTPException
            raise HTTPException(400, 'systemd does not understand the schedule "every full moon".')
        ST["sched"] = dict(SCHED, calendar=args[2])
        return R(json.dumps({"calendar": args[2], "next": "Mon 2026-12-14 18:00:00 UTC"}))
    raise AssertionError(args)
containers.run = fake_run

boss_ph, ops_ph, eye_ph, ro_ph = mk(boss, "Boss!pass123"), mk(ops, "Ops!pass1234"), mk(eye, "Eye!pass1234"), mk(boss, "Boss!pass123", ro=True, name="RO")
cap = boss_ph.get("/api/mobile/v1/capabilities"); save("capabilities_container_schedule_7927", cap)
cap = cap.json()["data"]
check(cap["features"]["container_history"] is True and cap["features"]["container_schedule"] is True and cap["capabilities"]["container_schedule"] is True,
      "the features, and an administrator may change a schedule")
for c, who in ((ops_ph, "operator"), (eye_ph, "viewer"), (ro_ph, "read-only phone")):
    check(c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["container_schedule"] is False, f"a {who} may not")

# the list and the details carry the schedule
NO_LIMITS = {"timeout": 0, "retries": 0, "retry_wait": 0, "timed_out": False, "retry_at": ""}     # 7.9.37: none from this helper
r = eye_ph.get("/api/mobile/v1/containers"); save("containers_list_sched_7927", r)
rows = {x["name"]: x for x in r.json()["data"]["containers"]}
check(rows["jellyfin"]["schedule"] is None and rows["nightly"]["schedule"] == dict(SCHED, **NO_LIMITS), f"the list: schedule or null: {rows['nightly'].get('schedule')}")
r = eye_ph.get(f"/api/mobile/v1/containers/{B_}"); save("container_detail_sched_7927", r)
check(r.status_code == 200 and r.json()["data"]["schedule"]["calendar"] == "*-*-* 03:00:00", "the details too")
import mobilecontainers as M
check(M._sched({"calendar": "daily", "next": "n/a", "last": "0", "last_ok": "yes", "exit_code": "1"}) ==
      {"calendar": "daily", "next": "", "last": "", "last_ok": None, "running": False, "on": False, "exit_code": None, **NO_LIMITS}, "odd values: empty or null, never guessed")
check(M._sched(None) is None and M._sched({"calendar": ""}) is None, "no schedule: null")

# history
import time
now = int(time.time()) // 60 * 60
for i in range(59, 0, -1):                             # 59 minutes of samples, with a 5-minute gap
    if 20 <= i < 25:
        continue
    containerhistory.record(now - i * 60, [{"id": A_, "name": "jellyfin", "status": "running"}],
                            {A_: {"cpu": 40.0, "mem": f"{500 + i}MiB / 2GiB", "net": f"{(60 - i) * 6}MB / {(60 - i) * 3}MB"}}, 4)
r = eye_ph.get(f"/api/mobile/v1/containers/{A_}/history?rng=1h"); save("container_history_1h_7927", r)
h = r.json()["data"]
check(r.status_code == 200 and h["name"] == "jellyfin" and h["range"] == "1h" and h["step"] == 60 and len(h["points"]) == 54,
      f"an hour: one point a minute, the gap left out: {r.status_code} {len(h.get('points', []))}")
check(h["points"][0]["cpu"] == 10.0 and h["mem_limit"] == 2 * 1024 ** 3 and h["peak"]["mem"] == 559 * 1024 ** 2, "cpu of the whole machine, the limit, the peak")
check(h["points"][0]["rx"] is None and h["points"][1]["rx"] == 100000.0, "network: a rate, the first sample has none")
after_gap = [p for p in h["points"] if p["t"] == now - 19 * 60][0]
check(after_gap["rx"] is None, "no rate across a gap (a break, not a jump)")
r = eye_ph.get(f"/api/mobile/v1/containers/{A_}/history?rng=7d"); save("container_history_7d_7927", r)
check(r.json()["data"]["step"] == 2520 and len(r.json()["data"]["points"]) <= 3, "seven days: averaged")
r = eye_ph.get(f"/api/mobile/v1/containers/{B_}/history?rng=24h"); save("container_history_empty_7927", r)
check(r.status_code == 200 and r.json()["data"]["points"] == [] and r.json()["data"]["peak"] == {"cpu": None, "mem": None}, "nothing recorded: an empty answer")
check(eye_ph.get(f"/api/mobile/v1/containers/{A_}/history?rng=2y").status_code == 400, "an odd range: 400")
check(eye_ph.get(f"/api/mobile/v1/containers/{'c' * 64}/history").status_code == 404, "an unknown container: 404")
check(eye_ph.get("/api/mobile/v1/containers/nope/history").status_code == 400, "not an id: 400")

# changing the schedule
url = f"/api/mobile/v1/containers/{B_}/schedule"
for c, who in ((ops_ph, "operator"), (eye_ph, "viewer"), (ro_ph, "read-only phone")):
    calls.clear()
    r = c.post(url, json={"schedule": "Mon..Fri 18:00"}, headers={"Idempotency-Key": "k-no-000001"})
    check(r.status_code == 403 and not [x for x in calls if x[0] == "schedule"], f"a {who}: 403, nothing asked")
check(boss_ph.post(url, json={"schedule": "Mon..Fri 18:00"}).status_code == 400, "no Idempotency-Key: 400")
check(boss_ph.post(url, json={"schedule": "daily; reboot"}, headers={"Idempotency-Key": "k-bad-00001"}).status_code == 422, "odd characters: refused before the helper")
calls.clear()
r = boss_ph.post(url, json={"schedule": "Mon..Fri 18:00"}, headers={"Idempotency-Key": "k-boss-0001"}); save("container_schedule_set_7927", r)
check(r.status_code == 200 and r.json()["data"]["schedule"]["calendar"] == "Mon..Fri 18:00" and r.json()["data"]["container"]["name"] == "nightly"
      and ("schedule", B_, "Mon..Fri 18:00") in calls, f"changed: {r.text[:300]}")
n = len([x for x in calls if x[0] == "schedule"])
r2 = boss_ph.post(url, json={"schedule": "Mon..Fri 18:00"}, headers={"Idempotency-Key": "k-boss-0001"})
check(r2.status_code == 200 and r2.headers.get("Idempotent-Replay") == "true" and len([x for x in calls if x[0] == "schedule"]) == n, "the same key: replayed, not done twice")
r = boss_ph.post(url, json={"schedule": "every full moon"}, headers={"Idempotency-Key": "k-boss-0002"}); save("container_schedule_bad_7927", r)
check(r.status_code == 400 and "does not understand" in r.text, "a time systemd does not understand: its words")
r = boss_ph.post(url, json={"schedule": "off"}, headers={"Idempotency-Key": "k-boss-0003"}); save("container_schedule_off_7927", r)
check(r.status_code == 200 and r.json()["data"]["schedule"] is None and r.json()["data"]["container"]["schedule"] is None, "off: the schedule ends, the container stays")
check(boss_ph.post(f"/api/mobile/v1/containers/{'c' * 64}/schedule", json={"schedule": "daily"}, headers={"Idempotency-Key": "k-boss-0004"}).status_code == 404,
      "an unknown container: 404")
import store
with store._lock:
    rows = store._conn.execute("SELECT action, target, ok, detail FROM audit WHERE action = 'container_schedule'").fetchall() \
        if store._conn.execute("SELECT name FROM sqlite_master WHERE name='audit'").fetchone() else []
src = open("mobilecontainers.py").read()
check('audit(user, request.client.host, "container_schedule", target=name[:100], ok=True, schedule=body.schedule, phone=ph.get("id", ""))' in src,
      "recorded in the audit log with the phone")
doc = open("docs/mobile-api-v1.md").read()
check("GET /containers/{id}/history?rng=" in doc and "POST /containers/{id}/schedule" in doc and "`schedule` (7.9.27)" in doc, "the contract, section 35")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
