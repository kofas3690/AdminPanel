"""7.9.22: Approvals in the web panel. A request from a phone (a reboot, for example) waits for a second administrator;
until now that administrator could only decide in the phone app. The web page uses the same API from the browser, with
the same rules: never your own request, administrators only, an Idempotency-Key per action. A waiting request is also an
alert, so the second administrator hears of it by email or chat while it is still valid."""
import os, sys, tempfile, types, glob, re
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"kofi": {"hash": ph.hash("Kofi!pass123"), "totp": sec},
                 "ama": {"hash": ph.hash("Ama!pass1234"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
from app import app
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
kofi, ama, ops = web("kofi", "Kofi!pass123"), web("ama", "Ama!pass1234"), web("ops", "Ops!pass1234")
phone = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555))
code = kofi.post("/api/mobile/pair/start", json={"password": "Kofi!pass123", "code": "123456", "name": "Pixel"}).json()["code"]
phone.headers.update({"Authorization": "Bearer " + phone.post("/api/mobile/pair", json={"code": code, "device": "Pixel"}).json()["token"]})

import mobileapprovals as AP, actions, alerts
calls = []
actions.update_running = lambda: ""
actions.run_power = lambda a: calls.append(a)
AP.threading.Timer = lambda t, f: types.SimpleNamespace(start=f)
P = "/api/mobile/v1/approvals"
K = iter("web-key-%04d" % i for i in range(100))
k = lambda: {"Idempotency-Key": next(K)}

r = phone.post(P, json={"action": "reboot"}, headers=k())
check(r.status_code == 201, "Kofi asks for a reboot from his phone")
aid = r.json()["data"]["id"]
v = kofi.get(P).json()["data"]["pending"][0]
check(v["mine"] and v["can_cancel"] and not v["can_approve"], "in Kofi's browser: his own request, which he can cancel but not approve")
check(kofi.post(f"{P}/{aid}/approve", headers=k()).status_code == 403 and calls == [], "Kofi cannot approve it from the web panel either")
check(ops.post(f"{P}/{aid}/approve", headers=k()).status_code == 403, "nor can an operator")
check(ama.post(f"{P}/{aid}/approve").status_code == 400, "the browser too must send an Idempotency-Key")
al = [a for a in alerts.scan()[1] if a["kind"] == "approval"]
check(len(al) == 1 and al[0]["link"] == "/approvals.html" and "waits for a second administrator" in al[0]["title"] and "Asked by kofi" in al[0]["detail"],
      f"a waiting request is an alert (email and chat reach the second administrator): {al}")
v = ama.get(P).json()["data"]["pending"][0]
check(v["can_approve"] and not v["mine"], "in Ama's browser: she can approve it")
r = ama.post(f"{P}/{aid}/approve", headers=k())
check(r.status_code == 200 and r.json()["data"]["state"] == "done" and r.json()["data"]["decider"] == "ama" and calls == ["reboot"],
      "Ama approves it in the web panel: it runs, under her name")
check(not [a for a in alerts.scan()[1] if a["kind"] == "approval"], "and the alert is gone")
r = phone.post(P, json={"action": "reboot"}, headers=k()); aid = r.json()["data"]["id"]
check(kofi.post(f"{P}/{aid}/cancel", headers=k()).json()["data"]["state"] == "cancelled", "the requester can cancel from the browser")
r = kofi.put(f"{P}/policy", json={"backup_run": True}, headers=k())
check(r.status_code == 200 and r.json()["data"]["policy"]["backup_run"] is True, "an administrator sets the policy from the browser")
check(ops.put(f"{P}/policy", json={"backup_run": False}, headers=k()).status_code == 403, "an operator cannot")

page = open("static/approvals.html").read(); js = open("static/page/approvals.js").read()
check('<script src="/page/approvals.js">' in page and 'const API = "/api/mobile/v1/approvals"' in js and '"Idempotency-Key": key()' in js, "the page and its script")
tabs = [p for p in glob.glob("static/*.html") if 'href="/audit.html"' in open(p).read()]
check(len(tabs) >= 10 and all('href="/approvals.html"' in open(p).read() for p in tabs), f"an Approvals tab beside Audit log on every Users page ({len(tabs)})")
check('"/approvals.html": "/users.html"' in open("static/shell.js").read(), "the sidebar keeps Accounts lit")
check('href="/approvals.html"' in open("static/panel.html").read(), "Panel access, under Phones, points there")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
