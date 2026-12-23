"""7.9.94: the weekly report on the phone: any phone reads it (settings and what it would say), administrators on a full
phone switch it on, choose the day and hour, and send it now, with Idempotency-Keys. Writes the app's fixtures."""
import json, os, sys, tempfile
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), "tests"))
from pathlib import Path
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, mobile, weeklyreport as W, diskforecast, servicemem, alerts, backupcheck, reboot, signin_hooks, signinnotice, audit as A, fixturesave
paneladmin.check_totp = auth.check_totp
GB = 1024 ** 3
diskforecast.forecast = lambda now=None: {"percent": 57.0, "total": 100 * GB, "text": "At the rate of the last week (about 1.0 GB a day), the disk would be full in about 43 days."}
servicemem.current = lambda now=None: [{"unit": "polkit.service", "bytes": int(2.2 * GB), "share": 0.28, "growing": True}]
alerts.scan = lambda: ({}, [], [])
backupcheck.brief = lambda: {"last": {"ok": True, "t": 1800000000}}
reboot.info = lambda now=None: {"required": False}
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
from app import app
FIX = os.environ.get("FIXDIR")
def phone(u, p, ro):
    w = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert w.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    j = w.post("/api/mobile/pair/start", json={"password": p, "code": "123456", "name": "P", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); c.headers.update({"Authorization": "Bearer " + t}); return c
pb, pbro, po = phone("boss", "Boss!pass123", False), phone("boss", "Boss!pass123", True), phone("ops", "Ops!pass1234", False)
signinnotice.channels = lambda: ["email"]
U = "/api/mobile/v1/weeklyreport"

r = po.get(U)
dd = r.json()["data"]
check(r.status_code == 200 and dd["enabled"] is False and dd["day"] == 0 and dd["hour"] == 8 and dd["days"][0] == "Monday" and dd["channels"] == ["email"]
      and dd["last"] is None and "Weekly report for" in dd["text"] and "polkit.service: 2.2 GB (28%), keeps growing" in dd["text"] and dd["subject"].endswith("weekly report"),
      "any phone reads the settings and what it would say")
if FIX:
    fixturesave.save(FIX, "weekly_report_794", r)
caps = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]
check(caps(pb)["capabilities"]["weekly_report_manage"] and not caps(pbro)["capabilities"]["weekly_report_manage"] and not caps(po)["capabilities"]["weekly_report_manage"]
      and caps(po)["features"]["weekly_report"], "changing it: administrators on a full phone")
K = [0]
def key():
    K[0] += 1; return {"Idempotency-Key": f"weekly-{K[0]:05d}-x"}
body = {"enabled": True, "day": 4, "hour": 18}
check(po.put(U, json=body, headers=key()).status_code == 403 and pbro.put(U, json=body, headers=key()).status_code == 403, "not an operator, not a look-only phone")
check(pb.put(U, json=body).status_code == 400, "an Idempotency-Key is needed")
check(pb.put(U, json={**body, "day": 7}, headers=key()).status_code == 422, "a day 0-6")
h = key()
r = pb.put(U, json=body, headers=h)
check(r.status_code == 200 and r.json()["data"]["enabled"] and r.json()["data"]["day"] == 4 and r.json()["data"]["hour"] == 18 and W.get()["day"] == 4, "switched on, Friday at 18:00")
check(pb.put(U, json=body, headers=h).headers.get("Idempotent-Replay") == "true", "the same key replays")
SENT = []
signin_hooks.send_all = lambda s, t: (SENT.append(s), ["email"])[1]
check(po.post(U + "/send", headers=key()).status_code == 403, "Send now: not an operator")
h = key()
r = pb.post(U + "/send", headers=h)
check(r.status_code == 200 and r.json()["data"]["sent_to"] == ["email"] and r.json()["data"]["last"] and len(SENT) == 1, f"Send now: {r.text[:120]}")
if FIX:
    fixturesave.save(FIX, "weekly_report_sent_794", r)
check(pb.post(U + "/send", headers=h).headers.get("Idempotent-Replay") == "true" and len(SENT) == 1, "a retry with the same key does not send twice")
signinnotice.channels = lambda: []
r = pb.post(U + "/send", headers=key())
check(r.status_code == 400 and "No alert channel" in r.json()["error"]["message"], "no channel: says so")
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event", "").startswith("weekly_report")]
check(rows[0]["event"] == "weekly_report_settings" and rows[0].get("phone") and rows[1]["event"] == "weekly_report_sent", f"audited with the phone: {rows}")
check("/weeklyreport/send" in Path("docs/mobile-api-v1.md").read_text(), "the contract has it")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
