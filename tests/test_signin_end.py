"""7.9.97: end a session from Recent sign-ins: on the web (one's own, administrators anyone's; not the session asking)
and on the phone (own from any phone; another account's from an administrator's full phone). Only a session of that
account and in its history; audited. Writes the app's fixture."""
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
    w = login(u, p, "192.0.2.50")
    j = w.post("/api/mobile/pair/start", json={"password": p, "code": "123456", "name": "P", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); c.headers.update({"Authorization": "Bearer " + t}); return c
alive = lambda c: c.get("/api/signinnotice/known").status_code == 200
revoked = lambda: [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "session_revoked"]

a1 = login("ama", "Ama!pass1234", "192.0.2.50")
time.sleep(1.1)
a2 = login("ama", "Ama!pass1234", "198.51.100.20", CH)          # the one ama does not recognise
rec = a1.get("/api/signinnotice/known").json()["recent"]
other = [r for r in rec if r["session"] == "active"]
check(len(other) == 1 and other[0]["ip"] == "198.51.100.20" and len(other[0]["id"]) == 16 and "id" not in [r for r in rec if r["session"] == "this"][0],
      f"a still-signed-in row has its id; this one does not: {rec}")
me = [r for r in rec if r["session"] == "this"][0]
E = "/api/signinnotice/known/end"
r = a1.post(E, json={"id": other[0]["id"]})
check(r.status_code == 200 and not alive(a2) and alive(a1), f"a viewer ends their own other session: {r.status_code}")
check([x["session"] for x in r.json()["recent"] if x["ip"] == "198.51.100.20"] == ["ended"], "and it shows as ended")
check(a1.post(E, json={"id": other[0]["id"]}).status_code == 404, "twice: already ended")
mine = (auth.sessions.stored_key(a1.cookies.get("session")))[:16]
check(a1.post(E, json={"id": mine}).status_code == 400, "not the session asking (that is Log out)")
check(a1.post(E, json={"id": "xyz"}).status_code == 422, "only session ids")

boss = login("boss", "Boss!pass123", "203.0.113.7")
bid = (auth.sessions.stored_key(boss.cookies.get("session")))[:16]
check(a1.post(E, json={"id": bid, "account": "boss"}).status_code == 403 and alive(boss), "others cannot end another account's session")
check(a1.post(E, json={"id": bid}).status_code == 404 and alive(boss), "nor by naming it as their own (not in their history)")
a3 = login("ama", "Ama!pass1234", "198.51.100.20", CH)
r = boss.get("/api/signinnotice/known", params={"account": "ama"}).json()
sid = [x for x in r["recent"] if x["session"] == "active" and x["ip"] == "198.51.100.20"][0]["id"]
r = boss.post(E, json={"id": sid, "account": "ama"})
check(r.status_code == 200 and not alive(a3), "an administrator ends another account's session")
row = revoked()
check(len(row) == 2 and row[0]["user"] == "ama" and row[1]["user"] == "boss" and row[1]["account"] == "ama" and row[1]["reason"] == "from recent sign-ins", f"audited: {row}")

# the phone
a4 = login("ama", "Ama!pass1234", "198.51.100.20", CH)
pa = phone("ama", "Ama!pass1234", ro=True)
dd = pa.get("/api/mobile/v1/signins/known").json()["data"]
act = [x for x in dd["recent"] if x["session"] == "active" and x["ip"] == "198.51.100.20"]
check(len(act) == 1 and act[0].get("id"), "the phone sees the id of a still-signed-in session")
P = "/api/mobile/v1/signins/end"
check(pa.post(P, json={"id": act[0]["id"]}).status_code == 400, "an Idempotency-Key is needed")
h = {"Idempotency-Key": "end-ses-00001"}
r = pa.post(P, json={"id": act[0]["id"]}, headers=h)
check(r.status_code == 200 and not alive(a4), f"a look-only phone ends its own account's session (as Not me): {r.text[:120]}")
if FIX:
    fixturesave.save(FIX, "signin_end_797", r)
check(pa.post(P, json={"id": act[0]["id"]}, headers=h).headers.get("Idempotent-Replay") == "true", "the same key replays")
check(pa.post(P, json={"id": bid, "account": "boss"}, headers={"Idempotency-Key": "end-ses-00002"}).status_code == 403 and alive(boss), "not another account's")
pb = phone("boss", "Boss!pass123", ro=False)
a5 = login("ama", "Ama!pass1234", "198.51.100.20", CH)
sid = [x for x in pb.get("/api/mobile/v1/signins/known", params={"account": "ama"}).json()["data"]["recent"] if x["session"] == "active" and x["ip"] == "198.51.100.20"][0]["id"]
r = pb.post(P, json={"id": sid, "account": "ama"}, headers={"Idempotency-Key": "end-ses-00003"})
check(r.status_code == 200 and not alive(a5) and revoked()[-1].get("phone"), "an administrator's full phone ends another account's session, audited with the phone")
check(pa.get("/api/mobile/v1/capabilities").json()["data"]["features"].get("signin_end_session") is True, "the phone is told")
check("End it" in Path("static/page/panel.js").read_text() and "/signins/end" in Path("docs/mobile-api-v1.md").read_text(), "the web page and the contract")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
