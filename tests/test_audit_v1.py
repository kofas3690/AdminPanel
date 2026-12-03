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
import fixturesave                 # 6.67.1: writes new fixtures only, never over a recorded one
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    fixturesave.save(FIX, name, r)
def mk(c, pw, ro=False, name="Pixel"):
    j = start(c, pw, name=name, ro=ro).json(); return phone_client(pair(j["code"]).json()["token"])

import mobileevents as E, mobileaudit as AU, time, json
a = mk(boss, "Boss!pass123"); v = mk(eye, "Eye!pass1234"); ro = mk(boss, "Boss!pass123", ro=True, name="Look only"); o = mk(ops, "Ops!pass1234")
cap = a.get("/api/mobile/v1/capabilities").json()["data"]; assert cap["features"]["audit"] and cap["features"]["timeline"] and cap["capabilities"]["audit_view"] is True
for c in (o, v, ro):
    assert c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["audit_view"] is False
    for p in ("/audit", "/timeline", "/incidents"): assert c.get("/api/mobile/v1" + p).status_code == 403, p
now = int(time.time()); T = lambda off: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - off))
A = os.path.join(d, "audit.log")
extra = [
 {"ts": T(100), "user": "ama", "ip": "10.0.0.5", "event": "login_failed"},
 {"ts": T(200), "user": "kofi", "ip": "10.0.0.7", "event": "unit_action", "unit": "nginx.service", "action": "restart", "ok": True, "via": "phone", "phone": "ph_1", "request_id": "r-1"},
 {"ts": T(300), "user": "kofi", "ip": "10.0.0.7", "event": "fs_write", "path": "/etc/shadow", "content": "root:x", "password": "hunter2", "cmd": "rm -rf /", "token": "abc", "ok": True},
 {"ts": T(400), "user": "kofi", "ip": "2001:db8:1:2::9", "event": "backup_start", "ok": False, "via": "phone"},
 {"ts": T(500), "user": "x\x01y", "ip": "203.0.113.50", "event": "weird_new_event", "name": "a" * 300, "nested": {"a": 1}, "n": 5},
 {"ts": T(86400 * 3), "user": "kofi", "ip": "10.0.0.7", "event": "maintenance_start", "id": 1, "minutes": 30, "mute": True},
]
open(A, "a").write("\n".join(json.dumps(x) for x in extra) + "\nnot json\n")
P = "/api/mobile/v1/audit"
r = a.get(P + "?limit=100"); assert r.status_code == 200, r.text; D = r.json()["data"]
txt = r.text
for secret in ("hunter2", "/etc/shadow", "rm -rf", "root:x", "\"abc\"", "nested"): assert secret not in txt, secret   # "abc" whole: a random request ID can end in abc
by = {i["action"]: i for i in D["items"]}
assert by["unit_action"]["target"] == "nginx.service" and by["unit_action"]["via"] == "phone" and by["unit_action"]["phone"] == "ph_1" and by["unit_action"]["result"] == "ok" and by["unit_action"]["label"] == "Service action"
assert by["fs_write"]["detail"] == {"ok": True} and by["fs_write"]["label"] == "Fs write"
assert by["login_failed"]["result"] == "failed" and by["login_failed"]["ip_masked"] == "10.0.0.x" and by["login_failed"]["ip"] == "10.0.0.5"
assert by["backup_start"]["result"] == "failed" and by["backup_start"]["ip_masked"] == "2001:db8:1::x"
w = by["weird_new_event"]; assert len(w["detail"]["name"]) == 120 and "\x01" not in w["actor"] and w["detail"].get("n") is None
ts = [i["t"] for i in D["items"]]; assert ts == sorted(ts, reverse=True)
assert "kofi" in D["actors"] and any(x["name"] == "unit_action" for x in D["actions"]) and D["matching"] == len(D["items"])
assert "maintenance_start" not in by          # 3 days old: outside the default 24 h window
save("audit_page", a.get(P + "?limit=3"))
# range and filters
assert any(i["action"] == "maintenance_start" for i in a.get(P + "?range=7d&limit=100").json()["data"]["items"])
assert [i["action"] for i in a.get(P + "?action=login_failed").json()["data"]["items"]] == ["login_failed"]
assert all(i["actor"] == "kofi" for i in a.get(P + "?actor=kofi").json()["data"]["items"])
assert all(i["result"] == "failed" for i in a.get(P + "?result=failed").json()["data"]["items"])
assert [i["action"] for i in a.get(P + "?q=nginx").json()["data"]["items"]] == ["unit_action"]
assert a.get(P + "?result=bogus").status_code == 422 and a.get(P + "?range=1y").status_code == 400 and a.get(P + "?limit=101").status_code == 422
assert a.get(P + "?from=100&to=50").status_code == 400 and a.get(P + "?from=1&to=%d" % now).status_code == 400
assert a.get(P + "?cursor=junk").status_code == 400
r = a.get(P + "?from=%d&to=%d" % (now - 1000, now)); assert r.status_code == 200 and r.json()["data"]["window"] == {"from": now - 1000, "to": now}
# paging: stable cursor, no repeats, a row written meanwhile does not shift the next page
seen = []; r = a.get(P + "?limit=2&range=7d").json()["data"]; seen += [i["id"] for i in r["items"]]; cur = r["next_cursor"]; assert cur and "actors" in r
open(A, "a").write(json.dumps({"ts": T(0), "user": "late", "ip": "10.1.1.1", "event": "login_ok"}) + "\n")
AU._cache["key"] = None
while cur:
    r = a.get(P + "?limit=2&range=7d&cursor=" + cur).json()["data"]; assert "actors" not in r
    seen += [i["id"] for i in r["items"]]; cur = r["next_cursor"]
assert len(seen) == len(set(seen)) and len(seen) >= 8, seen
assert not any(i["actor"] == "late" for i in a.get(P + "?limit=100&range=7d&cursor=%d.%s" % (now + 5, "f" * 12 + "-1")).json()["data"]["items"][:0])
save("audit_filtered", a.get(P + "?action=unit_action"))
# timeline
now2 = int(time.time())
E.emit("service_failed", "critical", "nginx.service has failed", "", "service", "nginx.service", "service", {"name": "nginx.service"})
E.emit("disk_high", "warning", "Disk nearly full", "", "host", "/", "performance", {"metric": "disk"})
E.emit("backup_succeeded", "ok", "Backup finished", "", "backup", None, "backups", None)
TL = "/api/mobile/v1/timeline"
r = a.get(TL); assert r.status_code == 200, r.text; D = r.json()["data"]
assert D["sources"] == {"alerts": {"ok": True}, "actions": {"ok": True}} and D["truncated"] is False
kinds = {(i["source"], i["type"]) for i in D["items"]}
assert ("alert", "service_failed") in kinds and ("action", "unit_action") in kinds and ("action", "login_failed") in kinds and ("action", "backup_start") in kinds
assert not any(i["type"] in ("fs_write", "weird_new_event", "maintenance_start") for i in D["items"] if i["source"] == "action")
ts = [i["t"] for i in D["items"]]; assert ts == sorted(ts)
fa = [i for i in D["items"] if i["type"] == "backup_start"][0]; assert fa["severity"] == "warning" and fa["result"] == "failed" and fa["via"] == "phone"
ua = [i for i in D["items"] if i["type"] == "unit_action"][0]; assert ua["title"] == "Service action: nginx.service" and ua["detail"] == "restart" and ua["actor"] == "kofi"
assert "hunter2" not in r.text
save("timeline", a.get(TL))
assert a.get(TL + "?from=1&to=%d" % now2).status_code == 400 and a.get(TL + "?from=10&to=5").status_code == 400
# a source that fails is labelled, not hidden
orig = AU.all_rows; AU.all_rows = lambda: (_ for _ in ()).throw(OSError("unreadable"))
D = a.get(TL).json()["data"]; assert D["sources"]["actions"]["ok"] is False and "audit log" in D["sources"]["actions"]["note"] and any(i["source"] == "alert" for i in D["items"])
AU.all_rows = orig
orig_q = E.q
def bad(sql, args=()):
    if "FROM events" in sql: raise RuntimeError("db")
    return orig_q(sql, args)
E.q = bad; D = a.get(TL).json()["data"]; assert D["sources"]["alerts"]["ok"] is False and any(i["source"] == "action" for i in D["items"]); E.q = orig_q
# incidents
IN = "/api/mobile/v1/incidents"
r = a.get(IN); D = r.json()["data"]; assert len(D["items"]) == 1, D
inc = D["items"][0]; assert inc["count"] == 2 and inc["critical"] == 1 and inc["title"] == "nginx.service has failed" and inc["targets"] == ["nginx.service", "/"] and inc["ongoing"] is True and inc["held"] == 0
save("incidents", r)
old = E.q("SELECT MAX(seq) FROM events")[0][0]
E.q("INSERT INTO events (ts, type, severity, title, detail, muted) VALUES (?,?,?,?,?,0)", (now2 - 5 * 3600, "service_failed", "critical", "cron.service has failed", ""))
E.q("INSERT INTO events (ts, type, severity, title, detail, muted) VALUES (?,?,?,?,?,1)", (now2 - 5 * 3600 + 600, "cpu_high", "warning", "CPU high", ""))
E.q("INSERT INTO events (ts, type, severity, title, detail, muted) VALUES (?,?,?,?,?,0)", (now2 - 2 * 3600, "service_failed", "critical", "ssh.service has failed", ""))
D = a.get(IN).json()["data"]; assert [x["title"] for x in D["items"]] == ["nginx.service has failed", "ssh.service has failed", "cron.service has failed"], D
assert D["items"][2]["count"] == 2 and D["items"][2]["held"] == 1 and D["items"][2]["ongoing"] is False and D["items"][1]["ongoing"] is False
print("audit v1 tests ok")
