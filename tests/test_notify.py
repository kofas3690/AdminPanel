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
import mobileevents as E, alerts, reboot, store
# ---- fake machine state: the sweep reads alerts.scan(), reboot.info() and security_names()
M = {"alerts": [], "reboot": {"required": False, "days": None, "packages": []}, "sec": []}
alerts.scan = lambda: ({}, list(M["alerts"]), [])
reboot.info = lambda now=None: dict(M["reboot"])
E.security_names = lambda: list(M["sec"])
def al(id, sev, kind, title, **kw): return {"id": id, "severity": sev, "kind": kind, "title": title, "detail": kw.pop("detail", "d"), "link": "/x", **kw}
NGINX = al("unit:nginx.service", "critical", "unit", "nginx.service has failed", unit="nginx.service")
DISKW = al("disk:/", "warning", "disk", "/ is 88% full")
BKP = al("backup-failed", "critical", "backup", "The last backup failed")
def go(): E.sweep(force=True)
N = "/api/mobile/v1/notifications"
a = mk(boss, "Boss!pass123"); b = mk(ops, "Ops!pass1234"); ro = mk(boss, "Boss!pass123", ro=True, name="Look only"); v = mk(eye, "Eye!pass1234")
# ---- empty log
r = a.get(N); assert r.status_code == 200 and r.json()["data"]["items"] == [] and r.json()["data"]["unread"] == 0; save("notifications_empty", r)
# ---- first sweep reports what is wrong now
M["alerts"] = [NGINX, DISKW, BKP]; go()
D = a.get(N).json()["data"]; it = D["items"]
assert [e["type"] for e in it] == ["backup_failed", "disk_high", "service_failed"], [e["type"] for e in it]      # newest first
assert D["unread"] == 3 and D["unread_critical"] == 2 and D["latest_seq"] == 3 and D["next_cursor"] is None
e = it[2]; assert e["id"] == "evt_000001" and e["severity"] == "critical" and e["read"] is False and e["target"] == {"kind": "service", "name": "nginx.service"}
assert e["deep_link"] == {"screen": "service", "params": {"name": "nginx.service"}} and e["actor"] is None and re.fullmatch(r"\d+", str(e["created"]))
assert it[0]["deep_link"]["screen"] == "backups" and it[1]["deep_link"] == {"screen": "performance", "params": {"metric": "disk"}}
save("notifications_list", a.get(N))
# ---- the same problems again: no new events
go(); go(); assert a.get(N + "/unread-count").json()["data"]["latest_seq"] == 3
# ---- recovery and escalation
M["alerts"] = [al("disk:/", "critical", "disk", "/ is 97% full"), BKP]; go()
D = a.get(N + "?limit=50").json()["data"]; types = [x["type"] for x in D["items"]]
assert types[:2] == ["service_recovered", "disk_high"] and D["items"][0]["severity"] == "ok" and D["items"][0]["title"] == "nginx.service is running again", types
assert D["items"][1]["severity"] == "critical" and D["latest_seq"] == 5
# ---- security updates and reboot
M["sec"] = ["openssl", "libc6"]; M["reboot"] = {"required": True, "days": 0, "packages": ["linux-image-6.8"]}; go()
D = a.get(N).json()["data"]; t2 = [x["type"] for x in D["items"][:2]]; assert sorted(t2) == ["reboot_required", "security_updates"], t2
sec = [x for x in D["items"] if x["type"] == "security_updates"][0]; assert sec["severity"] == "warning" and sec["title"] == "2 security updates available" and sec["detail"] == "openssl, libc6"
assert sec["deep_link"]["screen"] == "updates"; n_before = D["latest_seq"]
go(); assert a.get(N + "/unread-count").json()["data"]["latest_seq"] == n_before          # unchanged: nothing new
M["sec"] = ["openssl", "libc6", "curl"]; go(); assert a.get(N + "/unread-count").json()["data"]["latest_seq"] == n_before + 1   # a new batch
M["sec"] = []; go(); last = a.get(N).json()["data"]["items"][0]; assert last["type"] == "updates_installed" and last["severity"] == "ok"
# a scan that fails changes nothing and invents nothing
def boom(): raise RuntimeError("systemctl missing")
keep = alerts.scan; alerts.scan = boom; seq0 = a.get(N + "/unread-count").json()["data"]["latest_seq"]; go()
assert a.get(N + "/unread-count").json()["data"]["latest_seq"] == seq0; alerts.scan = keep
# ---- read state is per phone
tot = a.get(N + "/unread-count").json()["data"]["unread"]; assert tot == seq0 and b.get(N + "/unread-count").json()["data"]["unread"] == tot
r = a.post(N + "/read", json={"ids": ["evt_000001", "evt_000002"]}); assert r.json()["data"]["unread"] == tot - 2, r.text
assert b.get(N + "/unread-count").json()["data"]["unread"] == tot                  # another phone is untouched
unr = a.get(N + "?unread=true&limit=100").json()["data"]["items"]; assert len(unr) == tot - 2 and all(not x["read"] for x in unr)
r = a.post(N + "/read", json={"up_to": "evt_000005"}); assert r.json()["data"]["unread"] == tot - 5
r = a.post(N + "/read", json={"ids": ["evt_999999", "junk"]}); assert r.json()["data"]["unread"] == tot - 5                 # unknown ids are ignored
r = a.post(N + "/read", json={"all": True}); assert r.json()["data"]["unread"] == 0 and r.json()["data"]["unread_critical"] == 0; save("notifications_read_all", r)
r = a.post(N + "/read", json={"ids": ["x"] * 201}); assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_request"
# ---- filters and paging
crit = a.get(N + "?severity=critical&limit=100").json()["data"]["items"]; assert crit and all(x["severity"] == "critical" for x in crit)
assert all(x["type"] == "disk_high" for x in a.get(N + "?type=disk_high").json()["data"]["items"])
assert a.get(N + "?severity=bogus").status_code == 400 and a.get(N + "?type=Bad Type").status_code == 400 and a.get(N + "?limit=101").status_code == 422
seen, cur = [], ""
while True:
    D = a.get(N + f"?limit=2&cursor={cur}").json()["data"]; seen += [x["id"] for x in D["items"]]
    if not D["next_cursor"]: break
    cur = D["next_cursor"]; assert len(D["items"]) == 2
assert len(seen) == len(set(seen)) == seq0 and seen == sorted(seen, reverse=True), seen
R = a.get(N + "?after=evt_000004&limit=3").json()["data"]; assert [x["id"] for x in R["items"]] == ["evt_000005", "evt_000006", "evt_000007"]   # oldest first for the background check
assert a.get(N + f"?after=evt_{seq0:06d}").json()["data"]["items"] == []
# ---- registration and preferences
r = a.get(N + "/devices/me"); assert r.json()["data"]["registered"] is False and r.json()["data"]["providers_available"] == ["poll", "unifiedpush"]
r = a.put(N + "/preferences", json={"min_severity": "warning"}); assert r.status_code == 409
r = a.post(N + "/devices", json={"provider": "fcm", "platform": "android"}); assert r.status_code == 400 and r.json()["ok"] is False; save("error_provider_unsupported", r)
r = a.post(N + "/devices", json={"provider": "poll", "platform": "android", "app_version": "0.7.0"}); D = r.json()["data"]
assert D["registered"] and D["provider"] == "poll" and D["generation"] == 1 and D["min_severity"] == "info" and D["poll_interval_seconds"] == 900; save("device_registered", r)
assert a.post(N + "/devices", json={"provider": "poll", "platform": "android"}).json()["data"]["generation"] == 2          # a re-registration rotates the generation
r = a.put(N + "/preferences", json={"min_severity": "warning", "types": ["service_failed", "backup_failed", "security_updates"]}); assert r.json()["data"]["min_severity"] == "warning"; save("preferences", r)
mine = a.get(N + "?for_me=true&limit=100").json()["data"]["items"]
assert mine and all(x["severity"] in ("warning", "critical") and x["type"] in ("service_failed", "backup_failed", "security_updates") for x in mine), [(x["type"], x["severity"]) for x in mine]
assert len(a.get(N + "?limit=100").json()["data"]["items"]) > len(mine)                      # without for_me everything is listed
assert a.put(N + "/preferences", json={"min_severity": "info", "types": ["Bad Type"]}).status_code == 400 and a.put(N + "/preferences", json={"min_severity": "loud"}).status_code == 422
assert b.get(N + "/devices/me").json()["data"]["registered"] is False                        # another phone's registration is separate
# ---- viewers and read-only phones can read their alerts (it is their own state, not a change to the server)
for who_, c in (("look-only", ro), ("viewer", v)):
    assert c.get(N).status_code == 200 and c.post(N + "/read", json={"all": True}).status_code == 200, who_
assert ro.get("/api/mobile/v1/capabilities").json()["data"]["features"]["notifications"] is True
assert v.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["notifications"] is True
# ---- a revoked phone: token dead, state deleted
pid = ro.get("/api/mobile/v1/capabilities").json()["data"]["identity"]["phone"]["id"]
assert store._conn.execute("SELECT COUNT(*) FROM event_read WHERE owner=?", (pid,)).fetchone()[0] > 0
assert boss.delete(f"/api/mobile/phones/{pid}").status_code == 200
r = ro.get(N); assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"; save("error_revoked_401", r)
assert store._conn.execute("SELECT COUNT(*) FROM event_read WHERE owner=?", (pid,)).fetchone()[0] == 0
assert store._conn.execute("SELECT COUNT(*) FROM event_dev WHERE owner=?", (pid,)).fetchone()[0] == 0
# ---- unregister, audit trail, no secrets in events
assert a.delete(N + "/devices/me").json()["data"]["registered"] is False
import audit as AU
acts = [x.get("action") or x.get("event") for x in (AU.recent(200) if hasattr(AU, "recent") else [])]
blob = json.dumps(a.get(N + "?limit=100").json()); assert "token" not in blob.lower() and "fingerprint" not in blob.lower()
# ---- retention: the log is bounded
E.KEEP_EVENTS = 5; E._prune(); assert len(a.get(N + "?limit=100").json()["data"]["items"]) == 5
store._conn.execute("UPDATE events SET ts=ts-?", (40 * 86400,)); store._conn.commit(); E._prune(); assert a.get(N + "?limit=100").json()["data"]["items"] == []
print("notify tests ok; fixtures in", FIX)
