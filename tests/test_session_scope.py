"""7.9.97: the Security page's sessions: an administrator sees and ends every account's sessions; anyone else only
their own. Before, any account (even a viewer) saw every session with its address and browser, and could sign out an
administrator, or everyone with "Sign out other sessions"."""
import json, os, sys, tempfile
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp, auth
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "viv": {"hash": ph.hash("Viv!pass1234"), "totp": sec, "role": "viewer"},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
import audit as A
from app import app
def login(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
alive = lambda c: c.get("/api/security/status").status_code == 200
boss, viv, viv2, ops = login("boss", "Boss!pass123"), login("viv", "Viv!pass1234"), login("viv", "Viv!pass1234"), login("ops", "Ops!pass1234")
S = "/api/security/status"
sv = viv.get(S).json()
check({s["user"] for s in sv["sessions"]} == {"viv"} and len(sv["sessions"]) == 2 and sv["all_accounts"] is False, "a viewer sees only their own sessions")
check({a["user"] for a in sv["activity"]} == {"viv"}, "and only their own sign-in activity")
sb = boss.get(S).json()
check({s["user"] for s in sb["sessions"]} == {"boss", "viv", "ops"} and sb["all_accounts"] is True, "an administrator sees every account's")
bid = [s["id"] for s in sb["sessions"] if s["user"] == "boss"][0]
check(viv.post("/api/security/sessions/revoke", json={"id": bid}).status_code == 404 and alive(boss), "a viewer cannot sign out an administrator")
check(ops.post("/api/security/sessions/revoke", json={"id": bid}).status_code == 404 and alive(boss), "nor can an operator")
r = viv.post("/api/security/sessions/revoke-others")
check(r.status_code == 200 and r.json()["count"] == 1 and not alive(viv2) and alive(viv) and alive(boss) and alive(ops), "Sign out other sessions: a viewer's own only")
vid = [s["id"] for s in boss.get(S).json()["sessions"] if s["user"] == "viv"][0]
check(boss.post("/api/security/sessions/revoke", json={"id": vid}).status_code == 200 and not alive(viv), "an administrator ends anyone's")
oid = [s["id"] for s in ops.get(S).json()["sessions"] if s["user"] == "ops"]
check(len(oid) == 1, "an operator sees their own")
r = boss.post("/api/security/sessions/revoke-others")
check(r.status_code == 200 and not alive(ops) and alive(boss), "an administrator's Sign out other sessions still covers every account")
row = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "session_revoked" and "scope" in x]
check([x["scope"] for x in row] == ["own", "all accounts"], f"the audit row says which: {row}")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
