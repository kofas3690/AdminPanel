"""Deleting a backup copy from the phone: POST /backups/{name}/delete and the capability behind it (docs section 24, panel 6.35.0)."""
import os, sys, tempfile, json
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi import FastAPI
from fastapi.testclient import TestClient
import backup, backupphone, mobilebackups as MB, mobileapi, roles, auth
from auth import current_user
logs = []; MB.audit = lambda *a, **k: logs.append((a[2], k)); backupphone.audit = lambda *a, **k: logs.append((a[2], k))
calls = []
class R:
    def __init__(s, code, out="", err=""): s.returncode, s.stdout, s.stderr = code, out, err
N1, N2, N3 = "adminpanel-backup-20261120-020000.tar.gz", "adminpanel-backup-20261121-020000.tar.gz", "adminpanel-backup-20261122-020000.tar.gz"
st = {"running": False, "dest_ready": True, "names": [N1, N2, N3], "delete": "ok"}
def fake(*args, stdin=None, timeout=60):
    calls.append(args)
    if args[0] == "status":
        return R(0, json.dumps({"config": {"schedule": "daily", "hour": 3, "keep": 7, "sources": ["/etc"], "dest": "local"}, "skip_names": [], "free": 5, "total": 9,
                                "last": {"t": 1800000300, "ok": True, "name": N3, "size": 30}, "running": st["running"], "progress": None, "dest_path": "/x", "dest_ready": st["dest_ready"],
                                "targets": [], "archives": [{"name": n, "size": 10, "t": 1800000000 + i} for i, n in enumerate(st["names"])]}))
    if args[0] == "delete":
        if st["delete"] == "gone": return R(2, "", "no such backup")
        if st["delete"] == "fail": return R(2, "", "disk error")
        st["names"] = [n for n in st["names"] if n != args[1]]
        return R(0, "deleted")
    return R(0, "[]")
backup.run = fake
who = {"u": "boss"}
auth.load_users = lambda: {"boss": {"role": "admin"}, "op": {"role": "operator"}, "ro": {"role": "viewer"}}
roles.role_of = lambda u: (u or {}).get("role", "admin") if u else None
app = FastAPI(); app.include_router(mobileapi.router); app.include_router(backupphone.router)
app.dependency_overrides[current_user] = lambda: who["u"]
@app.middleware("http")
async def rid(request, call_next):
    request.state.request_id = "r1"; request.state.phone = None; return await call_next(request)
c = TestClient(app); B = "/api/mobile/v1"
FIX = os.environ.get("FIXDIR")
def save(name, r):
    if FIX:
        os.makedirs(FIX, exist_ok=True)
        open(f"{FIX}/{name}.json", "w").write(json.dumps({"status": r.status_code, "request_id_header": r.headers.get("x-request-id"), "body": r.json()}, indent=1, sort_keys=True))
def key(i): return {"Idempotency-Key": "delete-key-%02d" % i}
def dele(name, i, body=None): return c.post(B + f"/backups/{name}/delete", json={"name": name} if body is None else body, headers=key(i))
def deletes(): return [x for x in calls if x[0] == "delete"]
# off by default: no capability, nothing reaches the helper
assert backupphone.delete_enabled() is False
caps = c.get(B + "/capabilities").json()["data"]; assert caps["capabilities"]["backup_delete"] is False and caps["features"]["backup_delete"] is True
assert dele(N1, 1).status_code == 403 and not deletes()
# the web switch is separate from the restore switch
assert c.get("/api/backup/phone/delete").json() == {"enabled": False}
assert c.put("/api/backup/phone/delete", json={"enabled": True}).json() == {"enabled": True} and logs[-1][0] == "backup_phone_delete"
assert backupphone.enabled() is False                       # restore stayed off
caps = c.get(B + "/capabilities"); save("capabilities_delete_635", caps); assert caps.json()["data"]["capabilities"]["backup_delete"] is True
# only administrators: operators and read-only phones never get it
for u in ("op", "ro"):
    who["u"] = u; assert c.get(B + "/capabilities").json()["data"]["capabilities"]["backup_delete"] is False
    assert dele(N1, 2).status_code == 403
who["u"] = "boss"; assert not deletes()
# the key and the repeated name are required
assert c.post(B + f"/backups/{N1}/delete", json={"name": N1}).status_code == 400
assert dele(N1, 3, {"name": N2}).status_code == 400 and not deletes()
assert c.post(B + f"/backups/{N1}/delete", json={}, headers=key(3)).status_code == 422
assert dele("not-a-copy", 4, {"name": "not-a-copy"}).status_code == 404
# the real thing
r = dele(N1, 5); save("delete_done_635", r)
assert r.status_code == 200 and r.json()["data"] == {"deleted": N1, "remaining": 2} and deletes() == [("delete", N1)]
assert logs[-1][0] == "backup_delete" and logs[-1][1]["target"] == N1 and logs[-1][1]["ok"] is True and logs[-1][1]["via"] == "browser" and "request_id" in logs[-1][1]
n = len(calls); r = dele(N1, 5); assert r.headers["idempotent-replay"] == "true" and len(calls) == n
# a copy that is already gone
r = dele(N1, 6); save("delete_gone_635", r); assert r.status_code == 404
# refusals: a backup running, a check running, destination not connected
st["running"] = True; r = dele(N2, 7); save("delete_running_635", r); assert r.status_code == 409 and len(deletes()) == 1; st["running"] = False
assert MB._check_lock.acquire(blocking=False); assert dele(N2, 8).status_code == 409; MB._check_lock.release()
st["dest_ready"] = False; assert dele(N2, 9).status_code == 409; st["dest_ready"] = True
assert len(deletes()) == 1
# a helper failure is an error, and a retry really retries
st["delete"] = "fail"; assert dele(N2, 10).status_code != 200 and logs[-1][1]["ok"] is False
st["delete"] = "ok"; assert dele(N2, 10).status_code == 200
# the last copy is never deleted from the phone
r = dele(N3, 11); save("delete_only_635", r); assert r.status_code == 409 and "only backup copy" in r.text
assert len(deletes()) == 3 and st["names"] == [N3]
# switching it off again closes the door
assert c.put("/api/backup/phone/delete", json={"enabled": False}).json() == {"enabled": False}
assert dele(N3, 12).status_code == 403
import mobileaudit; src = open(os.path.join(os.path.dirname(mobileaudit.__file__), "mobileaudit.py")).read(); assert '"backup_delete"' in src and '"backup_phone_delete"' in src
print("backup_delete_v1 ok")
