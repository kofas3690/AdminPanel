import os, sys, tempfile, json
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi import FastAPI
from fastapi.testclient import TestClient
import backup, backupphone, mobilerestore as MR, mobileapi, roles, auth
from auth import current_user
logs = []; MR.audit = lambda *a, **k: logs.append((a[2], k)); backupphone.audit = MR.audit
calls = []
class R:
    def __init__(s, code, out="", err=""): s.returncode, s.stdout, s.stderr = code, out, err
NAME = "adminpanel-backup-20261120-020000.tar.gz"
def fake(*args, stdin=None, timeout=60):
    calls.append((args, stdin))
    if args[0] == "contents":
        return R(0, json.dumps({"total": 3, "matched": 2, "shown": [{"name": "etc/hostname", "size": 9, "kind": "f"}, {"name": "etc", "size": 0, "kind": "d"}], "truncated": False}))
    if args[0] == "restore":
        if "nothing" in (stdin or ""): return R(1, "", "nothing in this copy matches the chosen paths")
        return R(0, json.dumps({"ok": True, "folder": "/var/lib/adminpanel/restore/adminpanel-backup-20261120-020000", "restored": 2, "skipped": 0}))
    if args[0] == "restores":
        return R(0, json.dumps({"restores": [{"name": "adminpanel-backup-20261120-020000", "path": "/x", "files": 2, "size": 9, "t": 5}, {"name": "../evil", "path": "/y", "files": 1, "size": 1, "t": 1}], "dir": "/x"}))
    if args[0] == "restore-delete": return R(0, "deleted")
backup.run = fake
who = {"u": "boss"}
auth.load_users = lambda: {"boss": {"role": "admin"}, "op": {"role": "operator"}}
roles.role_of = lambda u: (u or {}).get("role", "admin") if u else None
app = FastAPI(); app.include_router(mobileapi.router); app.include_router(backupphone.router)
app.dependency_overrides[current_user] = lambda: who["u"]
@app.middleware("http")
async def rid(request, call_next):
    request.state.request_id = "r1"; request.state.phone = None; return await call_next(request)
c = TestClient(app); B = "/api/mobile/v1"; K = {"Idempotency-Key": "restore-key-01"}
FIX = os.environ.get("FIXDIR")      # when set, the real answers are also written as fixtures for the phone app's tests
def save(name, r):
    if FIX:
        os.makedirs(FIX, exist_ok=True)
        open(f"{FIX}/{name}.json", "w").write(json.dumps({"status": r.status_code, "request_id_header": r.headers.get("x-request-id"), "body": r.json()}, indent=1, sort_keys=True))
# off by default: no capability, nothing reachable, nothing reaches the helper
assert backupphone.enabled() is False
caps = c.get(B + "/capabilities").json()["data"]; assert caps["capabilities"]["restore"] is False and caps["features"]["restore"] is True
for m, u in (("get", f"/backups/{NAME}/files"), ("post", f"/backups/{NAME}/restore"), ("get", "/restores"), ("post", "/restores/adminpanel-backup-20261120-020000/delete")):
    assert getattr(c, m)(B + u, headers=K, **({"json": {}} if m == "post" else {})).status_code == 403, u
assert not calls
# the web switch
assert c.get("/api/backup/phone").json() == {"enabled": False}
assert c.put("/api/backup/phone", json={"enabled": True}).json() == {"enabled": True} and logs[-1][0] == "backup_phone_restore"
assert c.get(B + "/capabilities").json()["data"]["capabilities"]["restore"] is True
save("capabilities_admin_631", c.get(B + "/capabilities"))
# browsing
r = c.get(B + f"/backups/{NAME}/files?q=host"); j = r.json()["data"]
save("restore_files_631", r); assert r.status_code == 200 and j["matched"] == 2 and j["files"][0] == {"name": "etc/hostname", "size": 9, "kind": "f"} and calls[-1] == (("contents", NAME), "host")
assert c.get(B + "/backups/not-a-copy/files").status_code == 404
assert c.get(B + "/backups/adminpanel-backup-20261120-020000.tar.gz%2F..%2Fx/files").status_code == 404
# restoring
assert c.post(B + f"/backups/{NAME}/restore", json={"paths": ["etc/hostname"]}).status_code == 400      # key required
r = c.post(B + f"/backups/{NAME}/restore", json={"paths": ["etc/hostname", "  "]}, headers=K)
save("restore_done_631", r); assert r.status_code == 200 and r.json()["data"] == {"folder": "adminpanel-backup-20261120-020000", "restored": 2, "skipped": 0}
assert json.loads(calls[-1][1]) == {"paths": ["etc/hostname"]} and logs[-1][0] == "backup_restore" and logs[-1][1]["via"] == "browser" and "request_id" in logs[-1][1]
n = len(calls); r = c.post(B + f"/backups/{NAME}/restore", json={"paths": ["etc/hostname", "  "]}, headers=K); assert r.headers["idempotent-replay"] == "true" and len(calls) == n
r = c.post(B + f"/backups/{NAME}/restore", json={"paths": ["nothing"]}, headers={"Idempotency-Key": "restore-key-02"}); save("restore_nothing_400", r); assert r.status_code == 400 and "matches" in r.text and logs[-1][1]["ok"] is False
assert c.post(B + f"/backups/{NAME}/restore", json={"paths": ["a"] * 51}, headers={"Idempotency-Key": "restore-key-03"}).status_code == 422
# restored folders: junk names from the helper are dropped, deleting needs a key and a proper name
r = c.get(B + "/restores"); save("restores_631", r); assert [x["name"] for x in r.json()["data"]["restores"]] == ["adminpanel-backup-20261120-020000"]
assert c.post(B + "/restores/adminpanel-backup-20261120-020000/delete").status_code == 400
r = c.post(B + "/restores/adminpanel-backup-20261120-020000/delete", headers={"Idempotency-Key": "restore-key-04"}); assert r.json()["data"] == {"deleted": "adminpanel-backup-20261120-020000"} and logs[-1][0] == "backup_restore_delete"
assert c.post(B + "/restores/evil/delete", headers={"Idempotency-Key": "restore-key-05"}).status_code == 404
# one restore at a time
assert MR._lock.acquire(blocking=False)
assert c.post(B + f"/backups/{NAME}/restore", json={}, headers={"Idempotency-Key": "restore-key-06"}).status_code == 409
MR._lock.release()
# an operator never gets it, even with the switch on
who["u"] = "op"
assert c.get(B + "/capabilities").json()["data"]["capabilities"]["restore"] is False and c.get(B + "/restores").status_code == 403
# switching off closes it again
who["u"] = "boss"; c.put("/api/backup/phone", json={"enabled": False}); assert c.get(B + "/restores").status_code == 403
# the roles gate: a phone can never reach the switch; the v1 calls are open to the phone (the capability decides)
assert roles.decide("admin", "PUT", "/api/backup/phone", phone=True) and roles.decide("operator", "PUT", "/api/backup/phone") and roles.decide("viewer", "GET", "/api/backup/phone")
assert roles.decide("admin", "POST", B + f"/backups/{NAME}/restore", phone=True) is None
print("restore_v1 ok")
