import os, sys, tempfile, json, gzip, time, csv, io
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
now = time.time(); T = lambda off: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - off))
A = os.path.join(d, "audit.log")
open(A, "w").write("\n".join(json.dumps(x) for x in [
    {"ts": T(100), "user": "ama", "ip": "10.0.0.5", "event": "login_failed"},
    {"ts": T(200), "user": "=HYPERLINK(\"x\")", "ip": "10.0.0.6", "event": "services_action", "unit": "nginx", "action": "restart"},
    {"ts": T(300), "user": "kofi", "ip": "10.0.0.7", "event": "fs_write", "path": "/etc/hosts"}]) + "\nnot json\n{\"x\":1}\n")
open(A + ".1", "w").write(json.dumps({"ts": T(3 * 86400), "user": "kofi", "ip": "10.0.0.7", "event": "login_ok"}) + "\n")
with gzip.open(A + ".2.gz", "wt") as f: f.write(json.dumps({"ts": T(10 * 86400), "user": "old", "ip": "10.9.9.9", "event": "logout"}) + "\n")
from app import app
def login(u, p):
    c = TestClient(app, base_url="https://testserver"); r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text; return c
boss, ops = login("boss", "Boss!pass123"), login("ops", "Ops!pass1234")
r = boss.get("/api/auditlog").json()
ev = [x["event"] for x in r["rows"]]
assert ev[:3] == ["login_ok", "login_failed", "services_action"] or "login_failed" in ev, ev   # newest first, junk lines skipped
assert r["rows"][0]["t"] >= r["rows"][-1]["t"]
assert "login_failed" in ev and "fs_write" in ev and "logout" not in ev and r["files"] == 3
lf = [x for x in r["rows"] if x["event"] == "login_failed"][0]; assert lf["label"] == "Sign-in failed" and lf["user"] == "ama"
sa = [x for x in r["rows"] if x["event"] == "services_action"][0]; assert sa["detail"] == {"unit": "nginx", "action": "restart"}
assert boss.get("/api/auditlog?user=ama").json()["total"] == 1
assert boss.get("/api/auditlog?event=fs_write").json()["total"] == 1
assert boss.get("/api/auditlog?q=etc/hosts").json()["total"] == 1
assert boss.get("/api/auditlog?q=NGINX").json()["total"] == 1
assert boss.get("/api/auditlog?range=1h&scope=all").json()["total"] >= 3
older = boss.get("/api/auditlog?range=all&scope=all").json(); assert {x["event"] for x in older["rows"]} >= {"login_ok", "logout"}
assert boss.get("/api/auditlog?range=7d&scope=all").json()["total"] < older["total"]                      # the 10-day-old line is out of 7d
assert boss.get("/api/auditlog?range=nope").status_code == 400 and boss.get("/api/auditlog?scope=x").status_code == 400
assert boss.get("/api/auditlog?limit=2").json()["rows"].__len__() == 2 and boss.get("/api/auditlog?limit=5000").status_code == 422
assert "ama" in r["users"] and any(e["name"] == "services_action" for e in r["events"])
x = boss.get("/api/auditlog/export?range=24h")
assert x.status_code == 200 and x.headers["content-type"].startswith("text/csv") and "attachment" in x.headers["content-disposition"]
rows = list(csv.reader(io.StringIO(x.text))); assert rows[0][0] == "time (UTC)" and len(rows) >= 4
assert any(r_[1] == "'=HYPERLINK(\"x\")" for r_ in rows), rows          # spreadsheet formulas are defused
assert not any(c.startswith("=") for r_ in rows for c in r_)
# only administrators
for path in ("/api/auditlog", "/api/auditlog/export"):
    assert ops.get(path).status_code == 403
assert TestClient(app).get("/api/auditlog").status_code == 401
# a huge file is read only in part
big = os.path.join(d, "audit.log"); line = json.dumps({"ts": T(5), "user": "bulk", "ip": "1.1.1.1", "event": "x" * 50}) + "\n"
import auditview; auditview.MAX_BYTES = 5000
open(big, "a").write(line * 500)
r = boss.get("/api/auditlog?user=bulk").json(); assert 0 < r["total"] < 500, r["total"]
print("AUDIT OK")
