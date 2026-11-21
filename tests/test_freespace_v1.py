import os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import freespace, mobilefreespace as MF, mobileapi, roles, auth
from auth import current_user
GB = 1024 ** 3
STATUS = {"total": 20 * GB, "free": 2 * GB, "apt_cache_bytes": 600 * 1024 * 1024, "journal_bytes": 40 * 1024 * 1024,
          "removable": [{"name": "linux-image-6.8.0-20-generic", "bytes": 300 * 1024 * 1024, "protected": False},
                        {"name": "libfoo1", "bytes": 2 * 1024 * 1024, "protected": False}] + [{"name": "p%d" % i, "bytes": i, "protected": False} for i in range(12)],
          "removable_error": None, "running_kernel": "6.8.0-31-generic",
          "lvm": {"vg": "vg", "vg_free_bytes": 0, "can_grow": False, "lv_bytes": 20 * GB, "lv_path": "/dev/vg/root", "fstype": "ext4"}}
calls = []
def fake(*args, timeout=120):
    calls.append(args)
    if isinstance(STATUS, Exception): raise STATUS
    return STATUS
freespace.run = fake
auth.load_users = lambda: {"viewer1": {"role": "viewer"}, "boss": {"role": "admin"}}
roles.role_of = lambda u: (u or {}).get("role") if u else None
who = {"u": "viewer1"}
app = FastAPI(); app.include_router(mobileapi.router); app.dependency_overrides[current_user] = lambda: who["u"]
@app.middleware("http")
async def rid(request, call_next):
    request.state.request_id = "r1"; request.state.phone = None; return await call_next(request)
c = TestClient(app); U = "/api/mobile/v1/freespace"
assert c.get("/api/mobile/v1/capabilities").json()["data"]["features"]["freespace"] is True
r = c.get(U); assert r.status_code == 200, r.text
j = r.json()["data"]
assert j["disk"] == {"total": 20 * GB, "free": 2 * GB, "used": 18 * GB, "percent": 90.0}, j["disk"]
ids = [i["id"] for i in j["ideas"]]
assert ids[:2] == ["apt_cache", "unused_packages"] and set(ids) == {"apt_cache", "unused_packages", "journal", "grow_root"}, ids     # available first, biggest first
by = {i["id"]: i for i in j["ideas"]}
assert by["apt_cache"]["available"] and by["apt_cache"]["bytes"] == 600 * 1024 * 1024
u = by["unused_packages"]; assert u["available"] and "14 packages" in u["detail"] and len(u["examples"]) == 8 and u["examples"][0] == "linux-image-6.8.0-20-generic"
assert by["journal"]["available"] is False                      # 40 MB is not worth a screen
assert by["grow_root"]["available"] is False and "Enlarge the virtual disk" in by["grow_root"]["detail"] and by["grow_root"]["bytes"] == 0
assert "argv" not in str(j) and "/usr" not in str(j)
# kept for 30 s: a second look does not ask the helper again
n = len(calls); c.get(U); assert len(calls) == n
# a protected package makes the removal unavailable, and says so
MF._cache["t"] = 0; STATUS = {**STATUS, "removable": [{"name": "nginx-common", "bytes": 5, "protected": True}], "lvm": {"vg_free_bytes": 5 * GB, "can_grow": True, "fstype": "ext4"}}
j = c.get(U).json()["data"]; by = {i["id"]: i for i in j["ideas"]}
assert by["unused_packages"]["available"] is False and "protected" in by["unused_packages"]["detail"]
assert by["grow_root"]["available"] is True and by["grow_root"]["bytes"] == 5 * GB
# no LVM, apt trouble
MF._cache["t"] = 0; STATUS = {"total": 10 * GB, "free": 5 * GB, "apt_cache_bytes": 0, "journal_bytes": 0, "removable": None, "removable_error": "apt could not tell", "lvm": None}
j = c.get(U).json()["data"]; by = {i["id"]: i for i in j["ideas"]}
assert j["removable_error"] == "apt could not tell" and by["unused_packages"]["available"] is False and "not on LVM" in by["grow_root"]["detail"]
assert j["disk"]["percent"] == 50.0
# a helper that fails gives the reason, and a later success is not blocked by the failure
MF._cache.update(t=0, data=None); STATUS = HTTPException(400, "The helper failed")
assert c.get(U).status_code == 400
STATUS = {"total": 1, "free": 1, "removable": []}
assert c.get(U).status_code == 200
# nothing is ever changed from here
for m in ("post", "put", "delete"):
    assert getattr(c, m)(U).status_code in (404, 405), m
print("freespace v1 ok")
