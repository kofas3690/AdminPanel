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
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    open(f"{FIX}/{name}.json", "w").write(json.dumps({"status": r.status_code, "request_id_header": r.headers.get("x-request-id"), "body": r.json()}, indent=1, sort_keys=True))
def mk(c, pw, ro=False, name="Pixel"):
    j = start(c, pw, name=name, ro=ro).json(); return phone_client(pair(j["code"]).json()["token"])

import backup, mobilebackups as B, mobileapi, store, types, time, json
S = {"config": {"schedule": "daily", "hour": 2, "keep": 3, "dest": "local", "sources": ["/etc", "/home"]}, "archives": [], "free": 5000, "total": 9000,
     "last": None, "running": False, "progress": None, "dest_path": "/secret/path", "dest_ready": True, "targets": []}
HIST = []; CALLS = []; NOW = int(time.time())
def fake(*args, stdin=None, timeout=60):
    CALLS.append(args[0]); c = args[0]
    R = lambda rc=0, out="", err="": types.SimpleNamespace(returncode=rc, stdout=out, stderr=err)
    if c == "status": return R(out=json.dumps(S))
    if c == "history": return R(out=json.dumps(HIST))
    if c == "start": S["running"] = True; S["progress"] = {"since": NOW, "partial_bytes": 777}; return R()
    if c == "cancel":
        if not S["running"]: return R(3, "", "no backup is running")
        if S.get("terminal"): return R(4, "", "started from a terminal")
        S["running"] = False; S["progress"] = None; return R()
    return R(2, "", "bad")
backup.run = fake
B.START_GRACE = 0
a = mk(boss, "Boss!pass123"); v = mk(eye, "Eye!pass1234"); ro = mk(boss, "Boss!pass123", ro=True, name="Look only"); o = mk(ops, "Ops!pass1234")
P = "/api/mobile/v1/backups"
D = a.get("/api/mobile/v1/capabilities").json()["data"]; assert D["features"]["backups"] is True
r = a.get(P); assert r.status_code == 200, r.text; d = r.json()["data"]
assert d["state"] == "idle" and d["can_run"] and d["running"] is None and d["last"] is None and d["last_success"] is None
assert d["config"]["destination"] == {"id": "local", "label": "This server (local folder)", "ready": True} and d["health"]["level"] == "warning"
assert "/secret/path" not in r.text and "dest_path" not in r.text and "targets" not in r.text
save("backups_idle", r)
# data: three copies, a failure after them
S["archives"] = [{"name": "adminpanel-backup-2026110%d-020000.tar.gz" % i, "size": 1000 * i, "t": NOW - 86400 * (4 - i)} for i in (1, 2, 3)]
HIST[:] = [{"t": NOW - 86400 * 3, "ok": True, "name": S["archives"][0]["name"], "size": 1000, "started": NOW - 86400 * 3 - 30, "seconds": 30, "dest": "local", "pruned": 0}]
S["last"] = {"t": NOW - 3600, "ok": False, "error": "disk full"}
r = a.get(P); d = r.json()["data"]
assert d["last"]["ok"] is False and d["last"]["error"] == "disk full" and d["health"]["level"] == "critical"
assert d["last_success"]["name"] == S["archives"][0]["name"] and d["copies"]["count"] == 3 and d["copies"]["bytes"] == 6000
assert d["retention"] == {"keep": 3, "next_run_removes_oldest": True} and d["copies"]["disk_free_bytes"] == 5000
save("backups_failed", r)
S["last"] = {"t": NOW - 3600, "ok": True, "name": S["archives"][2]["name"], "size": 3000}
d = a.get(P).json()["data"]; assert d["health"]["level"] == "ok" and d["last_success"]["name"] == S["archives"][2]["name"]
# viewers read, cannot start
for c in (v, ro, o, a):
    assert c.get(P).status_code == 200 and c.get(P + "/history").status_code == 200 and c.get(P + "/copies").status_code == 200
K = {"Idempotency-Key": "key-start-0001"}
assert v.post(P + "/run", headers=K).status_code == 403 and ro.post(P + "/run", headers=K).status_code == 403
assert "start" not in CALLS
# key required
r = o.post(P + "/run"); assert r.status_code == 400 and r.json()["ok"] is False, r.text
r = o.post(P + "/run", headers={"Idempotency-Key": "short"}); assert r.status_code == 400
# start: once, retry replays
r = o.post(P + "/run", headers=K); assert r.status_code == 202, r.text; assert r.json()["data"] == {"started": True, "state": "running"}
save("backups_run_started", r)
r2 = o.post(P + "/run", headers=K); assert r2.status_code == 202 and r2.headers["idempotent-replay"] == "true" and r2.json()["data"] == r.json()["data"]
assert CALLS.count("start") == 1
r3 = o.post(P + "/run", headers={"Idempotency-Key": "key-start-0002"}); assert r3.status_code == 409, r3.text   # already running
assert CALLS.count("start") == 1
assert o.post(P + "/cancel", headers=K).status_code == 409 and "cancel" not in CALLS      # same key, different action
d = a.get(P).json()["data"]; assert d["state"] == "running" and d["can_run"] is False and d["running"]["partial_bytes"] == 777 and d["running"]["elapsed_seconds"] >= 0
save("backups_running", a.get(P))
# cancel
C = {"Idempotency-Key": "key-cancel-001"}
r = a.post(P + "/cancel", headers=C); assert r.status_code == 200 and r.json()["data"] == {"cancelled": True}, r.text
assert a.post(P + "/cancel", headers=C).headers["idempotent-replay"] == "true" and CALLS.count("cancel") == 1
r = a.post(P + "/cancel", headers={"Idempotency-Key": "key-cancel-002"}); assert r.status_code == 409; save("backups_cancel_none", r)
S["running"] = True; S["terminal"] = True
r = a.post(P + "/cancel", headers={"Idempotency-Key": "key-cancel-003"}); assert r.status_code == 409 and "terminal" in r.json()["error"]["message"], r.text
S["running"] = False; S.pop("terminal")
# failure is not remembered: same key can retry
S["dest_ready"] = False
r = o.post(P + "/run", headers={"Idempotency-Key": "key-start-0009"}); assert r.status_code == 409
S["dest_ready"] = True
r = o.post(P + "/run", headers={"Idempotency-Key": "key-start-0009"}); assert r.status_code == 202
S["running"] = False
# history / copies
r = a.get(P + "/history?limit=2"); d = r.json()["data"]; assert len(d["items"]) == 2 and d["count"] == 3 and d["items"][0]["t"] >= d["items"][1]["t"]
save("backups_history", r)
assert a.get(P + "/history?limit=0").status_code == 422
n = S["archives"][1]["name"]
r = a.get(P + "/copies/" + n); d = r.json()["data"]; assert d["name"] == n and d["of"] == 3; save("backups_copy", r)
assert a.get(P + "/copies/..%2Fetc%2Fpasswd").status_code == 404 and a.get(P + "/copies/adminpanel-backup-20260101-000000.tar.gz").status_code == 404
d = a.get(P + "/copies").json()["data"]; assert d["count"] == 3
# helper broken: clean error
backup.run = lambda *a_, **k: types.SimpleNamespace(returncode=0, stdout="not json", stderr="")
assert a.get(P).status_code == 502
# audit
import audit as AU
print("backups v1 tests ok")
