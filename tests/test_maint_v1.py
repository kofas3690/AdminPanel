import os, sys, tempfile, json, time, re
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth, roles
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile, ipallow
paneladmin.check_totp = auth.check_totp
# a throw-away certificate to fingerprint
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
fp = os.popen(f"openssl x509 -in {d}/c.pem -noout -fingerprint -sha256").read().split("=")[1].strip().replace(":", "")
from app import app
def web(u, p, ip="203.0.113.7"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text; return c
boss, ops, eye = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234")
def start(c, pw, name="Pixel", ro=False):
    r = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": name, "read_only": ro}); return r
def phone_client(token, ip="198.51.100.9"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 5555)); c.headers.update({"Authorization": "Bearer " + token}); return c
def pair(code, ip="198.51.100.9"):
    return TestClient(app, base_url="https://testserver", client=(ip, 5555)).post("/api/mobile/pair", json={"code": code, "device": "Pixel 8"})
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    open(f"{FIX}/{name}.json", "w").write(json.dumps({"status": r.status_code, "request_id_header": r.headers.get("x-request-id"), "body": r.json()}, indent=1, sort_keys=True))
def mk(c, pw, ro=False, name="Pixel"):
    j = start(c, pw, name=name, ro=ro).json(); return phone_client(pair(j["code"]).json()["token"])

import mobileevents as E, mobilemaint as M, units, time, types, json, store
a = mk(boss, "Boss!pass123"); v = mk(eye, "Eye!pass1234"); ro = mk(boss, "Boss!pass123", ro=True, name="Look only"); o = mk(ops, "Ops!pass1234")
P = "/api/mobile/v1/maintenance"
cap = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]
assert cap(a)["capabilities"]["maintenance"] is True and cap(a)["features"]["maintenance"] is True and cap(a)["features"]["service_dependents"] is True
for c in (o, v, ro): assert cap(c)["capabilities"]["maintenance"] is False
r = a.get(P); d = r.json()["data"]; assert d == {"active": None, "muting": False, "upcoming": [], "past": []}, d
save("maintenance_empty", r)
for c in (a, o, v, ro): assert c.get(P).status_code == 200
K = {"Idempotency-Key": "maint-key-0001"}
for c in (o, v, ro): assert c.post(P, json={"minutes": 30}, headers=K).status_code == 403
assert a.post(P, json={"minutes": 30}).status_code == 400                      # key required
assert a.post(P, json={"minutes": 2}, headers=K).status_code == 422
assert a.post(P, json={"minutes": 2000}, headers=K).status_code == 422
assert a.post(P, json={"minutes": 30, "start": int(time.time()) - 3600}, headers=K).status_code == 400
assert a.post(P, json={"minutes": 30, "start": int(time.time()) + 31 * 86400}, headers=K).status_code == 400
# a failing alert before the window is NOT held
E.emit("service_failed", "critical", "nginx.service has failed", "", "service", "nginx.service", "service", {"name": "nginx.service"})
n0 = a.get("/api/mobile/v1/notifications/unread-count").json()["data"]["unread"]; assert n0 >= 1
# start now
r = a.post(P, json={"minutes": 30, "reason": "  Kernel   update ", "mute": True}, headers=K); assert r.status_code == 201, r.text
w = r.json()["data"]; assert w["state"] == "active" and w["reason"] == "Kernel update" and w["mute"] and w["minutes"] == 30 and 1700 < w["seconds_left"] <= 1800 and w["by"], w
save("maintenance_started", r)
r2 = a.post(P, json={"minutes": 30, "reason": "  Kernel   update ", "mute": True}, headers=K); assert r2.status_code == 201 and r2.headers["idempotent-replay"] == "true" and r2.json()["data"]["id"] == w["id"]
assert len(a.get(P).json()["data"]["upcoming"]) == 0
assert a.post(P, json={"minutes": 30}, headers=K).status_code == 409            # same key, other body
assert a.post(P, json={"minutes": 10}, headers={"Idempotency-Key": "maint-key-0002"}).status_code == 409   # overlaps
d = a.get(P).json()["data"]; assert d["muting"] and d["active"]["id"] == w["id"]; save("maintenance_active", a.get(P))
# started event exists, unmuted; new alert is held
items = a.get("/api/mobile/v1/notifications?limit=50").json()["data"]["items"]
st = [i for i in items if i["type"] == "maintenance_started"]; assert len(st) == 1 and st[0]["muted"] is False and "Kernel update" in st[0]["title"] and st[0]["deep_link"]["screen"] == "maintenance"
E.emit("service_failed", "critical", "ssh.service has failed", "", "service", "ssh.service", "service", {"name": "ssh.service"})
E.emit("disk_high", "warning", "Disk nearly full", "", "host", "/", "performance", {"metric": "disk"})
items = a.get("/api/mobile/v1/notifications?limit=50").json()["data"]["items"]
held = [i for i in items if i["muted"]]; assert {i["title"] for i in held} == {"ssh.service has failed", "Disk nearly full"}
assert all(i["muted"] is False for i in items if i["title"] == "nginx.service has failed")
c = a.get("/api/mobile/v1/notifications/unread-count").json()["data"]; assert c["unread"] == n0 + 1, (c, n0)   # only the maintenance_started event is new
assert a.get("/api/mobile/v1/notifications?unread=true&limit=50").json()["data"]["items"] is not None
# a phone's background check does not get held events
a.put("/api/mobile/v1/notifications/preferences", json={"min_severity": "info"})
fm = a.get("/api/mobile/v1/notifications?for_me=true&limit=50").json()["data"]["items"]; assert not any(i["muted"] for i in fm)
# held count and end
assert a.get(P).json()["data"]["active"]["held"] == 2
save("notifications_with_held", a.get("/api/mobile/v1/notifications?limit=5"))
assert o.post(P + "/%d/end" % w["id"], headers={"Idempotency-Key": "maint-end-0001"}).status_code == 403
E_ = {"Idempotency-Key": "maint-end-0002"}
time.sleep(1.2)   # a window ended in the same second it began counts as cancelled, so let a second pass
r = a.post(P + "/%d/end" % w["id"], headers=E_); assert r.status_code == 200 and r.json()["data"]["state"] == "done" and r.json()["data"]["held"] == 2, r.text
assert a.post(P + "/%d/end" % w["id"], headers=E_).headers["idempotent-replay"] == "true"
assert a.post(P + "/%d/end" % w["id"], headers={"Idempotency-Key": "maint-end-0003"}).status_code == 409
assert a.post(P + "/999/end", headers={"Idempotency-Key": "maint-end-0004"}).status_code == 404
d = a.get(P).json()["data"]; assert d["active"] is None and not d["muting"] and d["past"][0]["state"] == "done"
items = a.get("/api/mobile/v1/notifications?limit=50").json()["data"]["items"]
en = [i for i in items if i["type"] == "maintenance_ended"]; assert len(en) == 1 and en[0]["muted"] is False and "2 alerts were held" in en[0]["detail"], en
save("maintenance_done", a.get(P))
# alerts that appear during a window and are still active afterwards are announced after it
import alerts
ALERT = {"id": "unit:cron.service", "severity": "critical", "title": "cron.service has failed", "detail": "", "kind": "unit", "unit": "cron.service"}
alerts.scan = lambda: ([], [ALERT], [])
E.state["maint_id"] = None
r = a.post(P, json={"minutes": 15}, headers={"Idempotency-Key": "maint-key-0003"}); assert r.status_code == 201
E.sweep(force=True)
it = [i for i in a.get("/api/mobile/v1/notifications?limit=50").json()["data"]["items"] if i["title"] == "cron.service has failed"]
assert len(it) == 1 and it[0]["muted"] is True
wid = r.json()["data"]["id"]
assert a.post(P + "/%d/end" % wid, headers={"Idempotency-Key": "maint-end-0005"}).status_code == 200
E.sweep(force=True)
it = [i for i in a.get("/api/mobile/v1/notifications?limit=50").json()["data"]["items"] if i["title"] == "cron.service has failed"]
assert len(it) == 2 and it[0]["muted"] is False and it[1]["muted"] is True, it
E.sweep(force=True)
assert len([i for i in a.get("/api/mobile/v1/notifications?limit=50").json()["data"]["items"] if i["title"] == "cron.service has failed"]) == 2   # not announced again
# mute=false window: events not held
r = a.post(P, json={"minutes": 5, "mute": False}, headers={"Idempotency-Key": "maint-key-0004"}); assert r.status_code == 201
E.emit("service_failed", "critical", "x.service has failed"); assert not E.q("SELECT muted FROM events ORDER BY seq DESC LIMIT 1")[0][0]
assert a.post(P + "/%d/end" % r.json()["data"]["id"], headers={"Idempotency-Key": "maint-end-0006"}).status_code == 200
# scheduled window: not muting yet, can be cancelled
t0 = int(time.time()) + 3600
r = a.post(P, json={"minutes": 60, "start": t0, "reason": "Disk swap"}, headers={"Idempotency-Key": "maint-key-0005"}); assert r.status_code == 201 and r.json()["data"]["state"] == "scheduled"
d = a.get(P).json()["data"]; assert not d["muting"] and len(d["upcoming"]) == 1 and d["upcoming"][0]["start"] == t0
save("maintenance_scheduled", a.get(P))
assert a.post(P, json={"minutes": 30, "start": t0 + 600}, headers={"Idempotency-Key": "maint-key-0006"}).status_code == 409
sid = d["upcoming"][0]["id"]
r = a.post(P + "/%d/end" % sid, headers={"Idempotency-Key": "maint-end-0007"}); assert r.status_code == 200 and r.json()["data"]["state"] == "cancelled", r.text
assert a.get(P).json()["data"]["upcoming"] == []
# audit trail
import auditview
log = open(__import__("audit").LOG).read() if hasattr(__import__("audit"), "LOG") else ""
# dependents
OUT = {"list-dependencies": "nginx.service\n  certrenew.service\n  multi-user.target\n  \u25cf adminpanel.service\n  nginx.service\n  weird name\n",
       "is-active": "inactive\nactive\n"}
units.sc = lambda *args: types.SimpleNamespace(returncode=0, stdout=OUT[args[0]], stderr="")
D = "/api/mobile/v1/units/dependents"
r = v.get(D + "?name=nginx.service"); d = r.json()["data"]; assert r.status_code == 200, r.text
assert [x["name"] for x in d["dependents"]] == ["adminpanel.service", "certrenew.service"] and d["running"] == 1 and d["total"] == 2 and d["truncated"] is False, d
save("units_dependents", r)
assert a.get(D + "?name=bad%20name").status_code == 400 and a.get(D + "?name=nginx").status_code == 400 and a.get(D).status_code == 422
units.sc = lambda *args: types.SimpleNamespace(returncode=1, stdout="", stderr="x")
assert a.get(D + "?name=nginx.service").status_code == 502
print("maintenance v1 tests ok")
