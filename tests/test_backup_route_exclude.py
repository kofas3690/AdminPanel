import os, sys, json, tempfile
os.environ["ADMINPANEL_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi import FastAPI
from fastapi.testclient import TestClient
import backup, roles
from auth import current_user
class R:
    def __init__(s, code=0, out="", err=""): s.returncode, s.stdout, s.stderr = code, out, err
seen = []; logs = []
def fake(*args, stdin=None, timeout=60):
    seen.append((args, stdin, timeout))
    if args == ("sizes",): return R(0, json.dumps({"folders": [{"path": "/home/a", "bytes": 5, "skipped": False}], "totals": {"/home": 5}, "total": 5, "left_out_bytes": 0}))
    if args == ("set",): return R(1, "", "this path does not exist: /home/zz") if "zz" in stdin else R(0, "saved")
backup.run = fake; backup.audit = lambda *a, **k: logs.append((a[2], k))
app = FastAPI(); app.include_router(backup.router); app.dependency_overrides[current_user] = lambda: "kofi"
c = TestClient(app)
body = {"schedule": "daily", "hour": 3, "keep": 7, "sources": ["/home"], "dest": "local", "exclude": [" /home/a/dl ", "", "/home/a/vm"]}
assert c.put("/api/backup/settings", json=body).status_code == 200
sent = json.loads(seen[-1][1]); assert sent["exclude"] == ["/home/a/dl", "/home/a/vm"] and sent["sources"] == ["/home"] and logs[-1][0] == "backup_settings" and logs[-1][1]["left_out"] == 2
nob = {k: v for k, v in body.items() if k != "exclude"}                                   # the old page form still works
assert c.put("/api/backup/settings", json=nob).status_code == 200 and json.loads(seen[-1][1])["exclude"] == []
r = c.put("/api/backup/settings", json={**body, "exclude": ["/home/zz"]}); assert r.status_code == 400 and "does not exist" in r.text and logs[-1][1]["left_out"] == 1
assert c.put("/api/backup/settings", json={**body, "exclude": ["/x%d" % i for i in range(31)]}).status_code == 422
r = c.get("/api/backup/sizes"); assert r.status_code == 200 and r.json()["total"] == 5 and seen[-1][2] >= 120
# who may use it
assert roles.decide("viewer", "GET", "/api/backup/sizes") is None
assert roles.decide("viewer", "PUT", "/api/backup/settings")
print("backup route exclude ok")
