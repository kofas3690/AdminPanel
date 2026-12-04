"""The copy to another server on the phone (panel 7.0.0, docs section 40): administrators on a full phone see its state
and the last copies, and start a copy at once, followed as a job. Real sign-ins and paired phones through the whole app;
the copy helper is stood in for. The key and its line never reach a phone."""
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
import offsite as OF, mobileoffsite as MO
logs = []
MO.audit = lambda *a, **k: logs.append((a[2], k)); OF.audit = lambda *a, **k: logs.append((a[2], k))
NOW = int(time.time())
PUB = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPUBLICKEYPUBLICKEYPUBLICKEYPUBLICKEY adminpanel-backups@web1"
GOOD = {"t": NOW - 7200, "secs": 95, "by": "system", "ok": True, "sent_files": 2, "sent_bytes": 1470103552, "deleted": 1, "total_bytes": 9126805504, "files": 14, "error": ""}
BAD = {"t": NOW - 3600, "secs": 16, "by": "boss", "ok": False, "sent_files": 0, "sent_bytes": 0, "deleted": 0, "total_bytes": 0, "files": 0,
       "error": "The other server refused the key. Put the key line in authorized_keys there (see step 3)."}
ST = {"config": {"enabled": True, "host": "backup.example.com", "port": 2222, "user": "bk", "path": "web1", "hour": 4, "mirror": True, "bwlimit_kb": 0, "rrsync": True},
      "public_key": PUB, "authorized_keys_line": 'command="rrsync -wo /FULL/PATH/OF/THE/FOLDER",restrict ' + PUB,
      "trusted": {"key_type": "ED25519", "fingerprint": "SHA256:z0X68ZdqObriFoLSYcS5+lKU2PItNmdvo0e4ZlsaMxY"},
      "last": BAD, "history": [BAD, GOOD], "running": False, "last_ok": GOOD["t"], "rsync": True, "hostname": "web1"}
state = {"st": json.loads(json.dumps(ST))}
OF.helper = lambda *a, stdin=None, timeout=120: json.loads(json.dumps(state["st"])) if a == ("status",) else (_ for _ in ()).throw(AssertionError(a))
calls, outcome = [], {"code": 0}
class FakeP:
    def __init__(self, args, **k):
        calls.append(tuple(args[3:]))
        e = dict(GOOD, t=NOW, by=args[4], sent_files=1, sent_bytes=735051776, deleted=0)
        out = ["Copying the finished backups in /mnt/backup/ to bk@backup.example.com:.", "sent adminpanel-ctr--container--jellyfin--20261204-020000.tar.gz",
               "Done: 1 file(s) sent (735051776 bytes), 0 removed there.", "RESULT " + json.dumps(e)]
        if outcome["code"]:
            e = dict(BAD, t=NOW, by=args[4])
            out = ["Copying the finished backups in /mnt/backup/ to bk@backup.example.com:.", "Failed: " + e["error"] + " 0 file(s) sent (0 bytes), 0 removed there.",
                   "RESULT " + json.dumps(e)]
        self.stdout = iter(l + "\n" for l in out)
    def wait(self, timeout=None): time.sleep(0.05); return outcome["code"]
OF.subprocess = types.SimpleNamespace(Popen=FakeP, PIPE=-1, STDOUT=-2, DEVNULL=-3, run=None, TimeoutExpired=Exception)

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
B = "/api/mobile/v1/offsite"
n = [0]
def K():
    n[0] += 1; return {"Idempotency-Key": "offsite-key-%03d" % n[0]}
def follow(c, jid):
    for _ in range(100):
        r = c.get(B + "/jobs/" + jid)
        if r.json()["data"]["status"] != "running": return r
        time.sleep(0.05)
    raise AssertionError("job never ended")

# who: administrators on a full phone
r = a.get("/api/mobile/v1/capabilities"); save("capabilities_offsite_700", r)
C = r.json()["data"]; assert C["features"]["offsite"] is True and C["capabilities"]["offsite"] is True
for c in (o, v, ro):
    assert c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["offsite"] is False
    assert c.get(B).status_code == 403 and c.post(B + "/run", headers=K()).status_code == 403
# the state and the last copies; never the key or its line
r = a.get(B); save("offsite_700", r); D = r.json()["data"]
assert D["set_up"] is True and D["enabled"] is True and D["host"] == "backup.example.com" and D["port"] == 2222 and D["user"] == "bk" and D["hour"] == 4
assert D["trusted"]["fingerprint"].startswith("SHA256:z0X6") and D["last"]["ok"] is False and "refused the key" in D["last"]["error"]
assert [h["ok"] for h in D["history"]] == [False, True] and D["history"][1]["sent_bytes"] == 1470103552 and D["last_ok"] == GOOD["t"] and D["stale"] is False
assert D["running"] is False and D["rsync"] is True
assert "AAAAC3" not in r.text and "public_key" not in D and "authorized_keys_line" not in D and "rrsync" not in D
# old: two days without a good copy while it is on
state["st"]["last_ok"] = NOW - 3 * 86400; state["st"]["history"] = [BAD]
r = a.get(B); save("offsite_stale_700", r); assert r.json()["data"]["stale"] is True
state["st"]["config"]["enabled"] = False; assert a.get(B).json()["data"]["stale"] is False
# not set up yet: no copy can start
state["st"] = {"config": {"enabled": False, "host": "", "port": 22, "user": "", "path": "", "hour": 4, "mirror": True, "bwlimit_kb": 0, "rrsync": True},
               "public_key": PUB, "authorized_keys_line": "", "trusted": None, "last": {}, "history": [], "running": False, "last_ok": 0, "rsync": True}
r = a.get(B); save("offsite_not_set_up_700", r); D = r.json()["data"]
assert D["set_up"] is False and D["trusted"] is None and D["last"] is None and D["history"] == [] and D["last_ok"] == 0
r = a.post(B + "/run", headers=K()); save("offsite_run_not_set_up_700", r); assert r.status_code == 400 and "not set up" in r.json()["error"]["message"] and calls == []
state["st"] = json.loads(json.dumps(ST))
# Copy now: the key is required, a job, audited with the phone
assert a.post(B + "/run").status_code == 400
k = K(); r = a.post(B + "/run", headers=k); save("offsite_run_700", r)
assert r.status_code == 202; jid = r.json()["data"]["job"]
r = follow(a, jid); save("offsite_job_done_700", r); J = r.json()["data"]
assert J["status"] == "done" and J["result"]["ok"] is True and J["result"]["sent_files"] == 1 and J["result"]["by"] == "boss" and J["lines"][-1].startswith("Done:"), J
assert calls[-1] == ("run", "boss"), calls
assert any(l[0] == "phone_offsite_copy" and l[1]["phone"] for l in logs) and any(l[0] == "offsite_copy" and l[1]["ok"] for l in logs), logs
r = a.post(B + "/run", headers=k); assert r.headers["idempotent-replay"] == "true" and len(calls) == 1
# one at a time
state["st"]["running"] = True
r = a.post(B + "/run", headers=K()); save("offsite_run_busy_700", r); assert r.status_code == 409 and len(calls) == 1
assert a.get(B).json()["data"]["running"] is True
state["st"]["running"] = False
OF._run["on"] = True; assert a.post(B + "/run", headers=K()).status_code == 409 and a.get(B).json()["data"]["running"] is True; OF._run["on"] = False
# a failure says why
outcome["code"] = 1
r = a.post(B + "/run", headers=K()); jid = r.json()["data"]["job"]
r = follow(a, jid); save("offsite_job_failed_700", r); J = r.json()["data"]
assert J["status"] == "failed" and "refused the key" in J["error"] and J["result"]["ok"] is False, J
outcome["code"] = 0
# another kind of job is not one of these
import containers
other = containers._new_job("backup", "Back up container jellyfin", "boss")
assert a.get(B + "/jobs/" + other["id"]).status_code == 404 and a.get(B + "/jobs/nope").status_code == 404
# the alert opens the Backups screen
import mobileevents
assert mobileevents.classify({"kind": "offsite", "id": "offsite:failed"})[:4] == ("backup_offsite_failed", "backup", None, "backups")
# the contract and the audit names
doc = open("docs/mobile-api-v1.md").read(); assert "## 40. The copy to another server" in doc and "`backup_offsite_failed` (since 6.99.0, warning, `target.kind` `backup`, `screen` `backups`" in doc
import mobileaudit
assert mobileaudit.LABELS["phone_offsite_copy"] and mobileaudit.LABELS["offsite_forget"]
print("offsite v1 ok")
