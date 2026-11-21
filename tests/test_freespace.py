import os, sys, json, threading, types
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
# ---- the root helper, with its outside world replaced
ns = {"__name__": "helper"}
exec(compile(open(ROOT + "/packaging/live/sbin/adminpanel-freespace").read(), "adminpanel-freespace", "exec"), ns)
H = ns
H["running_kernel"] = lambda: "6.8.0-31-generic"
SIM = """Reading package lists...
Remv linux-image-6.8.0-20-generic [6.8.0-20.20]
Purg linux-headers-6.8.0-20 [6.8.0-20.20]
Remv libfoo1:amd64 [1.0]
Inst something-else (1.2 Ubuntu)
Conf libbar [x]
"""
assert H["parse_simulation"](SIM) == ["linux-image-6.8.0-20-generic", "linux-headers-6.8.0-20", "libfoo1"], H["parse_simulation"](SIM)
for name in ("nginx-common", "adminpanel", "openssh-server", "sudo", "linux-image-6.8.0-31-generic", "linux-modules-6.8.0-31-generic", "python3", "systemd-resolved", "grub-pc"):
    assert H["is_protected"](name), name
for name in ("linux-image-6.8.0-20-generic", "linux-headers-6.8.0-20", "libfoo1", "python3-foo", "unused-tool"):
    assert not H["is_protected"](name), name
calls = []
state = {"sim": SIM, "free": 1000}
class R:
    def __init__(s, out="", code=0, err=""): s.stdout, s.returncode, s.stderr = out, code, err
def fake_run(argv, timeout=60):
    calls.append(argv)
    if argv[:3] == [H["APT_GET"], "-s", "autoremove"]: return R(state["sim"])
    if argv[0] == H["DPKG_QUERY"]: return R("".join("%s %d\n" % (n, 100) for n in argv[3:]))
    if argv[:2] == [H["APT_GET"], "-y"]: state["free"] += 500; return R("done")
    if argv == [H["APT_GET"], "clean"]: state["free"] += 70; return R("")
    if argv[0] == H["LVEXTEND"]: state["free"] += 9000; return R("Logical volume extended")
    if argv[0] == H["FINDMNT"]: return R("/dev/mapper/vg-root\n" if "SOURCE" in argv else "ext4\n")
    if argv[0] == H["LVS"]: return R("  /dev/vg/root|/dev/mapper/vg-root|vg|10485760000|5242880000\n")
    raise AssertionError(argv)
H["run"] = fake_run
H["free_now"] = lambda: state["free"]
out = []
H["print"] = lambda *a, **k: out.append(a[0]) if not k else None
H["os"] = types.SimpleNamespace(**{k: getattr(os, k) for k in dir(os) if not k.startswith("__")})
H["os"].path = os.path
H["os"].path = types.SimpleNamespace(exists=lambda p: True, isdir=lambda p: False, join=os.path.join, basename=os.path.basename, islink=os.path.islink)
# status-like pieces
pk, why = H["removable"]()
assert why is None and [p["name"] for p in pk] == ["linux-image-6.8.0-20-generic", "linux-headers-6.8.0-20", "libfoo1"] and pk[0]["bytes"] == 102400 and not any(p["protected"] for p in pk)
lv = H["root_lv"]()
assert lv["vg"] == "vg" and lv["can_grow"] is True and lv["fstype"] == "ext4" and lv["vg_free_bytes"] == 5242880000, lv
# autoremove runs apt-get -y autoremove --purge when nothing is protected
calls.clear(); out.clear(); H["cmd_autoremove"]()
assert [H["APT_GET"], "-y", "autoremove", "--purge"] in calls
j = json.loads(out[-1]); assert j["freed_bytes"] == 500 and len(j["removed"]) == 3 and "3 unused packages" in j["result"], j
# ...and is refused when the list holds the running kernel
state["sim"] = SIM + "Remv linux-image-6.8.0-31-generic [x]\n"; calls.clear()
try:
    H["cmd_autoremove"](); raise SystemExit("not refused")
except SystemExit as e:
    assert e.code == 1 and not any(c[:2] == [H["APT_GET"], "-y"] for c in calls)
# nothing to remove
state["sim"] = "Reading package lists...\n"; out.clear(); H["cmd_autoremove"](); assert json.loads(out[-1])["result"] == "Nothing to remove."
# apt-clean and grow-root
out.clear(); H["cmd_apt_clean"](); assert json.loads(out[-1])["freed_bytes"] == 70
out.clear(); H["cmd_grow_root"](); assert json.loads(out[-1])["freed_bytes"] == 9000
assert [H["LVEXTEND"], "-r", "-l", "+100%FREE", "/dev/vg/root"] in calls
# too little free space in the volume group: refused
fr = fake_run
H["run"] = lambda argv, timeout=60: R("  /dev/vg/root|/dev/mapper/vg-root|vg|10485760000|1000\n") if argv[0] == H["LVS"] else fr(argv, timeout)
try:
    H["cmd_grow_root"](); raise SystemExit("grew with no room")
except SystemExit as e:
    assert e.code == 1

# ---- the panel side
import freespace, roles
from fastapi import FastAPI
from fastapi.testclient import TestClient
from auth import current_user
logs = []; freespace.audit = lambda *a, **k: logs.append((a[2], k))
app = FastAPI(); app.include_router(freespace.router); app.dependency_overrides[current_user] = lambda: "kofi"
c = TestClient(app); seen = []
def fake_panel_run(*args, timeout=120):
    seen.append(args)
    if args == ("status",): return {"total": 10, "free": 1, "removable": []}
    if args == ("autoremove",): return {"result": "Removed 2 unused packages.", "freed_bytes": 123, "removed": ["a", "b"]}
    if args == ("apt-clean",): return {"result": "Package cache cleaned.", "freed_bytes": 5}
    raise freespace.HTTPException(400, "Refused: nope")
freespace.run = fake_panel_run
assert c.get("/api/freespace").json()["total"] == 10
r = c.post("/api/freespace/autoremove"); assert r.status_code == 200 and r.json()["freed_bytes"] == 123
assert logs[-1][0] == "freespace_autoremove" and logs[-1][1]["ok"] is True and logs[-1][1]["removed"] == 2 and logs[-1][1]["freed"] == 123
r = c.post("/api/freespace/grow-root"); assert r.status_code == 400 and logs[-1][0] == "freespace_grow_root" and logs[-1][1]["ok"] is False
# a second cleanup while one runs is refused
freespace._busy.acquire()
assert c.post("/api/freespace/apt-clean").status_code == 409
freespace._busy.release()
assert c.post("/api/freespace/apt-clean").status_code == 200
# who may use it: everyone may look, only administrators may change, a phone may not change
assert roles.decide("operator", "GET", "/api/freespace") is None and roles.decide("viewer", "GET", "/api/freespace") is None
for role in ("operator", "viewer"):
    assert roles.decide(role, "POST", "/api/freespace/autoremove")
assert roles.decide("admin", "POST", "/api/freespace/autoremove") is None
assert roles.decide("admin", "POST", "/api/freespace/autoremove", phone=True)
print("freespace ok")
