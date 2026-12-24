"""7.9.99: failed sign-in attempts in each account's history: wrong password, or right password and wrong code (someone
has the password), with the address, browser, how many tries (an hour's tries from one place are one row) and whether
they started a lock-out. Unknown names are not recorded. On the web, the phone and in the weekly report's Sign-ins part.
Writes the app's fixture."""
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
import paneladmin, mobile, signin_hooks as H, weeklyreport as W, fixturesave
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
H._background = lambda subject, text: None
from app import app
FIX = os.environ.get("FIXDIR")
FF = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0"
CH = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
def attempt(u, p, code, ip, ua=FF):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); c.headers.update({"User-Agent": ua})
    return c, c.post("/api/login", json={"username": u, "password": p, "code": code})

for _ in range(3):
    attempt("ama", "wrong-guess", "123456", "198.51.100.66", CH)            # someone guessing
attempt("ama", "Ama!pass1234", "000000", "203.0.113.99", CH)               # the password is known
attempt("nobody", "x", "123456", "198.51.100.66", CH)                      # an unknown name
for _ in range(auth.MAX_FAILS + 1):
    attempt("boss", "nope", "123456", "192.0.2.200")                       # until it locks
ama, r = attempt("ama", "Ama!pass1234", "123456", "192.0.2.50")
check(r.status_code == 200, "ama signs in")
f = ama.get("/api/signinnotice/known").json()["failed"]
check(len(f) == 2 and f[0]["kind"] == "code" and f[0]["ip"] == "203.0.113.99" and f[0]["count"] == 1, f"right password, wrong code: its own row, newest first: {f}")
check(f[1]["kind"] == "password" and f[1]["count"] == 3 and f[1]["ip"] == "198.51.100.66" and f[1]["browser"] == "Chrome on Linux" and f[1]["first"] <= f[1]["last"],
      "three wrong passwords from one place: one row, three tries")
check(H.failed_store.get("nobody") is None, "unknown names are not recorded")
boss, r = attempt("boss", "Boss!pass123", "123456", "203.0.113.7")
if r.status_code == 200:
    fb = boss.get("/api/signinnotice/known").json()["failed"]
    check(fb and fb[0]["locked"] and fb[0]["count"] == auth.MAX_FAILS, f"the tries that started a lock-out say so: {fb}")
else:
    check(False, f"boss could not sign in from another address: {r.status_code}")
check(ama.get("/api/signinnotice/known", params={"account": "boss"}).status_code == 403, "others only their own")
check(boss.get("/api/signinnotice/known", params={"account": "ama"}).json()["failed"][0]["kind"] == "code", "an administrator sees anyone's")

# an hour apart: two rows
now = int(time.time())
H.failed_store["x"] = [{"t": now - 7200, "ip": "a", "browser": "b", "kind": "password", "lock": ""},
                       {"t": now - 3500, "ip": "a", "browser": "b", "kind": "password", "lock": ""},
                       {"t": now - 3000, "ip": "a", "browser": "b", "kind": "password", "lock": ""},
                       {"t": now - 100 * 86400, "ip": "old", "browser": "b", "kind": "password", "lock": ""}]
fx = H.failed("x")
check([r["count"] for r in fx] == [2, 1], f"more than an hour apart: separate rows; older than 90 days: gone: {fx}")
for i in range(H.FAILED_MAX + 20):
    H.remember_failure("y", "192.0.2.1", FF, "password")
check(len(H.failed_store.get("y")) == H.FAILED_MAX, "at most 300 kept")

# the phone
w, _ = attempt("ama", "Ama!pass1234", "123456", "192.0.2.50")
j = w.post("/api/mobile/pair/start", json={"password": "Ama!pass1234", "code": "123456", "name": "P", "read_only": True}).json()
t = TestClient(app, base_url="https://testserver").post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
pa = TestClient(app, base_url="https://testserver"); pa.headers.update({"Authorization": "Bearer " + t})
r = pa.get("/api/mobile/v1/signins/known")
check(r.status_code == 200 and r.json()["data"]["failed"][0]["kind"] == "code", "the phone gets the failed attempts")
if FIX:
    fixturesave.save(FIX, "signin_failed_799", r)
check(pa.get("/api/mobile/v1/capabilities").json()["data"]["features"].get("signin_failed") is True, "the phone is told")

# the weekly report
txt = W._signins()
line = [x for x in txt if x.startswith("ama:")][0]
check("4 failed attempts" in line and "1 with the right password (change it)" in line, f"the weekly report's Sign-ins part counts them: {line}")
check('id="failed"' in Path("static/panel.html").read_text() and "d.failed" in Path("static/page/panel.js").read_text(), "the web page shows them")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
