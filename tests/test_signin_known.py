"""7.9.89: known sign-in places and browsers. Each account sees the addresses and browsers it has signed in from, with
first and last seen (web: Panel access, "Where I have signed in from"; phone: GET /api/mobile/v1/signins/known), and can
forget one, so the next sign-in from it gets a notice again (a lost laptop). Every role, own account only. Writes the
app's fixtures."""
import json, os, sys, tempfile, time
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
import paneladmin, mobile, signin_hooks as H, mobileevents as E, audit as A, fixturesave
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
H._background = lambda subject, text: None
from app import app
FIX = os.environ.get("FIXDIR")
FF = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0"
CH = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

def login(u, p, ip, ua):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); c.headers.update({"User-Agent": ua})
    r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text
    return c
def phone(u, p, ro, ip="203.0.113.7"):
    w = login(u, p, ip, FF)
    j = w.post("/api/mobile/pair/start", json={"password": p, "code": "123456", "name": "P", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); c.headers.update({"Authorization": "Bearer " + t}); return c
news = lambda: [r[0] for r in E.q("SELECT detail FROM events WHERE type='signin_new' ORDER BY seq")]

# an older list (two items, before 7.9.89) still works
H.known["ama"] = [["192.0.2.50", 1700000000]]
H.known_devices["ama"] = [["Firefox on Windows", 1700000000]]
a1 = login("ama", "Ama!pass1234", "192.0.2.50", FF)
k = a1.get("/api/signinnotice/known").json()
check(k["user"] == "ama" and k["addresses"][0]["value"] == "192.0.2.50" and k["addresses"][0]["first"] == 1700000000
      and k["addresses"][0]["last"] >= int(time.time()) - 5, f"an older list keeps working, and gains when last seen: {k['addresses']}")
check(k["here"] == {"address": "192.0.2.50", "browser": "Firefox on Windows"}, f"which one is this: {k['here']}")
login("ama", "Ama!pass1234", "198.51.100.20", CH)
k = a1.get("/api/signinnotice/known").json()
check([x["value"] for x in k["addresses"]] == ["198.51.100.20", "192.0.2.50"] and [x["value"] for x in k["browsers"]] == ["Chrome on Linux", "Firefox on Windows"],
      f"most recently seen first: {k}")
check(len(news()) == 1, "(the new address and browser gave a notice, as before)")

# forget one, as a viewer, on the web
r = a1.post("/api/signinnotice/known/forget", json={"kind": "browser", "value": "Chrome on Linux"})
check(r.status_code == 200 and [x["value"] for x in r.json()["browsers"]] == ["Firefox on Windows"], f"a viewer forgets a browser of their own: {r.status_code} {r.text[:150]}")
check(a1.post("/api/signinnotice/known/forget", json={"kind": "browser", "value": "Chrome on Linux"}).status_code == 404, "twice: not in the list")
check(a1.post("/api/signinnotice/known/forget", json={"kind": "cookie", "value": "x"}).status_code == 422, "only addresses and browsers")
check(a1.post("/api/signinnotice", json={}).status_code in (403, 405) and a1.put("/api/signinnotice", json={"enabled": True}).status_code == 403,
      "the notice settings stay for administrators")
login("ama", "Ama!pass1234", "198.51.100.20", CH)
check(len(news()) == 2 and "Chrome on Linux" in news()[-1], f"the next sign-in from it gets a notice again: {news()[-1:]}")
row = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "signin_known_forgotten"]
check(len(row) == 1 and row[0]["user"] == "ama" and row[0]["kind"] == "browser", f"recorded in the audit log: {row}")

boss = login("boss", "Boss!pass123", "203.0.113.7", FF)
kb = boss.get("/api/signinnotice/known").json()
check(kb["user"] == "boss" and all(x["value"] != "198.51.100.20" for x in kb["addresses"]), "each account sees only its own")

# the phone
pa = phone("ama", "Ama!pass1234", ro=True, ip="192.0.2.50")
r = pa.get("/api/mobile/v1/signins/known")
dd = r.json()["data"]
check(r.status_code == 200 and dd["user"] == "ama" and len(dd["addresses"]) == 2 and len(dd["browsers"]) == 2, f"the phone sees its account's lists: {dd}")
if FIX:
    fixturesave.save(FIX, "signin_known_789", r)
F = "/api/mobile/v1/signins/known/forget"
check(pa.post(F, json={"kind": "address", "value": "198.51.100.20"}).status_code == 400, "an Idempotency-Key is needed")
h = {"Idempotency-Key": "known-forget-00001"}
r = pa.post(F, json={"kind": "address", "value": "198.51.100.20"}, headers=h)
check(r.status_code == 200 and [x["value"] for x in r.json()["data"]["addresses"]] == ["192.0.2.50"], f"a look-only phone may forget (it only makes notices more watchful): {r.text[:160]}")
if FIX:
    fixturesave.save(FIX, "signin_known_forgot_789", r)
check(pa.post(F, json={"kind": "address", "value": "198.51.100.20"}, headers=h).headers.get("Idempotent-Replay") == "true", "the same key replays")
check(pa.post(F, json={"kind": "address", "value": "198.51.100.20"}, headers={"Idempotency-Key": "known-forget-00002"}).status_code == 404, "already gone: 404")
row = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "signin_known_forgotten"]
check(len(row) == 2 and row[1].get("phone"), "the phone is in the audit row")
check(pa.get("/api/mobile/v1/capabilities").json()["data"]["features"].get("signin_known") is True, "the phone is told")
for i in range(60):
    H._learn(H.known, "x", f"192.0.2.{i}")
check(len(H.known.get("x")) == H.MAX_KNOWN, "at most 50 kept")
doc = Path("docs/mobile-api-v1.md").read_text()
check("/signins/known/forget" in doc, "the contract has it")
check('id="known"' in Path("static/panel.html").read_text() and "loadKnown()" in Path("static/page/panel.js").read_text(), "the web page shows it")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
