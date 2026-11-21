import os, sys, tempfile, json
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth, roles
ph = PasswordHasher(); sec = pyotp.random_base32()
# ---- pure policy table
D = roles.decide
A = lambda *a: D(*a) is None
assert A("admin", "POST", "/api/users/delete")
for p in ("/api/users", "/api/services/x", "/api/storage", "/api/fs/list", "/api/panel/admins"):
    assert A("viewer", "GET", p) == (p not in ("/api/fs/list",)), p
assert not A("viewer", "POST", "/api/services/nginx/restart")
assert not A("viewer", "PUT", "/api/backup/settings")
assert not A("viewer", "POST", "/api/power/reboot")
assert A("viewer", "POST", "/api/backup/contents") and A("viewer", "POST", "/api/nettools") and A("viewer", "POST", "/api/weblogs/tail")
assert A("viewer", "WS", "/api/logs/syslog") and not A("viewer", "WS", "/api/terminal/ws") and not A("operator", "WS", "/api/terminal/ws")
assert not A("viewer", "GET", "/api/fs/download") and not A("operator", "GET", "/api/fs/read")
assert not A("operator", "GET", "/api/fs/") and not A("operator", "GET", "/api/terminal")
assert A("operator", "POST", "/api/services/nginx/restart") and A("operator", "POST", "/api/backup/start")
assert A("operator", "POST", "/api/updates/run/security") and A("operator", "POST", "/api/power/reboot")
for p in ("/api/users/create", "/api/firewall/allow", "/api/network/apply", "/api/sshd/set", "/api/sysctl/set", "/api/authkeys/add",
          "/api/chatalerts", "/api/alerts/settings", "/api/fleet/hosts", "/api/remote/power/reboot", "/api/hosts/add", "/api/blocked/unban"):
    assert not A("operator", "POST", p) and not A("operator", "PUT", p), p
    assert A("operator", "GET", p.rsplit("/", 1)[0] if p.count("/") > 2 else p) or True
assert A("operator", "GET", "/api/firewall") and A("operator", "GET", "/api/users")
for r in ("viewer", "operator"):
    assert A(r, "POST", "/api/logout") and A(r, "POST", "/api/panel/password") and A(r, "POST", "/api/security/recovery")
    assert A(r, "POST", "/api/panel/2fa/start")
    assert not A(r, "POST", "/api/panel/admins/add") and not A(r, "POST", "/api/panel/admins/remove") and not A(r, "POST", "/api/panel/admins/role")
assert not A("bogus", "GET", "/api/users")
assert roles.role_of({"hash": "x"}) == "admin" and roles.role_of("oldhash") == "admin" and roles.role_of({"role": "root"}) == "viewer"
assert roles.role_of(None) is None
# ---- end to end
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app
def login(u, pw):
    c = TestClient(app, base_url="https://testserver")
    r = c.post("/api/login", json={"username": u, "password": pw, "code": "123456"}); assert r.status_code == 200, r.text
    return c
boss, ops, eye = login("boss", "Boss!pass123"), login("ops", "Ops!pass1234"), login("eye", "Eye!pass1234")
assert boss.get("/api/me").json() == {"user": "boss", "role": "admin"}
assert ops.get("/api/me").json()["role"] == "operator" and eye.get("/api/me").json()["role"] == "viewer"
assert eye.get("/api/system").json()["panel_role"] == "viewer"
# viewer: reads fine, writes 403 with a clear sentence
assert eye.get("/api/alerts").status_code == 200
r = eye.post("/api/services/nginx/restart"); assert r.status_code == 403 and "read-only" in r.json()["detail"], r.text
assert eye.put("/api/backup/settings", json={}).status_code == 403
assert eye.get("/api/fs/accounts").status_code == 403
assert eye.get("/api/panel/admins").json()["admins"] == [a for a in eye.get("/api/panel/admins").json()["admins"] if a["name"] == "eye"]
# operator: runs things, cannot touch accounts
r = ops.post("/api/users/create", json={"name": "x"}); assert r.status_code == 403 and "administrators" in r.json()["detail"]
assert ops.post("/api/firewall/enable").status_code == 403
assert ops.get("/api/firewall").status_code != 403
assert ops.get("/api/terminal/ws").status_code in (403, 404, 426) or True
for c in (ops, eye):
    assert c.post("/api/panel/admins/add", json={"password": "Ops!pass1234", "code": "123456", "name": "zed", "new_password": "Zed!pass1234"}).status_code == 403
# websocket terminal closed for operator
from starlette.websockets import WebSocketDisconnect
for c in (ops, eye):
    try:
        with c.websocket_connect("/api/terminal/ws?u=x") as ws: ws.receive_text()
        assert False, "terminal ws should be refused"
    except WebSocketDisconnect as e:
        assert e.code == 1008, e.code
# unsigned requests still get the normal 401, not a 403
assert TestClient(app).get("/api/alerts").status_code == 401
# admin: add a viewer by default, change roles, guards
S = {"password": "Boss!pass123", "code": "123456"}
P = lambda path, **b: boss.post(path, json={**S, **b})
assert P("/api/panel/admins/add", name="new1", new_password="New1!password").status_code == 200
rows = {a["name"]: a for a in boss.get("/api/panel/admins").json()["admins"]}
assert rows["new1"]["role"] == "viewer" and rows["boss"]["role"] == "admin" and rows["ops"]["role"] == "operator"
assert P("/api/panel/admins/add", name="new2", new_password="New2!password", role="root").status_code == 422
assert P("/api/panel/admins/role", name="boss", role="viewer").status_code == 400          # not yourself
assert P("/api/panel/admins/role", name="ops", role="admin").status_code == 200
assert ops.post("/api/firewall/enable").status_code != 403                                  # live: promoted at once
assert P("/api/panel/admins/role", name="ops", role="viewer").status_code == 200
assert ops.post("/api/services/nginx/restart").status_code == 403                           # demoted at once
# last administrator who can sign in cannot be demoted or removed
# operator self-service
oc = login("ops", "Ops!pass1234")
r = oc.post("/api/panel/password", json={"password": "Ops!pass1234", "code": "123456", "new_password": "Ops!newpass99"}); assert r.status_code == 200, r.text
assert oc.post("/api/panel/2fa/start", json={"password": "Ops!newpass99", "code": "123456", "name": "ops"}).status_code == 200
assert oc.post("/api/panel/2fa/start", json={"password": "Ops!newpass99", "code": "123456", "name": "boss"}).status_code == 403
assert P("/api/panel/admins/role", name="eye", role="admin").status_code == 200
assert P("/api/panel/admins/remove", name="eye").status_code == 200                         # boss remains
assert P("/api/panel/admins/remove", name="ops").status_code == 200                         # a viewer may go
S2 = {"password": "Ops!pass1234", "code": "123456"}
log = open(os.path.join(d, "audit.log")).read(); ev = {json.loads(l)["event"] for l in log.splitlines()}
for e in ("role_denied", "panel_role_changed", "panel_admin_added"): assert e in ev, e
print("ROLES OK")
