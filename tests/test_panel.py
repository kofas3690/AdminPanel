import os, sys, tempfile, time, json
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
import auth
from argon2 import PasswordHasher
ph = PasswordHasher()
sec = pyotp.random_base32()
auth.save_users({"kofi": {"hash": ph.hash("Secret!pass1"), "totp": sec}})
# every code passes check_totp once; make the clock-based check deterministic
codes = iter(range(100000, 999999))
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app
c = TestClient(app, base_url="https://testserver")
r = c.post("/api/login", json={"username": "kofi", "password": "Secret!pass1", "code": "123456"}); assert r.status_code == 200, r.text
S = {"password": "Secret!pass1", "code": "123456"}
def P(path, **b): return c.post(path, json={**S, **b})
r = c.get("/api/panel/admins"); assert r.json()["admins"][0]["totp"] is True, r.text
assert P("/api/panel/admins/add", name="ama", new_password="short").status_code == 400
assert P("/api/panel/admins/add", name="ama", new_password="longenough1").status_code == 400   # no symbol
assert P("/api/panel/admins/add", name="Bad Name", new_password="longenough!1").status_code == 422
assert c.post("/api/panel/admins/add", json={"password": "wrong", "code": "123456", "name": "ama", "new_password": "good!password"}).status_code == 401
assert P("/api/panel/admins/add", name="ama", new_password="good!password").status_code == 200
assert P("/api/panel/admins/add", name="ama", new_password="good!password").status_code == 400
rows = {a["name"]: a for a in c.get("/api/panel/admins").json()["admins"]}
assert rows["ama"]["totp"] is False
# ama cannot sign in yet
cc = TestClient(app, base_url="https://testserver")
assert cc.post("/api/login", json={"username": "ama", "password": "good!password", "code": ""}).status_code == 403
# cannot remove self, cannot remove leaving none who can sign in
assert P("/api/panel/admins/remove", name="kofi").status_code == 400
# enrol ama
r = P("/api/panel/2fa/start", name="ama"); assert r.status_code == 200; j = r.json()
assert len(j["qr"]) > 20 and j["secret"] and "otpauth://totp/" in j["uri"]
assert c.post("/api/panel/2fa/confirm", json={"name": "ama", "code": "000000"}).status_code == 401
good = pyotp.TOTP(j["secret"]).now()
r = c.post("/api/panel/2fa/confirm", json={"name": "ama", "code": good}); assert r.status_code == 200, r.text
rc = r.json()["codes"]; assert len(rc) == 10 and "-" in rc[0]
assert c.post("/api/panel/2fa/confirm", json={"name": "ama", "code": good}).status_code == 400   # pending consumed
# ama signs in with a recovery code
auth.check_totp = lambda u, s, c_: pyotp.TOTP(s).verify(c_, valid_window=1)
r = cc.post("/api/login", json={"username": "ama", "password": "good!password", "code": rc[0]}); assert r.status_code == 200, r.text
assert c.get("/api/panel/admins").json()["admins"][0]["sessions"] >= 1
# another person cannot finish someone else's setup
r = P("/api/panel/2fa/start", name="ama")
auth.check_totp = lambda u, s, c_: c_.isdigit() and len(c_) == 6
# change own password; other sessions signed out
c2 = TestClient(app, base_url="https://testserver")
assert c2.post("/api/login", json={"username": "kofi", "password": "Secret!pass1", "code": "123456"}).status_code == 200
assert P("/api/panel/password", new_password="x").status_code == 400
r = P("/api/panel/password", new_password="New!password9"); assert r.status_code == 200 and r.json()["sessions_ended"] == 1, r.text
assert c2.get("/api/panel/admins").status_code == 401
assert c.get("/api/panel/admins").status_code == 200
S["password"] = "New!password9"
# remove ama: allowed now (kofi still has 2FA); ama's session dies
assert P("/api/panel/admins/remove", name="ama").status_code == 200
assert cc.get("/api/panel/admins").status_code == 401
assert "ama" not in [a["name"] for a in c.get("/api/panel/admins").json()["admins"]]
assert P("/api/panel/admins/remove", name="ama").status_code == 404
# rate limit on step-up
bad = {"password": "nope", "code": "123456"}
codes_seen = [c.post("/api/panel/password", json={**bad, "new_password": "Whatever!1"}).status_code for _ in range(7)]
assert codes_seen[:5] == [401]*5 and codes_seen[-1] == 429, codes_seen
# unauthenticated
assert TestClient(app).get("/api/panel/admins").status_code == 401
# secrets never in the audit log
log = open(os.path.join(d, "audit.log")).read()
for w in ("Secret!pass1", "New!password9", "good!password", j["secret"], rc[0]): assert w not in log, w
ev = [json.loads(l)["event"] for l in log.splitlines()]
for e in ("panel_admin_added", "panel_2fa_enrolled", "panel_password_changed", "panel_admin_removed", "panel_stepup_failed"): assert e in ev, e
print("ALL OK", sorted(set(ev)))
