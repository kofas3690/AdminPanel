import os, sys, tempfile, json
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi import FastAPI
from fastapi.testclient import TestClient
import presetsphone, presetsadmin, mobilepresets as MP, mobileapi, roles, auth
from auth import current_user
logs = []; MP.audit = lambda *a, **k: logs.append((a[2], k)); presetsphone.audit = MP.audit
calls = []
class R:
    def __init__(s, code, out="", err=""): s.returncode, s.stdout, s.stderr = code, out, err
def fake(*args, stdin=None, timeout=20):
    calls.append((args, stdin))
    if args == ("dump",): return R(0, json.dumps({"presets": [{"id": "a", "label": "A", "description": "", "kind": "safe", "argv": ["/usr/bin/df"], "timeout": 5, "note": "", "admin_only": False}], "skipped": 1, "max": 20}))
    if args == ("save",): return R(3 if "bad" in stdin else 0, json.dumps({"saved": 1}), "preset x: the program must be a full path" if "bad" in stdin else "")
presetsadmin.helper = fake
who = {"u": "boss"}; role = {"r": "admin"}
auth.load_users = lambda: {"boss": {"role": role["r"]}, "op": {"role": "operator"}}
roles.role_of = lambda u: (u or {}).get("role", "admin") if u else None
app = FastAPI(); app.include_router(mobileapi.router); app.include_router(presetsphone.router)
app.dependency_overrides[current_user] = lambda: who["u"]
@app.middleware("http")
async def rid(request, call_next):
    request.state.request_id = "r1"; request.state.phone = None; return await call_next(request)
c = TestClient(app); P = "/api/mobile/v1/presets/manage"; K = {"Idempotency-Key": "edit-key-0001"}
# switched off by default: no capability, no access
assert presetsphone.enabled() is False
caps = c.get("/api/mobile/v1/capabilities").json()["data"]; assert caps["capabilities"]["presets_edit"] is False and caps["features"]["presets_edit"] is True
assert c.get(P).status_code == 403 and c.put(P, json={"presets": []}, headers=K).status_code == 403
# the web switch
assert c.get("/api/presetsadmin/phone").json() == {"enabled": False}
assert c.put("/api/presetsadmin/phone", json={"enabled": True}).json() == {"enabled": True} and logs[-1][0] == "presets_phone_edit"
assert c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["presets_edit"] is True
r = c.get(P); j = r.json()["data"]; assert r.status_code == 200 and j["presets"][0]["argv"] == ["/usr/bin/df"] and j["skipped"] == 1 and j["max"] == 20
good = {"presets": [{"id": "a", "label": "A", "argv": ["/usr/bin/df", "-h"], "kind": "safe", "timeout": 5}]}
assert c.put(P, json=good).status_code == 400                                   # an Idempotency-Key is required
r = c.put(P, json=good, headers=K); assert r.status_code == 200 and r.json()["data"] == {"saved": 1}
assert logs[-1][0] == "presets_save" and logs[-1][1]["count"] == 1 and "request_id" in logs[-1][1]
n = len(calls); r = c.put(P, json=good, headers=K); assert r.headers["idempotent-replay"] == "true" and len(calls) == n      # a retry does not save twice
r = c.put(P, json={"presets": [{"id": "x", "label": "bad", "argv": ["df"]}]}, headers={"Idempotency-Key": "edit-key-0002"}); assert r.status_code == 400 and "full path" in r.text and logs[-1][0] == "presets_save_refused"
assert c.put(P, json={"presets": [{"id": "x", "label": "x", "argv": []}]}, headers={"Idempotency-Key": "edit-key-0003"}).status_code == 422
# an operator never gets it, even with the switch on
who["u"] = "op"
assert c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["presets_edit"] is False and c.get(P).status_code == 403
# switching off closes it again
who["u"] = "boss"; c.put("/api/presetsadmin/phone", json={"enabled": False}); assert c.get(P).status_code == 403
# the roles gate: a phone can never reach the switch, nor the web editor
assert roles.decide("admin", "PUT", "/api/presetsadmin/phone", phone=True) and roles.decide("admin", "PUT", "/api/presetsadmin", phone=True)
assert roles.decide("operator", "PUT", "/api/presetsadmin/phone") and roles.decide("viewer", "GET", "/api/presetsadmin/phone")
assert roles.decide("admin", "PUT", "/api/mobile/v1/presets/manage", phone=True) is None
print("presets_edit_v1 ok")
