"""7.9.74: set the server's clock from the phone's own clock: POST /api/mobile/v1/clock/set {now}, as the web's Fix the
clock (7.9.70). Administrators on a full phone only, an Idempotency-Key, the minute rule, the helper's fix command, the audit log."""
import os, sys, tempfile, json, time, subprocess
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
import fixturesave                 # 6.67.1: writes new fixtures only, never over a recorded one
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    fixturesave.save(FIX, name, r)
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

import clockhealth as C, mobileclock as M, clock, audit as A
STATE = {"synced": "no", "t": "Mon 2026-11-30 15:46:07 GMT"}
def run(args, timeout=8):
    if args[0] == C.TIMEDATECTL:
        return 0, (f"Timezone=Africa/Accra\nLocalRTC=no\nCanNTP=yes\nNTP=yes\nNTPSynchronized={STATE['synced']}\n"
                   f"TimeUSec={STATE['t']}\nRTCTimeUSec=Mon 2026-11-30 20:51:39 GMT\n")
    if args[0] == C.SYSTEMCTL:
        return 0, ("active\n" if args[2] == "chrony.service" else "inactive\n")
    if args[0] == C.CHRONYC:
        return 0, "^,?,1.2.3.4,0,6,377,0,0,0,0\n" * 5 if STATE["synced"] == "no" else "^,*,1.2.3.4,2,6,377,0,0,0,0\n"
    return None, ""
C._run = run
clock.props = lambda: {"Timezone": "Africa/Accra"}
CALLS = []
FAIL = [False]
def helper(args):
    CALLS.append(args)
    if FAIL[0]:
        return subprocess.CompletedProcess(args, 1, "", "that time is not plausible; not changing it\n")
    STATE.update(synced="yes", t="Mon 2026-11-30 20:51:40 GMT")
    return subprocess.CompletedProcess(args, 0, '{"ok": true, "set": 1, "ntp": "on", "service": "chrony", "rtc": true}\n', "")
M.run = helper

pa = mk(boss, "Boss!pass123"); po = mk(ops, "Ops!pass1234", name="Ops phone"); pv = mk(eye, "Eye!pass1234", name="Viewer phone"); pro = mk(boss, "Boss!pass123", ro=True, name="Look only")
S = "/api/mobile/v1/clock/set"
K = [0]
def key():
    K[0] += 1; return {"Idempotency-Key": f"clockset-{K[0]:04d}-x"}
caps = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]
check(caps(pa)["capabilities"]["clock_set"] and not caps(po)["capabilities"]["clock_set"] and not caps(pv)["capabilities"]["clock_set"]
      and not caps(pro)["capabilities"]["clock_set"] and caps(pv)["features"]["clock_set"] is True,
      "only an administrator on a full phone may set the clock (admin-only on the web too); the feature is there for everyone")
ahead = lambda s: int((time.time() + s) * 1000)
for who, c in (("operator", po), ("viewer", pv), ("look-only phone", pro)):
    check(c.post(S, json={"now": ahead(6 * 3600)}, headers=key()).status_code == 403, f"{who}: 403")
check(pa.post(S, json={"now": ahead(6 * 3600)}).status_code == 400, "an Idempotency-Key is required")
check(pa.post(S, json={"now": 1000}, headers=key()).status_code == 422 and pa.post(S, json={"now": 5000000000000}, headers=key()).status_code == 422,
      "a time before 2024 or after 2100 is refused before anything runs")
check(not CALLS, f"nothing ran so far: {CALLS}")
r = pa.post(S, json={"now": ahead(20)}, headers=key())
check(r.status_code == 409 and "within a minute" in r.json()["error"]["message"] and not CALLS, f"closer than a minute: 409, nothing ran: {r.text[:200]}")
h = key(); want = time.time() + 6 * 3600
r = pa.post(S, json={"now": int(want * 1000)}, headers=h); dd = r.json()["data"]
check(r.status_code == 200 and abs(dd["offset"] - 6 * 3600) <= 2 and dd["ntp"] == "on" and dd["service"] == "chrony" and dd["rtc"] is True
      and dd["clock"]["synced"] is True, f"set: offset, network time, the hardware clock and the clock again: {r.text[:400]}")
check(len(CALLS) == 1 and CALLS[0][:4] == ["/usr/bin/sudo", "-n", "/usr/local/sbin/adminpanel-time", "fix"] and abs(int(CALLS[0][4]) - want) <= 2,
      f"the helper's fix command, through sudo -n, with the phone's time in seconds: {CALLS}")
save("clock_set_774", r)
r2 = pa.post(S, json={"now": int(want * 1000)}, headers=h)
check(r2.status_code == 200 and r2.headers.get("Idempotent-Replay") == "true" and len(CALLS) == 1, "the same key replays and runs nothing")
FAIL[0] = True
r = pa.post(S, json={"now": ahead(-3 * 3600)}, headers=key())
check(r.status_code == 400 and "not plausible" in r.json()["error"]["message"], f"the helper's refusal comes back as 400: {r.text[:200]}")
FAIL[0] = False
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "clock_fix"]
check(len(rows) == 2 and all(x.get("phone") for x in rows) and [x["ok"] for x in rows] == [True, False]
      and rows[0]["target"].startswith("+") and rows[1]["target"].startswith("-"), f"the audit log has each, with the phone and the direction: {rows}")
doc = open("docs/mobile-api-v1.md").read()
check("/clock/set" in doc and "clock_set" in doc, "the contract names the new call and capability")
src = open("mobileclock.py").read()
check('"fix", str(int(round(target)))' in src, "it uses the same helper command as the web")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
