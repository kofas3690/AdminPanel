"""Scheduled updates on the phone (6.64.0): GET and PUT /api/mobile/v1/fleet-schedule, roles, checks, Idempotency-Key, the audit log."""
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
import mobileevents as E, alerts, reboot, store
import json as J, subprocess as SP, urllib.request as UR
import updatecheck as U
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

import remote
pa = mk(boss, "Boss!pass123"); po = mk(ops, "Ops!pass1234", name="Ops phone"); pv = mk(eye, "Eye!pass1234", name="Viewer phone"); pro = mk(boss, "Boss!pass123", ro=True, name="Look only")
P = "/api/mobile/v1/fleet-schedule"
K = [0]
def key():
    K[0] += 1; return {"Idempotency-Key": f"fsched-{K[0]:04d}-x"}
r = pv.get(P); dd = r.json()["data"]
check(r.status_code == 200 and dd["enabled"] is False and dd["day"] == "sun" and dd["time"] == "03:00" and dd["next"] is None and dd["last"] is None
      and dd["batch"]["state"] == "none" and dd["days"]["daily"] == "Every day", f"a viewer sees it, off: {dd}")
caps = lambda c: {**c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"], "features": c.get("/api/mobile/v1/capabilities").json()["data"]["features"]}
check(caps(pa)["fleet_schedule"] is True and caps(po)["fleet_schedule"] is False and caps(pro)["fleet_schedule"] is False and caps(pa)["features"]["fleet_schedule"] is True,
      "only an administrator on a full phone may change it")
body = {"enabled": True, "day": "daily", "time": "04:30"}
check(po.put(P, json=body, headers=key()).status_code == 403 and pro.put(P, json=body, headers=key()).status_code == 403 and pv.put(P, json=body, headers=key()).status_code == 403, "others: 403")
check(pa.put(P, json=body).status_code == 400, "an Idempotency-Key is required")
check(pa.put(P, json={**body, "day": "funday"}, headers=key()).status_code == 400 and pa.put(P, json={**body, "time": "4:30pm"}, headers=key()).status_code == 400, "bad day or time: 400")
h = key()
r = pa.put(P, json=body, headers=h); dd = r.json()["data"]
check(r.status_code == 200 and dd["enabled"] and dd["day"] == "daily" and dd["time"] == "04:30" and isinstance(dd["next"], int) and dd["next"] > time.time(), f"set: {dd}")
check(boss.get("/api/remote/updates/schedule").json()["time"] == "04:30", "the web page shows the same")
r2 = pa.put(P, json=body, headers=h)
check(r2.status_code == 200 and r2.headers.get("Idempotent-Replay") == "true", "the same key replays")
remote.schedule["last"] = {"slot": "2026-12-01 04:30", "at": 1764563400, "note": "Started: debian1. Left out: hub (not allowed there).", "count": 1}
remote._batch.clear(); remote._batch.update(state="finished", ids=["a"], names=["debian1"], at=0, note="All 1 updated.", scheduled=True)
dd = pv.get(P).json()["data"]
check(dd["last"] == {"at": 1764563400, "note": "Started: debian1. Left out: hub (not allowed there).", "count": 1}
      and dd["batch"] == {"state": "finished", "at": 0, "names": ["debian1"], "note": "All 1 updated.", "scheduled": True}, f"the last run and the batch: {dd}")
save("fleet_schedule_664", pv.get(P))
r = pa.put(P, json={"enabled": False, "day": "daily", "time": "04:30"}, headers=key())
check(r.json()["data"]["enabled"] is False and r.json()["data"]["next"] is None, "switched off")
print("\n".join(fails) if fails else "fleet schedule v1 ok")
sys.exit(1 if fails else 0)
