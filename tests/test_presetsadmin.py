import os
import sys, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import presetsadmin as pa, roles
from fastapi import FastAPI
from fastapi.testclient import TestClient
from auth import current_user
logs = []; pa.audit = lambda *a, **k: logs.append((a[2], k))
app = FastAPI(); app.include_router(pa.router); app.dependency_overrides[current_user] = lambda: "kofi"
c = TestClient(app)
calls = []
class R:
    def __init__(s, code, out="", err=""): s.returncode, s.stdout, s.stderr = code, out, err
def fake(*args, stdin=None, timeout=20):
    calls.append((args, stdin))
    if args == ("dump",): return R(0, json.dumps({"presets": [{"id": "a", "label": "A", "description": "", "kind": "safe", "argv": ["/usr/bin/df"], "timeout": 5, "note": "", "admin_only": False}], "skipped": 0, "max": 20}))
    if args == ("save",):
        return R(3 if "bad" in stdin else 0, json.dumps({"saved": 1}), "preset x: the program must be a full path" if "bad" in stdin else "")
pa.helper = fake
j = c.get("/api/presetsadmin").json(); assert j["presets"][0]["id"] == "a" and j["max"] == 20
good = {"presets": [{"id": "a", "label": "A", "argv": ["/usr/bin/df", "-h"], "kind": "safe", "timeout": 5}]}
r = c.put("/api/presetsadmin", json=good); assert r.status_code == 200 and r.json() == {"saved": 1}
sent = json.loads(calls[-1][1]); assert sent["presets"][0]["argv"] == ["/usr/bin/df", "-h"] and sent["presets"][0]["admin_only"] is False and sent["presets"][0]["description"] == ""
assert logs[-1][0] == "presets_save" and logs[-1][1]["count"] == 1
r = c.put("/api/presetsadmin", json={"presets": [{"id": "x", "label": "bad", "argv": ["df"]}]}); assert r.status_code == 400 and "full path" in r.json()["detail"] and logs[-1][0] == "presets_save_refused"
assert c.put("/api/presetsadmin", json={"presets": [{"id": "x", "label": "x", "argv": []}]}).status_code == 422
assert c.put("/api/presetsadmin", json={"presets": [good["presets"][0]] * 21}).status_code == 422
assert c.put("/api/presetsadmin", json={"presets": [{"id": "x", "label": "x", "argv": ["/a"], "timeout": 99}]}).status_code == 422
# who may use it
for role in ("operator", "viewer"):
    for m in ("GET", "PUT"):
        assert roles.decide(role, m, "/api/presetsadmin") is not None, (role, m)
assert roles.decide("admin", "PUT", "/api/presetsadmin") is None
assert roles.decide("admin", "PUT", "/api/presetsadmin", phone=True) is not None and roles.decide("admin", "GET", "/api/presetsadmin", phone=True) is not None
print("presetsadmin ok")
