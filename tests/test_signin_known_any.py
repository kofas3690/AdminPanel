"""7.9.92: administrators manage others' known sign-ins (a person who lost a laptop): ?account= on the web and the phone,
the list of accounts for administrators, 403 for everyone else (and for an administrator's look-only phone), 404 for an
account that does not exist, and the audit row names the account. Writes the app's fixture."""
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
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "ama": {"hash": ph.hash("Ama!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, mobile, signin_hooks as H, audit as A, fixturesave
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
    w = login(u, p, "203.0.113.7")
    j = w.post("/api/mobile/pair/start", json={"password": p, "code": "123456", "name": "P", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); c.headers.update({"Authorization": "Bearer " + t}); return c
audit_rows = lambda: [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "signin_known_forgotten"]

ama = login("ama", "Ama!pass1234", "192.0.2.50")
login("ama", "Ama!pass1234", "198.51.100.20", CH)          # ama's lost laptop
boss = login("boss", "Boss!pass123", "203.0.113.7")

# the web
k = boss.get("/api/signinnotice/known", params={"account": "ama"}).json()
check(k["user"] == "ama" and {x["value"] for x in k["browsers"]} == {"Firefox on Windows", "Chrome on Linux"} and k["here"] is None,
      f"an administrator opens another account's lists (without 'you, now'): {k}")
check(k["accounts"] == ["ama", "boss"], f"and gets the accounts to pick from: {k.get('accounts')}")
own = boss.get("/api/signinnotice/known").json()
check(own["user"] == "boss" and own["here"]["browser"] == "Firefox on Windows" and own["accounts"], "their own as before")
r = boss.post("/api/signinnotice/known/forget", json={"kind": "browser", "value": "Chrome on Linux", "account": "ama"})
check(r.status_code == 200 and r.json()["user"] == "ama" and [x["value"] for x in r.json()["browsers"]] == ["Firefox on Windows"], f"and forgets one for them: {r.text[:160]}")
row = audit_rows()
check(len(row) == 1 and row[0]["user"] == "boss" and row[0]["account"] == "ama", f"the audit row names who did it and for whom: {row}")
check(boss.get("/api/signinnotice/known", params={"account": "nobody"}).status_code == 404, "an account that does not exist: 404")
r = ama.get("/api/signinnotice/known", params={"account": "boss"})
check(r.status_code == 403 and "accounts" not in ama.get("/api/signinnotice/known").json(), f"others only their own (no list of accounts): {r.status_code}")
check(ama.post("/api/signinnotice/known/forget", json={"kind": "address", "value": "203.0.113.7", "account": "boss"}).status_code == 403, "nor forget for another")
check(ama.get("/api/signinnotice/known", params={"account": "ama"}).json()["user"] == "ama", "naming oneself is fine")

# the phone
pb, pbro, pa = phone("boss", "Boss!pass123", False), phone("boss", "Boss!pass123", True), phone("ama", "Ama!pass1234", False)
cap = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"].get("signin_known_any")
check(cap(pb) is True and cap(pbro) is False and cap(pa) is False, "capability signin_known_any: administrators on a full phone")
r = pb.get("/api/mobile/v1/signins/known", params={"account": "ama"})
dd = r.json()["data"]
check(r.status_code == 200 and dd["user"] == "ama" and dd["accounts"] == ["ama", "boss"], f"the phone opens another account's lists: {dd}")
if FIX:
    fixturesave.save(FIX, "signin_known_any_792", r)
check(pbro.get("/api/mobile/v1/signins/known", params={"account": "ama"}).status_code == 403, "not from an administrator's look-only phone")
check("accounts" not in pbro.get("/api/mobile/v1/signins/known").json()["data"], "which gets no list of accounts")
check(pa.get("/api/mobile/v1/signins/known", params={"account": "boss"}).status_code == 403, "not for an operator")
F = "/api/mobile/v1/signins/known/forget"
r = pb.post(F, json={"kind": "address", "value": "198.51.100.20", "account": "ama"}, headers={"Idempotency-Key": "known-any-00001"})
check(r.status_code == 200 and "198.51.100.20" not in [x["value"] for x in r.json()["data"]["addresses"]] and r.json()["data"]["addresses"], f"and forgets for them: {r.text[:160]}")
row = audit_rows()
check(len(row) == 2 and row[1]["account"] == "ama" and row[1].get("phone"), "audited with the phone and the account")
check(pa.post(F, json={"kind": "address", "value": "203.0.113.7", "account": "boss"}, headers={"Idempotency-Key": "known-any-00002"}).status_code == 403, "an operator may not")
check(pb.post(F, json={"kind": "address", "value": "x", "account": "nobody"}, headers={"Idempotency-Key": "known-any-00003"}).status_code == 404, "no such account: 404")
check("signin_known_any" in Path("docs/mobile-api-v1.md").read_text(), "the contract has it")
check('id="knownacct"' in Path("static/panel.html").read_text() and "knownFor" in Path("static/page/panel.js").read_text(), "the web page has the account picker")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
