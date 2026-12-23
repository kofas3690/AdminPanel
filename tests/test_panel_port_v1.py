"""7.9.83: the panel's port on the phone: GET /api/mobile/v1/panelport for any phone, and Close the old port for
administrators on a full phone, never from the old port itself."""
import json, os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
ST = tempfile.mkdtemp(); os.environ["ADMINPANEL_STATE"] = ST
sys.path.insert(0, os.getcwd())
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
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, mobile, panelport as PP, audit as A, fixturesave
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
from app import app
FIX = os.environ.get("FIXDIR")
def phone(u, p, ro=False):
    w = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert w.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    j = w.post("/api/mobile/pair/start", json={"password": p, "code": "123456", "name": "P", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); c.headers.update({"Authorization": "Bearer " + t}); return c
pb, pro, po = phone("boss", "Boss!pass123"), phone("boss", "Boss!pass123", ro=True), phone("ops", "Ops!pass1234")
until = int(time.time()) + 14 * 86400
Path(ST, "port").write_text("9443\n"); Path(ST, "port-old").write_text(f"8443 {until}\n")
CALLS = []
def fake_helper(*a, timeout=260):
    CALLS.append(a); Path(ST, "port-old").unlink(); return {"port": 9443, "old": None}
PP.helper = fake_helper
G = "/api/mobile/v1/panelport"; C = G + "/close-old"
r = po.get(G, headers={"X-Panel-Port": "9443"})
dd = r.json()["data"]
check(r.status_code == 200 and dd == {"port": 9443, "old": 8443, "until": until, "here": 9443, "moved": None}, f"any phone sees the port: {dd}")
if FIX:
    fixturesave.save(FIX, "panelport_783", r)
d2 = po.get(G, headers={"X-Panel-Port": "8443"}).json()["data"]
check(d2["here"] == 8443 and d2["moved"] == {"port": 9443, "until": until}, f"on the old port: moved: {d2}")
caps = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]
check(caps(pb)["capabilities"]["panelport_close"] and not caps(pro)["capabilities"]["panelport_close"] and not caps(po)["capabilities"]["panelport_close"]
      and caps(po)["features"]["panel_port"], "closing: administrators on a full phone")
K = [0]
def key():
    K[0] += 1; return {"Idempotency-Key": f"pport-{K[0]:05d}-x", "X-Panel-Port": "9443"}
check(po.post(C, headers=key()).status_code == 403 and pro.post(C, headers=key()).status_code == 403 and not CALLS, "an operator, or a look-only phone: 403")
check(pb.post(C, headers={"X-Panel-Port": "9443"}).status_code == 400 and not CALLS, "an Idempotency-Key is needed")
r = pb.post(C, headers={**key(), "X-Panel-Port": "8443"})
check(r.status_code == 409 and "still uses the old port 8443" in r.json()["error"]["message"] and not CALLS, f"not from the old port itself: {r.text[:200]}")
h = key()
r = pb.post(C, headers=h)
check(r.status_code == 200 and r.json()["data"]["old"] is None and r.json()["data"]["port"] == 9443 and CALLS == [("close-old",)], f"closed: {r.text[:200]}")
if FIX:
    fixturesave.save(FIX, "panelport_closed_783", r)
check(pb.post(C, headers=h).headers.get("Idempotent-Replay") == "true" and len(CALLS) == 1, "the same key replays")
check(pb.post(C, headers=key()).status_code == 409, "nothing left to close: 409")
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "panel_port_close_old"]
check(len(rows) == 1 and rows[0]["phone"] and rows[0]["target"] == "8443", f"the audit log: {rows}")
check(pb.post(G + "/move", json={"port": 10443}, headers=key()).status_code in (404, 405), "moving the port is not offered to phones")
doc = Path("docs/mobile-api-v1.md").read_text()
check("/panelport/close-old" in doc and "panelport_close" in doc, "the contract has it")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
