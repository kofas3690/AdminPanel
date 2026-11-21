import os, sys, tempfile, json, stat
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth, ipallow
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
# unit
n = ipallow.parse_entry
assert str(n("10.1.2.3")) == "10.1.2.3/32" and str(n("10.1.2.99/24")) == "10.1.2.0/24" and str(n("2001:db8::1")) == "2001:db8::1/128"
for bad in ("", "a b", "300.1.1.1", "hello", "1.2.3.4/33", "::ffff:1.2.3.4", "x" * 70): 
    try: n(bad); assert False, bad
    except ValueError: pass
assert str(ipallow.norm_ip("::ffff:10.0.0.9")) == "10.0.0.9"
from app import app
def cli(ip): return TestClient(app, base_url="https://testserver", client=(ip, 5555))
def login(c, u, p):
    r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text; return c
S = {"password": "Boss!pass123", "code": "123456"}
A = cli("203.0.113.7"); login(A, "boss", "Boss!pass123")
assert A.get("/api/ipallow").json() == {"enabled": False, "entries": [], "your_ip": "203.0.113.7", "on_this_machine": False, "max": 50}
put = lambda c, **b: c.put("/api/ipallow", json={**S, **b})
# validation + lock-out protection
assert put(A, enabled=True, entries=[]).status_code == 400
r = put(A, enabled=True, entries=["198.51.100.0/24"]); assert r.status_code == 400 and "203.0.113.7" in r.json()["detail"], r.text
assert put(A, enabled=True, entries=["nonsense"]).status_code == 400
assert put(A, enabled=True, entries=["10.0.0.1"] * 51).status_code == 422
assert not os.path.exists(ipallow.FILE)
assert A.put("/api/ipallow", json={"password": "wrong", "code": "123456", "enabled": True, "entries": ["203.0.113.7"]}).status_code == 401
r = put(A, enabled=True, entries=["203.0.113.0/24", "198.51.100.5", "203.0.113.0/24", " ", "2001:db8::/32"]); assert r.status_code == 200, r.text
assert r.json()["entries"] == ["203.0.113.0/24", "198.51.100.5/32", "2001:db8::/32"]
assert oct(stat.S_IMODE(os.stat(ipallow.FILE).st_mode)) == "0o600"
# enforcement
assert A.get("/api/me").status_code == 200                                   # inside the network
assert cli("198.51.100.5").get("/login.html").status_code == 200             # listed host
assert cli("2001:db8::55").get("/login.html").status_code == 200             # IPv6 range
assert cli("::ffff:203.0.113.9").get("/login.html").status_code == 200       # mapped form of a listed IPv4
for ip in ("198.51.100.6", "8.8.8.8", "2001:db9::1", "garbage"):
    r = cli(ip).get("/login.html"); assert r.status_code == 403 and "approved addresses" in r.text, (ip, r.status_code)
    assert cli(ip).post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 403
assert cli("127.0.0.1").get("/login.html").status_code == 200                # this machine is always allowed
assert cli("::1").get("/login.html").status_code == 200
assert cli("127.0.0.1").get("/api/ipallow").status_code == 401               # reaches the app, just not signed in
# websocket from outside is closed
from starlette.websockets import WebSocketDisconnect
try:
    with cli("8.8.8.8").websocket_connect("/api/logs/syslog") as ws: ws.receive_text()
    assert False
except WebSocketDisconnect as e: assert e.code == 1008
# a stolen cookie from outside is no good either
cookie = A.cookies.get("session"); B = cli("8.8.8.8"); B.cookies.set("session", cookie)
assert B.get("/api/me").status_code == 403
# operators cannot read or change it
O = cli("203.0.113.8"); login(O, "ops", "Ops!pass1234")
assert O.get("/api/ipallow").status_code == 403 and O.put("/api/ipallow", json={**S, "enabled": False, "entries": []}).status_code == 403
# turning it off, and the server-side switch (file removed) both open it again
assert put(A, enabled=False, entries=[]).status_code == 200 and cli("8.8.8.8").get("/login.html").status_code == 200
put(A, enabled=True, entries=["203.0.113.0/24"]); assert cli("8.8.8.8").get("/login.html").status_code == 403
os.remove(ipallow.FILE); assert cli("8.8.8.8").get("/login.html").status_code == 200
# corrupt file does not take the panel down
open(ipallow.FILE, "w").write("{not json"); assert cli("8.8.8.8").get("/login.html").status_code == 200
os.remove(ipallow.FILE)
put(A, enabled=True, entries=["203.0.113.0/24"]); cli("9.9.9.9").get("/x"); cli("9.9.9.9").get("/y")
lines = [json.loads(l) for l in open(os.path.join(d, "audit.log"))]
den = [l for l in lines if l["event"] == "ip_denied" and l["ip"] == "9.9.9.9"]; assert len(den) == 1, den   # rate limited
assert any(l["event"] == "ipallow_changed" and l["user"] == "boss" for l in lines)
print("IPALLOW OK")
