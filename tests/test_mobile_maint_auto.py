"""7.9.59: which updates start a maintenance window (7.9.58), on the phone. GET /maintenance/auto (anyone who may view) and
POST /maintenance/auto {containers, system, manual} (capability maintenance: administrators, never a read-only phone;
Idempotency-Key). features.maintenance_auto. Fixtures for the app (0.71.0)."""
import os, sys, tempfile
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
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)



import time
import mobileapi, updatemaint as umt
boss_ph, eye_ph, ops_ph = mk(boss, "Boss!pass123"), mk(eye, "Eye!pass1234"), mk(ops, "Ops!pass1234")
ro_ph = mk(boss, "Boss!pass123", ro=True, name="Tablet")
check(mobileapi.FEATURES.get("maintenance_auto") is True, "features.maintenance_auto")
P = "/api/mobile/v1/maintenance/auto"

r = eye_ph.get(P)
save("maint_auto_default_7959", r)
v = r.json().get("data", {})
check(r.status_code == 200 and [(s["id"], s["on"], s["window"]) for s in v["sources"]] == [("containers", True, None), ("system", True, None), ("manual", False, None)],
      f"a viewer reads the defaults: {v}")
check(all(s["title"] for s in v["sources"]), "each has its words")
o = eye_ph.get("/api/mobile/v1/maintenance").json()["data"]
check(o["auto"] == ["containers", "system"], "the overview says the same")

body = {"containers": True, "system": False, "manual": True}
for c, who in ((eye_ph, "a viewer"), (ops_ph, "an operator"), (ro_ph, "a read-only phone")):
    r = c.post(P, json=body, headers={"Idempotency-Key": "ma-no-0000000001"})
    check(r.status_code == 403, f"{who} cannot change them: {r.status_code}")
r = boss_ph.post(P, json=body)
check(r.status_code == 400 and "Idempotency-Key" in r.text, "a change needs an Idempotency-Key")
r = boss_ph.post(P, json={"containers": True}, headers={"Idempotency-Key": "ma-bad-000000001"})
check(r.status_code == 422, f"all three are needed: {r.status_code}")

r = boss_ph.post(P, json=body, headers={"Idempotency-Key": "ma-set-000000001"})
save("maint_auto_changed_7959", r)
v = r.json().get("data", {})
check(r.status_code == 200 and [s["on"] for s in v["sources"]] == [True, False, True], f"an administrator changes them; the answer is the new state: {v}")
check(umt.settings() == body, "kept")
r2 = boss_ph.post(P, json=body, headers={"Idempotency-Key": "ma-set-000000001"})
check(r2.status_code == 200 and r2.headers.get("Idempotent-Replay") == "true", "the same key again replays")
check(boss.get("/api/maintenance/auto").json()["sources"][2]["on"] is True, "the web sees the change")
aud = ""
for f in os.listdir(d):
    if f.startswith("audit"):
        aud += open(os.path.join(d, f), errors="replace").read()
check("maintenance_auto" in aud, "the change is in the audit log")

# a window on now, started by an update: the phone sees which
umt.db["cfg"] = {"containers": True, "system": True, "manual": False}
now = int(time.time())
wid = umt.begin("system", 120, now)
r = eye_ph.get(P)
save("maint_auto_window_7959", r)
v = r.json().get("data", {})
s = v["sources"][1]
check(wid and s["window"] and s["window"]["id"] == wid and s["window"]["state"] == "active" and s["window"]["by"] == "system", f"the source shows its window: {s}")
o = eye_ph.get("/api/mobile/v1/maintenance").json()["data"]
check(o["active"]["id"] == wid and o["active"]["reason"].startswith("Automatic system updates"), "and the overview lists it as the window on now")
umt.finish("system", now + 30)

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
