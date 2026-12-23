"""7.9.95: each account's sign-in history: every sign-in of the last 90 days (at most 200), newest first, with the address,
the browser, what was new about it, a recovery code, and whether that session is still signed in. On the web (with the
known lists, Panel access) and the phone (recent, 30); administrators open anyone's (7.9.92 rules). Writes the fixture."""
import os, sys, tempfile, time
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
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "ama": {"hash": ph.hash("Ama!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, mobile, signin_hooks as H, fixturesave
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
H._background = lambda subject, text: None
from app import app
FIX = os.environ.get("FIXDIR")
FF = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0"
CH = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
def login(u, p, ip, ua=FF):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); c.headers.update({"User-Agent": ua})
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
def phone(u, p, ro):
    w = login(u, p, "192.0.2.50")
    j = w.post("/api/mobile/pair/start", json={"password": p, "code": "123456", "name": "P", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); c.headers.update({"Authorization": "Bearer " + t}); return c

a1 = login("ama", "Ama!pass1234", "192.0.2.50")
time.sleep(1.1)
a2 = login("ama", "Ama!pass1234", "198.51.100.20", CH)
time.sleep(1.1)
a3 = login("ama", "Ama!pass1234", "192.0.2.50")
a2.post("/api/logout")
rec = a3.get("/api/signinnotice/known").json()["recent"]
check(len(rec) == 3 and [r["ip"] for r in rec] == ["192.0.2.50", "198.51.100.20", "192.0.2.50"], f"each sign-in, newest first: {[r['ip'] for r in rec]}")
check(rec[2]["first"] and not rec[2]["new_address"] and rec[1]["new_address"] and rec[1]["new_browser"] and rec[1]["browser"] == "Chrome on Linux"
      and not rec[0]["new_address"] and not rec[0]["new_browser"], f"what was new about each: {rec}")
check([r["session"] for r in rec] == ["this", "ended", "active"], f"this one, ended (logged out), still signed in: {[r['session'] for r in rec]}")
check(all(isinstance(r["t"], int) and r["recovery"] is False for r in rec), "when, and no recovery code")

boss = login("boss", "Boss!pass123", "203.0.113.7")
ra = boss.get("/api/signinnotice/known", params={"account": "ama"}).json()["recent"]
check(len(ra) == 3 and {r["session"] for r in ra} == {"active", "ended"}, "an administrator opens another account's history ('this' only for one's own)")
check(a3.get("/api/signinnotice/known", params={"account": "boss"}).status_code == 403, "others only their own")

pa = phone("ama", "Ama!pass1234", ro=True)
r = pa.get("/api/mobile/v1/signins/known")
dd = r.json()["data"]
check(r.status_code == 200 and len(dd["recent"]) == 4 and dd["recent"][0]["ip"] == "192.0.2.50" and dd["recent"][0]["session"] in ("active", "ended"),
      f"the phone gets the recent sign-ins too (the pairing sign-in is one): {len(dd['recent'])}")
if FIX:
    fixturesave.save(FIX, "signin_history_795", r)
check(pa.get("/api/mobile/v1/capabilities").json()["data"]["features"].get("signin_history") is True, "the phone is told")

# kept 90 days, at most 200
now = int(time.time())
H.history["x"] = [{"t": now - 100 * 86400, "ip": "old", "browser": "", "sid": ""}]
for i in range(210):
    H.remember("x", f"192.0.2.{i % 250}", "Firefox on Windows", "known", "known", False, "", now=now)
lst = H.history.get("x")
check(len(lst) == H.HISTORY_MAX and all(r["ip"] != "old" for r in lst), "older than 90 days dropped, at most 200")
check(len(H.recent("x", limit=50)) == 50, "the newest 50 by default")
H.history["y"] = [{"t": now - 91 * 86400, "ip": "stale", "sid": ""}, "junk"]
check(H.recent("y") == [], "stale or odd entries are not shown")
check('id="recent"' in Path("static/panel.html").read_text() and "d.recent" in Path("static/page/panel.js").read_text(), "the web page shows it")
check("signin_history" in Path("docs/mobile-api-v1.md").read_text(), "the contract has it")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
