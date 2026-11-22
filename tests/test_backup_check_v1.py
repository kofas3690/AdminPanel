"""Checking a backup copy from the phone: POST /backups/{name}/check, and the 'checked' result on copies (docs section 23)."""
import os, sys, tempfile, json
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi import FastAPI
from fastapi.testclient import TestClient
import backup, mobilebackups as MB, mobileapi, roles, auth
from auth import current_user
logs = []; MB.audit = lambda *a, **k: logs.append((a[2], k))
calls = []
class R:
    def __init__(s, code, out="", err=""): s.returncode, s.stdout, s.stderr = code, out, err
N1, N2, N3 = "adminpanel-backup-20261120-020000.tar.gz", "adminpanel-backup-20261121-020000.tar.gz", "adminpanel-backup-20261122-020000.tar.gz"
mode = {"verify": "ok"}
def fake(*args, stdin=None, timeout=60):
    calls.append(args)
    if args[0] == "status":
        return R(0, json.dumps({"config": {"schedule": "daily", "hour": 3, "keep": 7, "sources": ["/etc"], "dest": "local"}, "skip_names": [], "free": 5, "total": 9,
                                "last": {"t": 1800000300, "ok": True, "name": N3, "size": 30}, "running": False, "progress": None, "dest_path": "/x", "dest_ready": True, "targets": [],
                                "archives": [{"name": N1, "size": 10, "t": 1800000100, "checked_t": 1800000500, "checked_ok": False},
                                             {"name": N2, "size": 20, "t": 1800000200, "checked_t": 1800000600, "checked_ok": True},
                                             {"name": N3, "size": 30, "t": 1800000300}]}))
    if args[0] == "history":
        return R(0, json.dumps([{"t": 1800000300, "ok": True, "name": N3, "size": 30, "dest": "local"}, {"t": 1800000100, "ok": True, "name": N1, "size": 10, "dest": "local"}]))
    if args[0] == "verify":
        m = mode["verify"]
        if m == "ok": return R(0, json.dumps({"ok": True, "entries": 16796}))
        if m == "damaged": return R(2, "", "this archive is damaged: gzip: stdin: unexpected end of file")
        if m == "gone": return R(2, "", "no such backup")
        if m == "offline": return R(2, "", "the backup destination is not connected")
        return R(2, "", "something else broke")
backup.run = fake
who = {"u": "boss"}
auth.load_users = lambda: {"boss": {"role": "admin"}, "op": {"role": "operator"}, "ro": {"role": "viewer"}}
roles.role_of = lambda u: (u or {}).get("role", "admin") if u else None
app = FastAPI(); app.include_router(mobileapi.router)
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
def key(i): return {"Idempotency-Key": "check-key-%02d" % i}
assert c.get(B + "/capabilities").json()["data"]["features"]["backup_check"] is True
# the copies say whether and when they were checked (everyone may read this)
who["u"] = "ro"
r = c.get(B + "/backups/copies"); save("copies_checked_633", r); items = {x["name"]: x for x in r.json()["data"]["items"]}
assert items[N1]["checked"] == {"t": 1800000500, "ok": False} and items[N2]["checked"] == {"t": 1800000600, "ok": True} and items[N3]["checked"] is None
j = c.get(B + "/backups").json()["data"]; assert j["last_success"]["checked"] is None and j["last"]["name"] == N3
hr = c.get(B + "/backups/history"); save("history_checked_633", hr); h = hr.json()["data"]["items"]; assert {x["name"]: x["checked"] for x in h}[N1] == {"t": 1800000500, "ok": False}
assert c.get(B + f"/backups/copies/{N2}").json()["data"]["checked"] == {"t": 1800000600, "ok": True}
# a read-only phone cannot start a check, and nothing reaches the helper
n = len(calls); assert c.post(B + f"/backups/{N3}/check", headers=key(1)).status_code == 403 and not any(x[0] == "verify" for x in calls[n:])
# an operator (same right as starting a backup) can; the key is required
who["u"] = "op"
assert c.post(B + f"/backups/{N3}/check").status_code == 400
r = c.post(B + f"/backups/{N3}/check", headers=key(2)); save("check_ok_633", r)
j = r.json()["data"]; assert r.status_code == 200 and j["ok"] is True and j["entries"] == 16796 and j["name"] == N3 and j["checked_t"] > 0
assert calls[-1] == ("verify", N3) and logs[-1][0] == "backup_check" and logs[-1][1]["ok"] is True and logs[-1][1]["target"] == N3 and logs[-1][1]["via"] == "browser" and "request_id" in logs[-1][1]
n = len(calls); r = c.post(B + f"/backups/{N3}/check", headers=key(2)); assert r.headers["idempotent-replay"] == "true" and len(calls) == n
# a damaged copy is an answer, not an error
mode["verify"] = "damaged"
r = c.post(B + f"/backups/{N1}/check", headers=key(3)); save("check_damaged_633", r)
j = r.json()["data"]; assert r.status_code == 200 and j["ok"] is False and "unexpected end" in j["error"] and "entries" not in j and logs[-1][1]["ok"] is False
# the other outcomes
mode["verify"] = "gone"; assert c.post(B + f"/backups/{N1}/check", headers=key(4)).status_code == 404
mode["verify"] = "offline"; assert c.post(B + f"/backups/{N1}/check", headers=key(5)).status_code == 409
mode["verify"] = "other"; assert c.post(B + f"/backups/{N1}/check", headers=key(6)).status_code == 502
mode["verify"] = "ok"
assert c.post(B + "/backups/not-a-copy/check", headers=key(7)).status_code == 404
assert c.post(B + f"/backups/{N1}%2F..%2Fx/check", headers=key(8)).status_code == 404
# one check at a time
assert MB._check_lock.acquire(blocking=False)
assert c.post(B + f"/backups/{N2}/check", headers=key(9)).status_code == 409
MB._check_lock.release()
assert c.post(B + f"/backups/{N2}/check", headers=key(9)).status_code == 200
# an administrator may too; the audit page knows the event
who["u"] = "boss"; assert c.post(B + f"/backups/{N2}/check", headers=key(10)).status_code == 200
import mobileaudit; assert "backup_check" in open(os.path.join(os.path.dirname(mobileaudit.__file__), "mobileaudit.py")).read()
print("backup_check_v1 ok")
