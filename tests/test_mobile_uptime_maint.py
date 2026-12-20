"""7.9.50: maintenance windows on the phone (the web's 7.9.49). Each monitor carries the window it is in
(maintenance: {id, title, until}; its status stays "paused" for older apps); GET /uptime/maintenance lists the
windows; POST /uptime/maintenance starts one now (uptime_manage, Idempotency-Key); POST /uptime/maintenance/{id}/end
ends one. features.uptime_maintenance. Fixtures for the app (0.68.0)."""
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



import time
import uptime, uptimemaint as um, mobileapi
WEB, DB = "aaaaaaaaaaa1", "bbbbbbbbbbb2"
base = dict(interval=60, timeout=2, retries=1, keyword="", ignore_tls=False, cert_days=0, paused=False)
uptime.monitors[WEB] = dict(base, name="Nextcloud", kind="http", target="http://127.0.0.1:9/")
uptime.monitors[DB] = dict(base, name="Postgres", kind="tcp", target="127.0.0.1:9")
now = int(time.time())
um.windows["0000000000aa"] = {"title": "Sunday updates", "kind": "weekly", "days": [6], "at": "03:00", "minutes": 60, "monitors": []}

boss_ph, eye_ph = mk(boss, "Boss!pass123"), mk(eye, "Eye!pass1234")
check(mobileapi.FEATURES.get("uptime_maintenance") is True, "features.uptime_maintenance")

r = boss_ph.post("/api/mobile/v1/uptime/maintenance", json={"title": "Nextcloud upgrade", "minutes": 30, "monitors": [WEB]}, headers={"Idempotency-Key": "m-start-0000001"})
save("uptime_maint_start_7950", r)
w = r.json().get("data", {})
check(r.status_code == 200 and w.get("active") and w["names"] == ["Nextcloud"] and not w["all"] and 1790 <= w["until"] - now <= 1810, f"start now, from the phone: {r.text[:300]}")
wid = w["id"]
r2 = boss_ph.post("/api/mobile/v1/uptime/maintenance", json={"title": "Nextcloud upgrade", "minutes": 30, "monitors": [WEB]}, headers={"Idempotency-Key": "m-start-0000001"})
check(r2.json()["data"]["id"] == wid and len(um.windows.items()) == 2, "the same key again: the same window, not a second")
check(eye_ph.post("/api/mobile/v1/uptime/maintenance", json={"title": "x"}, headers={"Idempotency-Key": "m-start-0000002"}).status_code == 403, "a viewer: 403")
check(boss_ph.post("/api/mobile/v1/uptime/maintenance", json={"title": "x", "minutes": 2000}, headers={"Idempotency-Key": "m-start-0000003"}).status_code == 422, "more than a day from the phone: 422")
check(boss_ph.post("/api/mobile/v1/uptime/maintenance", json={"title": "x", "monitors": ["ffffffffffff"]}, headers={"Idempotency-Key": "m-start-0000004"}).status_code == 400, "an unknown monitor: 400")

r = eye_ph.get("/api/mobile/v1/uptime"); save("uptime_list_maint_7950", r)
d = r.json()["data"]
nc = next(m for m in d["monitors"] if m["id"] == WEB); pg = next(m for m in d["monitors"] if m["id"] == DB)
check(nc["status"] == "paused" and nc["maintenance"] == {"id": wid, "title": "Nextcloud upgrade", "until": w["until"]} and nc["msg"].startswith("In maintenance"),
      f"the monitor: paused for older apps, with its window for newer ones {nc['status']} {nc['maintenance']}")
check(pg["maintenance"] is None and d["count"]["paused"] == 1, "the other is not in it; the count as before")
r = eye_ph.get(f"/api/mobile/v1/uptime/{WEB}")
check(r.json()["data"]["maintenance"]["id"] == wid, "one monitor too")

r = eye_ph.get("/api/mobile/v1/uptime/maintenance"); save("uptime_maint_list_7950", r)
L = r.json()["data"]
check(r.status_code == 200 and [x["id"] for x in L["windows"]] == [wid, "0000000000aa"] and L["max"] == 50 and L["tz"], f"the windows, on now first: {L}")
wk = L["windows"][1]
check(wk["every"] == "Sun at 03:00 for 1 h" and wk["all"] and wk["next"] and not wk["active"] and wk["names"] == [], "a weekly one: when, and for all")

check(eye_ph.post(f"/api/mobile/v1/uptime/maintenance/{wid}/end", headers={"Idempotency-Key": "m-end-000000001"}).status_code == 403, "a viewer cannot end it")
r = boss_ph.post(f"/api/mobile/v1/uptime/maintenance/{wid}/end", headers={"Idempotency-Key": "m-end-000000002"}); save("uptime_maint_end_7950", r)
check(r.status_code == 200 and not r.json()["data"]["active"] and r.json()["data"]["over"], "ended from the phone")
check(boss_ph.post(f"/api/mobile/v1/uptime/maintenance/{wid}/end", headers={"Idempotency-Key": "m-end-000000003"}).status_code == 409, "again: 409")
check(boss_ph.post("/api/mobile/v1/uptime/maintenance/zz/end", headers={"Idempotency-Key": "m-end-000000004"}).status_code == 400, "a bad id: 400")
check(eye_ph.get("/api/mobile/v1/uptime").json()["data"]["monitors"][0]["maintenance"] is None, "afterwards the monitor is out of it")
check(eye_ph.get(f"/api/mobile/v1/uptime/{WEB}/history?rng=1h").status_code == 200, "a monitor's own routes are as before")
print("\n".join(fails) if fails else "ALL OK")
raise SystemExit(1 if fails else 0)
