"""Restart and shut down from the phone (panel 6.93.0, docs section 38): the web switch, the power_now capability, the
direct route, and poweroff through a two-person approval. Real sign-ins and real paired phones through the whole app."""
import os, sys, tempfile, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import socket
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = "JBSWY3DPEHPK3PXP"
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "boss2": {"hash": ph.hash("Boss2!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
from app import app
import actions, phonepower as PP, mobileapprovals as AP
calls, logs = [], []
busy = {"v": ""}; sudo = {"rc": 0}
actions.update_running = lambda: busy["v"]
actions._run = lambda args: types.SimpleNamespace(returncode=sudo["rc"], stdout="", stderr="")
actions.run_power = lambda a: calls.append(("power", a))
PP.threading.Timer = lambda t, f: types.SimpleNamespace(start=f)
AP.threading.Timer = lambda t, f: types.SimpleNamespace(start=f)
real_audit = PP.audit
def rec(*a, **k): logs.append((a[2], k)); return real_audit(*a, **k)
PP.audit = rec; AP.audit = rec
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text; return c
def mk(c, pw, ro=False, name="Pixel"):
    j = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": name, "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel 8"}).json()["token"]
    p = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); p.headers.update({"Authorization": "Bearer " + t}); return p
import fixturesave
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r): fixturesave.save(FIX, name, r)
boss, boss2, ops, eye = web("boss", "Boss!pass123"), web("boss2", "Boss2!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234")
a, a2, o, v = mk(boss, "Boss!pass123"), mk(boss2, "Boss2!pass123"), mk(ops, "Ops!pass1234"), mk(eye, "Eye!pass1234")
ro = mk(boss, "Boss!pass123", ro=True, name="Look only")
B = "/api/mobile/v1"; H = socket.gethostname()
cap = lambda c: c.get(B + "/capabilities").json()["data"]
n = [0]
def K():
    n[0] += 1; return {"Idempotency-Key": "power-key-%03d" % n[0]}

# off by default: nobody restarts at once, the admin can still ask
assert PP.enabled() is False
C = cap(a); assert C["features"]["power"] is True and C["capabilities"]["power_now"] is False and C["capabilities"]["approval_request"] is True
r = a.get(B + "/power"); save("power_state_off_693", r); s = r.json()["data"]
assert s["host"] == H and s["allowed"] is False and s["can_now"] is False and s["can_request"] is True and s["update_running"] == "" and s["pending"] == []
r = a.post(B + "/power/reboot", json={"confirm": H}, headers=K()); save("power_off_refused_693", r); assert r.status_code == 403 and not calls
# the switch: web panel, administrators only; never from a phone, never for operators or viewers
for c in (a, ro, o): assert c.put("/api/power/phones", json={"enabled": True}).status_code == 403
for c in (ops, eye): assert c.get("/api/power/phones").status_code == 403 and c.put("/api/power/phones", json={"enabled": True}).status_code == 403
assert PP.enabled() is False
assert boss.get("/api/power/phones").json() == {"enabled": False}
assert boss.put("/api/power/phones", json={"enabled": True}).json() == {"enabled": True} and logs[-1] == ("phone_power_setting", {"enabled": True})
# on: an admin's full phone only
r = a.get(B + "/capabilities"); save("capabilities_power_693", r); assert r.json()["data"]["capabilities"]["power_now"] is True
r = a.get(B + "/power"); save("power_state_on_693", r); assert r.json()["data"]["allowed"] is True and r.json()["data"]["can_now"] is True
for c in (o, v, ro):
    assert cap(c)["capabilities"]["power_now"] is False and c.get(B + "/power").json()["data"]["can_now"] is False
    assert c.post(B + "/power/reboot", json={"confirm": H}, headers=K()).status_code == 403
assert v.get(B + "/power").json()["data"]["can_request"] is False
assert not calls
# the checks: a key, the server's name, a known action
assert a.post(B + "/power/reboot", json={"confirm": H}).status_code == 400
r = a.post(B + "/power/reboot", json={"confirm": "not-" + H}, headers=K()); save("power_wrong_name_693", r); assert r.status_code == 400 and H in r.json()["error"]["message"]
assert a.post(B + "/power/halt", json={"confirm": H}, headers=K()).status_code == 422
# never while a software update runs, and the refusal is in the audit log with the phone
busy["v"] = "apt-get"; r = a.post(B + "/power/reboot", json={"confirm": H}, headers=K()); save("power_update_running_693", r)
assert r.status_code == 409 and "apt-get" in r.text and logs[-1][0] == "power_refused" and logs[-1][1]["via"] == "phone"
s = a.get(B + "/power").json()["data"]; assert s["update_running"] == "apt-get"; busy["v"] = ""
# an older sudo rule is said before anything starts
sudo["rc"] = 1; assert a.post(B + "/power/poweroff", json={"confirm": H}, headers=K()).status_code == 500; sudo["rc"] = 0
assert not calls
# the real thing, once per key
k = K(); r = a.post(B + "/power/reboot", json={"confirm": " " + H + " "}, headers=k); save("power_reboot_693", r)
assert r.status_code == 202 and r.json()["data"] == {"action": "reboot", "host": H, "message": f"{H} is restarting now."} and calls == [("power", "reboot")]
assert logs[-1][0] == "power_action" and logs[-1][1]["action"] == "reboot" and logs[-1][1]["via"] == "phone" and logs[-1][1]["phone"]
r = a.post(B + "/power/reboot", json={"confirm": " " + H + " "}, headers=k); assert r.headers["idempotent-replay"] == "true" and calls == [("power", "reboot")]
r = a.post(B + "/power/poweroff", json={"confirm": H}, headers=K()); save("power_poweroff_693", r)
assert r.status_code == 202 and "shutting down" in r.json()["data"]["message"] and calls[-1] == ("power", "poweroff")
# a failure after the answer is still written down
actions.run_power = lambda a_: (_ for _ in ()).throw(actions.ActionError(500, "systemctl said no"))
assert a.post(B + "/power/reboot", json={"confirm": H}, headers=K()).status_code == 202 and logs[-1][0] == "power_failed"
actions.run_power = lambda a_: calls.append(("power", a_))
# switched off again: the door closes
assert boss.put("/api/power/phones", json={"enabled": False}).json() == {"enabled": False}
assert a.post(B + "/power/reboot", json={"confirm": H}, headers=K()).status_code == 403
# shut down through a two-person approval (6.93.0), whatever the switch says
calls.clear()
r = o.post(B + "/approvals", json={"action": "poweroff", "note": "moving racks"}, headers=K()); save("approval_poweroff_693", r)
assert r.status_code == 201 and r.json()["data"]["label"] == f"Shut down {H}"; rid = r.json()["data"]["id"]
s = a.get(B + "/power").json()["data"]; assert s["pending"] == [{"id": rid, "action": "poweroff"}]
r = a.post(B + f"/approvals/{rid}/approve", headers=K()); assert r.status_code == 200 and r.json()["data"]["state"] == "done" and "shutting down" in r.json()["data"]["result"]
assert calls == [("power", "poweroff")] and AP.required("poweroff") is True
assert a.get(B + "/power").json()["data"]["pending"] == []
# the timeline and audit screens name these
import mobileaudit
assert mobileaudit.LABELS["phone_power_setting"] and mobileaudit.LABELS["power_failed"]
print("phone_power ok")
