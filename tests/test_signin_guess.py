"""7.9.101: the right password with a wrong code is told at once, not only in the weekly report: someone has the password.
An event for the phones (signin_password_known, critical, opening that account's sign-in history) and, when the sign-in
notices are on, a message on every channel. At most one per account and address in ten minutes. A switch on the Alerts
page turns it off. Only administrators and the account itself see the event. A wrong password alone tells nothing.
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
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "ama": {"hash": ph.hash("Ama!pass1234"), "totp": sec, "role": "viewer"},
                 "kojo": {"hash": ph.hash("Kojo!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, mobile, signin_hooks as H, fixturesave
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
sent = []
H._background = lambda subject, text: sent.append((subject, text))
from app import app
FIX = os.environ.get("FIXDIR")
CH = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
def attempt(u, p, code, ip):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); c.headers.update({"User-Agent": CH})
    return c, c.post("/api/login", json={"username": u, "password": p, "code": code})
def pair(c, pw):
    j = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": "P", "read_only": False}).json()
    t = TestClient(app, base_url="https://testserver").post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    return {"Authorization": f"Bearer {t}"}
phone = TestClient(app, base_url="https://testserver")
def events(h):
    return [e for e in phone.get("/api/mobile/v1/notifications?type=signin_password_known", headers=h).json()["data"]["items"]]

boss, r = attempt("boss", "Boss!pass123", "123456", "192.0.2.10"); check(r.status_code == 200, "boss signs in")
ama, r = attempt("ama", "Ama!pass1234", "123456", "192.0.2.11"); check(r.status_code == 200, "ama signs in")
kojo, r = attempt("kojo", "Kojo!pass1234", "123456", "192.0.2.12"); check(r.status_code == 200, "kojo signs in")
hb, ha, hk = pair(boss, "Boss!pass123"), pair(ama, "Ama!pass1234"), pair(kojo, "Kojo!pass1234")

# a wrong password alone: nothing
attempt("ama", "wrong-guess", "123456", "198.51.100.66")
check(events(hb) == [] and sent == [], "a wrong password alone tells nothing at once")

# the notices are off (the default): the phones are told, no message is sent
attempt("ama", "Ama!pass1234", "000000", "203.0.113.99")
eb = events(hb)
check(len(eb) == 1, f"the right password with a wrong code: one event: {len(eb)}")
e = eb[0] if eb else {}
dl = e.get("deep_link") or {}
check(e.get("severity") == "critical" and dl.get("screen") == "signins" and e.get("target") == {"kind": "account", "name": "ama"},
      f"critical, about the account, opens the sign-in history: {e}")
check(dl.get("params") == {"user": "ama", "ip": "203.0.113.99", "device": "Chrome on Linux"},
      "it names the account, the address and the browser")
check("Someone has the password of ama" == e.get("title"), f"the title says what it means: {e.get('title')}")
check(sent == [], "with the email and chat notices off, no message is sent")
check(len(events(ha)) == 1, "the account itself sees it on its phone")
check(events(hk) == [], "another non-administrator does not (it names an account and an address)")
if FIX:
    fixturesave.save(FIX, "signin_password_known_79101", phone.get("/api/mobile/v1/notifications?type=signin_password_known", headers=hb))

# again from the same place within ten minutes: not again; from another address: yes
attempt("ama", "Ama!pass1234", "000000", "203.0.113.99")
check(len(events(hb)) == 1, "the same account and address within ten minutes: told once")
attempt("ama", "Ama!pass1234", "111111", "203.0.113.100")
check(len(events(hb)) == 2, "another address: told again")
check(H.on_password_known("ama", "203.0.113.99", now=time.time() + 601) is True, "after ten minutes, the same place is told again")

# the notices on: a message too
r = boss.put("/api/signinnotice", json={"enabled": True, "mode": "new", "lockout": True, "phone": True, "password_known": True})
check(r.status_code == 200 and r.json()["password_known"] is True, "the setting is saved and shown")
attempt("kojo", "Kojo!pass1234", "000000", "198.51.100.5")
check(len(sent) == 1 and "someone has the password of kojo" in sent[0][0] and "198.51.100.5" in sent[0][1] and "Kojo!pass1234" not in sent[0][1] and "Browser: Chrome on Linux" in sent[0][1],
      f"a message on the channels, without the password: {sent[:1]}")
check(len(events(hk)) == 1 and len(events(ha)) == 3, "kojo sees his own, ama still sees only her three")

# switched off
r = boss.put("/api/signinnotice", json={"enabled": True, "mode": "new", "lockout": True, "phone": True, "password_known": False})
check(r.json()["password_known"] is False, "switched off")
n, m = len(events(hb)), len(sent)
attempt("kojo", "Kojo!pass1234", "000000", "198.51.100.6")
check(len(events(hb)) == n and len(sent) == m, "switched off: neither event nor message")
f = kojo.get("/api/signinnotice/known").json()["failed"]
check(f and f[0]["ip"] == "198.51.100.6" and f[0]["kind"] == "code", "it is still in the failed attempts")

# phones off, notices on: only the message
boss.put("/api/signinnotice", json={"enabled": True, "mode": "new", "lockout": True, "phone": False, "password_known": True})
attempt("kojo", "Kojo!pass1234", "000000", "198.51.100.7")
check(len(events(hb)) == n and len(sent) == m + 1, "phones off: only the message")

# an older web page that leaves the switch out keeps it on
r = boss.put("/api/signinnotice", json={"enabled": False, "mode": "new", "lockout": True, "phone": True})
check(r.json()["password_known"] is True, "a save without the switch keeps it on")

# never breaks signing in
H.get = lambda: (_ for _ in ()).throw(RuntimeError("boom"))
_, r = attempt("kojo", "Kojo!pass1234", "000000", "198.51.100.8")
check(r.status_code == 401, f"a failure in the alert does not change the sign-in's answer: {r.status_code}")

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
