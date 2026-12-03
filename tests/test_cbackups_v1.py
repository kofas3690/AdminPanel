"""Container and stack backups on the phone (panel 6.95.0, docs section 39): administrators on a full phone list the
backups and the schedule's state, back up now and put one back (the name typed), each followed as a job. Real sign-ins
and paired phones through the whole app; the backup helper is stood in for."""
import os, sys, tempfile, types, json, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = "JBSWY3DPEHPK3PXP"
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
from app import app
import cbackups as CB, mobilecbackups as MC
logs = []; real = MC.audit
MC.audit = lambda *a, **k: logs.append((a[2], k)); CB.audit = lambda *a, **k: logs.append((a[2], k))
F1, F2, F3 = ("adminpanel-ctr--container--jellyfin--20261203-020000.tar.gz", "adminpanel-ctr--container--jellyfin--20261204-020000.tar.gz",
              "adminpanel-ctr--stack--wiki--20261204-021500.tar.gz")
LIST = {"connected": True, "dest": "local", "backups": [{"file": F1, "kind": "container", "name": "jellyfin", "when": 1796263200, "size": 734003200},
        {"file": F3, "kind": "stack", "name": "wiki", "when": 1796351700, "size": 52428800}, {"file": F2, "kind": "container", "name": "jellyfin", "when": 1796349600, "size": 735051776}]}
CB._run = lambda *a, timeout=120: types.SimpleNamespace(stdout=json.dumps(LIST), returncode=0)
calls, outcome = [], {"code": 0}
class FakeP:
    def __init__(self, args, **k):
        calls.append(tuple(args[3:]))
        if args[3] == "cbackup":
            out = ["Stopping jellyfin so that its data is copied in one piece...", "Saving /srv/apps/jellyfin/config (/config in the container)",
                   "Started jellyfin again.", f"Saved as {F2} (735051776 bytes) in 41 s.", "RESULT " + json.dumps({"file": F2, "size": 735051776, "skipped": [], "pruned": 0})]
        else:
            out = ["Stopping jellyfin...", "Moved /srv/apps/jellyfin/config aside as /srv/apps/jellyfin/config.before-restore-20261204-090000", "Put back 1 folder.", "Started jellyfin again."]
        if outcome["code"]:
            out = ["The backup destination is not connected (no such share). Check it on the Backups page."]
        self.stdout = iter(l + "\n" for l in out)
    def wait(self, timeout=None): return outcome["code"]
CB.subprocess = types.SimpleNamespace(Popen=FakeP, PIPE=-1, STDOUT=-2, DEVNULL=-3, run=None, TimeoutExpired=Exception)
CB.sched["cfg"] = dict(CB.DEFAULTS, enabled=True, containers=["jellyfin"], stacks=["wiki"], days=[0, 1, 2, 3, 4], keep=7)
CB.sched["state"] = {"last_day": "2026-12-04", "failed": {"s:wiki": {"t": 1796351700, "why": "The backup destination is not connected."}},
                     "history": [{"t": 1796351700, "kind": "stack", "name": "wiki", "ok": False, "why": "The backup destination is not connected.", "file": "", "size": 0},
                                 {"t": 1796349600, "kind": "container", "name": "jellyfin", "ok": True, "why": "", "file": F2, "size": 735051776}]}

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
boss, ops, eye = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234")
a, o, v = mk(boss, "Boss!pass123"), mk(ops, "Ops!pass1234"), mk(eye, "Eye!pass1234")
ro = mk(boss, "Boss!pass123", ro=True, name="Look only")
B = "/api/mobile/v1/container-backups"
n = [0]
def K():
    n[0] += 1; return {"Idempotency-Key": "cbackup-key-%03d" % n[0]}
def follow(c, jid):
    for _ in range(100):
        r = c.get(B + "/jobs/" + jid)
        if r.json()["data"]["status"] != "running": return r
        time.sleep(0.05)
    raise AssertionError("job never ended")

# who: administrators on a full phone
r = a.get("/api/mobile/v1/capabilities"); save("capabilities_cbackups_695", r)
C = r.json()["data"]; assert C["features"]["container_backups"] is True and C["capabilities"]["container_backups"] is True
for c in (o, v, ro):
    assert c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["container_backups"] is False
    assert c.get(B).status_code == 403 and c.post(B + "/run", json={"kind": "container", "name": "jellyfin"}, headers=K()).status_code == 403
    assert c.post(B + "/restore", json={"file": F1, "confirm": "jellyfin"}, headers=K()).status_code == 403
# every backup, newest first, and the schedule's state
r = a.get(B); save("cbackups_all_695", r); D = r.json()["data"]
assert [b["file"] for b in D["backups"]] == [F3, F2, F1] and D["connected"] is True and D["schedule"]["keep"] == 7 and D["schedule"]["days"] == [0, 1, 2, 3, 4]
assert D["schedule"]["containers"] == ["jellyfin"] and "chosen" not in D["schedule"] and len(D["last"]) == 2 and D["failed"][0]["name"] == "wiki"
# one container's
r = a.get(B + "?kind=container&name=jellyfin"); save("cbackups_container_695", r); D = r.json()["data"]
assert [b["file"] for b in D["backups"]] == [F2, F1] and D["schedule"]["chosen"] is True and [x["name"] for x in D["last"]] == ["jellyfin"] and D["failed"] == []
r = a.get(B + "?kind=stack&name=wiki"); save("cbackups_stack_695", r); D = r.json()["data"]
assert [b["file"] for b in D["backups"]] == [F3] and D["schedule"]["chosen"] is True and D["failed"][0]["why"].startswith("The backup destination")
for q in ("?name=jellyfin", "?kind=container&name=../x", "?kind=box"):
    assert a.get(B + q).status_code in (400, 422), q
# back up now: a job, the number kept from the Backups page, audited with the phone
assert a.post(B + "/run", json={"kind": "container", "name": "jellyfin"}).status_code == 400          # the key is required
assert a.post(B + "/run", json={"kind": "container", "name": "Bad Name!"}, headers=K()).status_code == 400
k = K(); r = a.post(B + "/run", json={"kind": "container", "name": "jellyfin", "stop": True}, headers=k); save("cbackups_run_695", r)
assert r.status_code == 202; jid = r.json()["data"]["job"]
r = follow(a, jid); save("cbackups_job_done_695", r); J = r.json()["data"]
assert J["status"] == "done" and J["result"] == {"file": F2, "size": 735051776} and J["lines"][-1].startswith("Saved as"), J
assert calls[-1] == ("cbackup", "container", "jellyfin", "1", "boss", "7"), calls
assert any(l[0] == "phone_container_backup" and l[1]["phone"] for l in logs) and any(l[0] == "container_backup" and l[1]["ok"] for l in logs), logs
r = a.post(B + "/run", json={"kind": "container", "name": "jellyfin", "stop": True}, headers=k); assert r.headers["idempotent-replay"] == "true" and len(calls) == 1
# a failure says why
outcome["code"] = 1
r = a.post(B + "/run", json={"kind": "stack", "name": "wiki", "stop": False}, headers=K()); jid = r.json()["data"]["job"]
r = follow(a, jid); save("cbackups_job_failed_695", r); J = r.json()["data"]
assert J["status"] == "failed" and "not connected" in J["error"] and J["result"] is None and calls[-1][:4] == ("cbackup", "stack", "wiki", "0")
outcome["code"] = 0
# put back: the name typed, a job, audited
r = a.post(B + "/restore", json={"file": F1, "confirm": "jelly"}, headers=K()); save("cbackups_restore_wrong_695", r)
assert r.status_code == 400 and "jellyfin" in r.json()["error"]["message"]
assert a.post(B + "/restore", json={"file": "../etc/passwd", "confirm": "x"}, headers=K()).status_code == 422
assert a.post(B + "/restore", json={"file": "adminpanel-backup-20261201-030000.tar.gz", "confirm": "x"}, headers=K()).status_code == 422
k = K(); r = a.post(B + "/restore", json={"file": F1, "confirm": " jellyfin "}, headers=k); save("cbackups_restore_695", r)
assert r.status_code == 202 and r.json()["data"]["name"] == "jellyfin" and r.json()["data"]["kind"] == "container"
r = follow(a, r.json()["data"]["job"]); assert r.json()["data"]["status"] == "done" and calls[-1] == ("crestore", F1, "boss")
assert any(l[0] == "phone_container_restore" and l[1]["target"] == F1 for l in logs) and any(l[0] == "container_restore" for l in logs)
# another kind of job is not one of these
import containers
other = containers._new_job("stack", "Deploy stack wiki", "boss")
assert a.get(B + "/jobs/" + other["id"]).status_code == 404 and a.get(B + "/jobs/nope").status_code == 404
# the contract and the audit names
doc = open("docs/mobile-api-v1.md").read(); assert "## 39. Container and stack backups" in doc
import mobileaudit
assert mobileaudit.LABELS["phone_container_backup"] and mobileaudit.LABELS["phone_container_restore"]
print("cbackups v1 ok")
