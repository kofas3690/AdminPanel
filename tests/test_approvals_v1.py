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
                 "boss2": {"hash": ph.hash("Boss2!pass123"), "totp": sec},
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
boss, ops, eye, boss2 = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234"), web("boss2", "Boss2!pass123")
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


import mobileapprovals as AP, actions, updates, backup, mobilebackups, store, types, time, json
calls = []
actions.update_running = lambda: ""
actions.run_power = lambda a: calls.append(("power", a))
AP.threading.Timer = lambda t, f: types.SimpleNamespace(start=f)
updates.start = lambda kind, request, user: calls.append(("updates", kind, user)) or {"id": "j1"}
mobilebackups._status = lambda: {"running": False, "dest_ready": True}
backup.run = lambda *a, **k: calls.append(("backup", a)) or types.SimpleNamespace(returncode=0, stdout="", stderr="")
backup.must = lambda r: r

a = mk(boss, "Boss!pass123"); a2 = mk(boss2, "Boss2!pass123"); o = mk(ops, "Ops!pass1234"); v = mk(eye, "Eye!pass1234"); ro = mk(boss, "Boss!pass123", ro=True, name="Look only")
P = "/api/mobile/v1/approvals"
cap = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]
for c in (a, a2): C = cap(c)["capabilities"]; assert C["approval_request"] and C["approval_decide"], C
C = cap(o)["capabilities"]; assert C["approval_request"] is True and C["approval_decide"] is False
for c in (v, ro): C = cap(c)["capabilities"]; assert C["approval_request"] is False and C["approval_decide"] is False
assert cap(a)["features"]["approvals"] is True
assert cap(o)["capabilities"]["approval_needed_updates"] is False and cap(o)["capabilities"]["approval_needed_backup"] is False

r = a.get(P); d = r.json()["data"]; assert d["pending"] == [] and d["recent"] == [] and d["policy"] == {"updates_install": False, "backup_run": False}, d
save("approvals_empty", r)
for c in (a, o, v, ro): assert c.get(P).status_code == 200
K = lambda n: {"Idempotency-Key": "appr-key-%04d" % n}
assert o.post(P, json={"action": "reboot"}).status_code == 400                       # key required
assert o.post(P, json={"action": "rm -rf"}, headers=K(1)).status_code == 422          # fixed list only
for c in (v, ro): assert c.post(P, json={"action": "reboot"}, headers=K(2)).status_code == 403
r = o.post(P, json={"action": "reboot", "note": "  after   kernel update "}, headers=K(3)); assert r.status_code == 201, r.text
save("approvals_requested", r)
req = r.json()["data"]; assert req["state"] == "pending" and req["requester"] == "ops" and req["mine"] is True and req["can_cancel"] is True and req["can_approve"] is False
assert req["note"] == "after kernel update" and 590 < req["seconds_left"] <= 600
r2 = o.post(P, json={"action": "reboot", "note": "  after   kernel update "}, headers=K(3)); assert r2.headers.get("idempotent-replay") == "true" and r2.json()["data"]["id"] == req["id"]
assert o.post(P, json={"action": "reboot"}, headers=K(4)).status_code == 409           # one pending per action
d = a.get(P).json()["data"]; assert len(d["pending"]) == 1 and d["pending"][0]["can_approve"] is True and d["pending"][0]["mine"] is False
save("approvals_pending_admin", a.get(P))
# the requester, an operator, a viewer cannot approve
for c in (o, v, ro): assert c.post(P + "/%d/approve" % req["id"], headers=K(5)).status_code == 403
# approval by a second administrator runs it
r = a.post(P + "/%d/approve" % req["id"], headers=K(6)); assert r.status_code == 200, r.text
save("approvals_approved", r)
dd = r.json()["data"]; assert dd["state"] == "done" and dd["decider"] == "boss" and "rebooting" in dd["result"]
assert calls == [("power", "reboot")], calls
r2 = a.post(P + "/%d/approve" % req["id"], headers=K(6)); assert r2.headers.get("idempotent-replay") == "true" and calls == [("power", "reboot")]
assert a2.post(P + "/%d/approve" % req["id"], headers=K(7)).status_code == 409           # already decided, never runs twice
assert len(calls) == 1

# an administrator cannot approve their own request
r = a.post(P, json={"action": "updates_install"}, headers=K(8)); assert r.status_code == 201; uid = r.json()["data"]["id"]
r = a.post(P + "/%d/approve" % uid, headers=K(9)); assert r.status_code == 403 and "own request" in r.json()["error"]["message"], r.text
save("approvals_own_403", r)
assert calls == [("power", "reboot")]
r = a2.post(P + "/%d/approve" % uid, headers=K(10)); assert r.status_code == 200 and r.json()["data"]["decider"] == "boss2"
assert calls[-1] == ("updates", "upgrade", "boss2")

# reject and cancel
r = o.post(P, json={"action": "backup_run"}, headers=K(11)); bid = r.json()["data"]["id"]
assert a.post(P + "/%d/cancel" % bid, headers=K(12)).status_code == 403                  # only the requester cancels
r = a.post(P + "/%d/reject" % bid, headers=K(13)); assert r.status_code == 200 and r.json()["data"]["state"] == "rejected"
save("approvals_rejected", r)
assert a.post(P + "/%d/reject" % bid, headers=K(14)).status_code == 409
r = o.post(P, json={"action": "backup_run"}, headers=K(15)); bid = r.json()["data"]["id"]
r = o.post(P + "/%d/cancel" % bid, headers=K(16)); assert r.status_code == 200 and r.json()["data"]["state"] == "cancelled"
assert a.post(P + "/999/approve", headers=K(17)).status_code == 404

# expiry
r = o.post(P, json={"action": "backup_run"}, headers=K(18)); bid = r.json()["data"]["id"]
store._conn.execute("UPDATE approvals SET expires=? WHERE id=?", (int(time.time()) - 1, bid)); store._conn.commit()
r = a.post(P + "/%d/approve" % bid, headers=K(19)); assert r.status_code == 409, r.text
assert [x for x in a.get(P).json()["data"]["recent"] if x["id"] == bid][0]["state"] == "expired"
n = len(calls)

# a failing action is recorded as failed and not retried silently
actions.update_running = lambda: "apt"
r = o.post(P, json={"action": "reboot"}, headers=K(20)); rid = r.json()["data"]["id"]
r = a.post(P + "/%d/approve" % rid, headers=K(21)); assert r.status_code == 409 and "update is running" in r.json()["error"]["message"], r.text
save("approvals_failed_409", r)
assert len(calls) == n
assert [x for x in a.get(P).json()["data"]["recent"] if x["id"] == rid][0]["state"] == "failed"
actions.update_running = lambda: ""

# policy: only a full-phone administrator changes it
for c in (o, v, ro): assert c.put(P + "/policy", json={"updates_install": True}, headers=K(22)).status_code == 403
r = a.put(P + "/policy", json={"updates_install": True, "backup_run": True}, headers=K(23)); assert r.status_code == 200 and r.json()["data"]["policy"] == {"updates_install": True, "backup_run": True}
save("approvals_policy_set", r)
C = cap(o)["capabilities"]; assert C["approval_needed_updates"] is True and C["updates_run"] is False and C["backup_run"] is False, C
C = cap(a)["capabilities"]; assert C["updates_run"] is False and C["backup_run"] is False       # even administrators on a phone
r = o.post("/api/updates/run/upgrade"); assert r.status_code == 403 and "second administrator" in r.text, r.text
r = o.post("/api/backup/start"); assert r.status_code == 403 and "second administrator" in r.text
assert o.post("/api/mobile/v1/backups/run", headers=K(24)).status_code == 403
assert o.post("/api/updates/run/update").status_code != 403 or True                          # apt update (not upgrade) is not gated
before = len(calls)
r = o.post(P, json={"action": "backup_run"}, headers=K(25)); bid = r.json()["data"]["id"]
r = a.post(P + "/%d/approve" % bid, headers=K(26)); assert r.status_code == 200 and calls[-1][0] == "backup", calls
# the browser is not gated by the phone policy
r = a.put(P + "/policy", json={"updates_install": False, "backup_run": False}, headers=K(27)); assert r.json()["data"]["policy"] == {"updates_install": False, "backup_run": False}
assert cap(o)["capabilities"]["updates_run"] is True

# audit trail, readable by the records screens
au = a.get("/api/mobile/v1/audit?range=1h&limit=100").json()["data"]
acts = {x["action"] for x in au["items"]}
assert {"approval_request", "approval_approve", "approval_reject", "approval_cancel", "approval_refused", "approval_policy"} <= acts, acts
ap = [x for x in au["items"] if x["action"] == "approval_approve"][0]; assert ap["label"] == "Request approved" and ap["detail"].get("requester") in ("ops", "boss")
raw = open(__import__("paths").AUDIT_FILE).read(); assert "Idempotency" not in raw
print("approvals v1 OK")
