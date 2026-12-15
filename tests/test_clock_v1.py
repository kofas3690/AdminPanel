"""The clock on the phone (6.66.0): GET /api/mobile/v1/clock and POST /api/mobile/v1/clock/fix, roles, Idempotency-Key, the audit log."""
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
def helper(args):
    CALLS.append(args)
    if args[-1] == "from-rtc" and STATE["synced"] == "yes":
        return subprocess.CompletedProcess(args, 1, "", "network time has synchronized the clock; not changing it\n")
    STATE.update(synced="yes", t="Mon 2026-11-30 20:51:40 GMT")
    return subprocess.CompletedProcess(args, 0, "", "")
M.run = helper

pa = mk(boss, "Boss!pass123"); po = mk(ops, "Ops!pass1234", name="Ops phone"); pv = mk(eye, "Eye!pass1234", name="Viewer phone"); pro = mk(boss, "Boss!pass123", ro=True, name="Look only")
P = "/api/mobile/v1/clock"
K = [0]
def key():
    K[0] += 1; return {"Idempotency-Key": f"clock-{K[0]:04d}-x"}
r = pv.get(P); dd = r.json()["data"]
check(r.status_code == 200 and dd["available"] and dd["problem"] == "far" and dd["synced"] is False and dd["service"] == "chrony"
      and dd["rtc_offset"] == -(5 * 3600 + 5 * 60 + 32) and dd["sources"] == {"usable": 0, "total": 5} and dd["timezone"] == "Africa/Accra"
      and "hwclock --hctosys" in dd["hint"] and dd["title"].startswith("The clock is 5.1 hours behind"), f"a viewer sees it: {dd}")
save("clock_far_666", r)
caps = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]
check(caps(pa)["capabilities"]["clock_fix"] and caps(po)["capabilities"]["clock_fix"] and not caps(pv)["capabilities"]["clock_fix"]
      and not caps(pro)["capabilities"]["clock_fix"] and caps(pv)["features"]["clock"] is True, "operators and administrators on a full phone may fix it")
F = P + "/fix"
check(pv.post(F, json={"action": "resync"}, headers=key()).status_code == 403 and pro.post(F, json={"action": "resync"}, headers=key()).status_code == 403, "viewer and look-only phone: 403")
check(po.post(F, json={"action": "resync"}).status_code == 400, "an Idempotency-Key is required")
check(po.post(F, json={"action": "reboot"}, headers=key()).status_code == 422 and not CALLS, "only resync and from-rtc; nothing ran")
h = key()
r = po.post(F, json={"action": "from-rtc"}, headers=h); dd = r.json()["data"]
check(r.status_code == 200 and dd["action"] == "from-rtc" and dd["clock"]["synced"] and dd["clock"]["problem"] == "", f"from-rtc: {r.text[:300]}")
check(CALLS == [["/usr/bin/sudo", "-n", "/usr/local/sbin/adminpanel-time", "from-rtc"]], f"the helper, through sudo -n: {CALLS}")
save("clock_fix_666", r)
r2 = po.post(F, json={"action": "from-rtc"}, headers=h)
check(r2.status_code == 200 and r2.headers.get("Idempotent-Replay") == "true" and len(CALLS) == 1, "the same key replays and runs nothing")
r = pa.post(F, json={"action": "from-rtc"}, headers=key())
check(r.status_code == 400 and "synchronized" in r.json()["error"]["message"], f"the helper's refusal comes back as 400: {r.text[:200]}")
check(pa.post(F, json={"action": "resync"}, headers=key()).status_code == 200 and CALLS[-1][-1] == "resync", "resync")
save("clock_ok_666", pv.get(P))
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") in ("clock_resync", "clock_from_rtc")]
check(len(rows) == 3 and all(x.get("phone") for x in rows) and [x["ok"] for x in rows] == [True, False, True], f"the audit log has each, with the phone: {rows}")
import mobileevents
check(mobileevents.classify({"kind": "clock", "id": "clock-far"})[3] == "clock", "the clock alerts open the clock screen")

# ---- 7.9.36: time servers from the phone (Time servers on the Date & time page, 7.9.35)
OWN = {"v": None}
clock.own_servers = lambda: {"service": "chrony", "servers": OWN["v"] or [], "where": "/etc/chrony/sources.d/adminpanel.sources"} if OWN["v"] else {"service": "chrony", "servers": [], "where": ""}
STATE.update(synced="no", t="Mon 2026-11-30 20:51:40 GMT")
r = pv.get(P); dd = r.json()["data"]
check(dd["servers"] == [] and len(dd["chrony"]) == 5 and dd["chrony"][0] == {"name": "1.2.3.4", "state": "?", "words": "not reached"}, f"GET has chrony's servers: {dd.get('chrony')}")
save("clock_unreached_7936", r)
check(caps(pa)["capabilities"]["clock_servers"] and not caps(po)["capabilities"]["clock_servers"] and not caps(pv)["capabilities"]["clock_servers"]
      and not caps(pro)["capabilities"]["clock_servers"] and caps(pv)["features"]["clock_servers"] is True, "time servers: administrators on a full phone")
S = P + "/servers"
n = len(CALLS)
check(po.post(S, json={"servers": ["pool.ntp.org"]}, headers=key()).status_code == 403 and pro.post(S, json={"servers": ["pool.ntp.org"]}, headers=key()).status_code == 403, "operator, look-only phone: 403")
check(pa.post(S, json={"servers": ["pool.ntp.org"]}).status_code == 400, "an Idempotency-Key is required")
for bad in (["a b"], ["x;reboot"], ["-o"]):
    check(pa.post(S, json={"servers": bad}, headers=key()).status_code == 400, f"refused: {bad}")
check(pa.post(S, json={"servers": ["a"] * 6}, headers=key()).status_code == 422 and len(CALLS) == n, "at most 5; nothing ran")
def helper2(args):
    CALLS.append(args)
    if args[-2:] == ["servers", "clear"] or args[-1] == "clear":
        OWN["v"] = None; return subprocess.CompletedProcess(args, 0, '{"ok": true, "servers": []}\n', "")
    OWN["v"] = args[5:]; STATE.update(synced="yes")
    return subprocess.CompletedProcess(args, 0, "waiting\n" + json.dumps({"ok": True, "service": "chrony", "servers": args[5:], "where": "x", "reached": True}) + "\n", "")
M.run = helper2
h = key()
r = pa.post(S, json={"servers": [" Pool.NTP.org ", "", "time.google.com"]}, headers=h); dd = r.json().get("data") or {}
check(r.status_code == 200 and dd["servers"] == ["pool.ntp.org", "time.google.com"] and dd["reached"] is True and dd["clock"]["servers"] == ["pool.ntp.org", "time.google.com"]
      and dd["clock"]["synced"], f"set: {r.text[:400]}")
check(CALLS[-1] == ["/usr/bin/sudo", "-n", "/usr/local/sbin/adminpanel-time", "servers", "set", "pool.ntp.org", "time.google.com"], f"the helper: {CALLS[-1]}")
save("clock_servers_7936", r)
check(pa.post(S, json={"servers": [" Pool.NTP.org ", "", "time.google.com"]}, headers=h).headers.get("Idempotent-Replay") == "true", "replayed")
r = pa.post(S, json={"servers": []}, headers=key()); dd = r.json().get("data") or {}
check(r.status_code == 200 and dd["servers"] == [] and dd["clock"]["servers"] == [] and CALLS[-1][-2:] == ["servers", "clear"], f"back to the system's own: {r.text[:300]}")
save("clock_servers_clear_7936", r)
M.run = lambda args: subprocess.CompletedProcess(args, 2, "", "This server uses ntpsec; time servers can be set for chrony or systemd-timesyncd only\n")
r = pa.post(S, json={"servers": ["pool.ntp.org"]}, headers=key())
check(r.status_code == 400 and "ntpsec" in r.json()["error"]["message"], "the helper's refusal: 400 with its words")
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "clock_servers"]
check(len(rows) == 3 and all(x.get("phone") for x in rows) and [x["ok"] for x in rows] == [True, True, False], f"audited with the phone: {rows}")
contract = open("docs/mobile-api-v1.md").read()
check("POST /clock/servers" in contract and "`clock_servers`" in contract, "in the contract")
print("\n".join(fails) if fails else "clock v1 ok")
sys.exit(1 if fails else 0)
