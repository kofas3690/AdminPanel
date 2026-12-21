"""7.9.66: the "Set up this server" checklist on the phone: GET /api/mobile/v1/setup, with the app screen of each item and
the web page for the rest; the phone item is done when asked from a phone. features.setup. Fixtures for the app (0.72.0)."""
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



import json, subprocess
import mobileapi, backupcheck, autoupdates, firewall, hangguard, network
backupcheck.brief = lambda: {"schedule": "daily", "last": {"ok": True, "t": 1}}
autoupdates.run = lambda *a: subprocess.CompletedProcess(a, 0, json.dumps({"enabled": False}), "")
firewall.run = lambda *a: subprocess.CompletedProcess(a, 0, "Status: active\n", "")
hangguard.status = lambda fresh=False: {"journal": {"kept": True, "size": "20M"}, "earlyoom": {"installed": True, "active": False}, "restart": {"on": True, "values": {}},
                                         "last_boot": {"known": False}, "verdict": None, "memory_mb": 900, "swap_mb": 0, "watchdog": {}}
network.net_state = lambda: {"state": {"wireguard": {}}, "wg": {"available": True}}
eye_ph = mk(eye, "Eye!pass1234")
check(mobileapi.FEATURES.get("setup") is True, "features.setup")
r = eye_ph.get("/api/mobile/v1/setup?fresh=1")
save("setup_7966", r)
v = r.json().get("data", {})
by = {i["id"]: i for i in v.get("items", [])}
check(r.status_code == 200 and list(by) == ["alerts", "backups", "updates", "firewall", "hangguard", "phone", "uptime", "vpn"], f"a viewer reads it: {list(by)}")
check(by["backups"]["done"] is True and by["firewall"]["done"] is True and by["updates"]["done"] is False and by["alerts"]["done"] is False
      and by["hangguard"]["done"] is False, f"done and not done: {[(k, x['done']) for k, x in by.items()]}")
check(v["done"] == 2 and v["total"] == 5, f"2 of 5: {v['done']} of {v['total']}")
check(by["phone"]["done"] is True and by["phone"]["detail"] == "This phone is paired.", "asked from a phone: the phone item is done")
check(by["backups"]["screen"] == "backups" and by["hangguard"]["screen"] == "hangguard" and by["uptime"]["screen"] == "uptime"
      and by["vpn"]["screen"] == "vpn" and by["updates"]["screen"] == "updates", "the app's own screen for each it has")
check(by["alerts"]["screen"] is None and by["alerts"]["web"] == "/alerts.html" and by["firewall"]["screen"] is None and by["firewall"]["web"] == "/firewall.html",
      "the rest: where on the web panel")
def boom():
    raise RuntimeError("no helper")
backupcheck.brief = boom
r = eye_ph.get("/api/mobile/v1/setup?fresh=1")
save("setup_unknown_7966", r)
check(r.json()["data"]["items"][1]["done"] is None, "could not be checked: null")
check(eye.get("/api/mobile/v1/setup").json()["data"]["items"][5]["done"] is True, "from the web: done too, as this account has a phone paired")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
