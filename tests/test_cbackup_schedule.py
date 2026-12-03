"""Scheduled container and stack backups (6.94.0): when a run is due, each chosen one in turn (waiting while another
backup holds the lock), the history, an alert for a failure until the next backup works, the settings route
(administrators only, never from a phone), and the Backups page."""
import os, sys, tempfile, time, json, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cbackups as CB, roles
fails = []
def check(ok, what):
    if not ok:
        fails.append(what); print("FAIL:", what)

# due: on, something chosen, one of its days, past its time, not run yet today
lt = time.localtime(); now = time.time(); wd = lt.tm_wday; hm = time.strftime("%H:%M", lt)
base = dict(CB.DEFAULTS, enabled=True, time="00:00", containers=["wiki"])
check(CB.due(now, base, {"last_day": ""}), "due")
check(not CB.due(now, dict(base, enabled=False), {"last_day": ""}), "off")
check(not CB.due(now, dict(base, containers=[]), {"last_day": ""}), "nothing chosen")
check(not CB.due(now, dict(base, days=[(wd + 1) % 7]), {"last_day": ""}), "not one of its days")
check(not CB.due(now, base, {"last_day": CB._today(now)}), "ran today")
if hm < "23:59":
    check(not CB.due(now, dict(base, time="23:59"), {"last_day": ""}), "before its time")

# the run, with the helper stood in for
calls, plan = [], {}
class FakeP:
    def __init__(self, args, **k):
        calls.append(tuple(args[3:])); kind, name = args[4], args[5]
        code, out = plan[name].pop(0) if isinstance(plan[name], list) else plan[name]
        self.stdout = iter(out); self._c = code
    def wait(self, timeout=None): return self._c
CB.subprocess = types.SimpleNamespace(Popen=FakeP, STDOUT=-2, PIPE=-1, DEVNULL=-3)
CB.BUSY_WAIT = 0
logs = []; CB.audit = lambda *a, **k: logs.append((a[2], k))
OK = lambda f: (0, ["Saving /srv/apps/x\n", "RESULT " + json.dumps({"file": f, "size": 1234, "skipped": [], "pruned": 0}) + "\n"])
CB.sched["cfg"] = dict(CB.DEFAULTS, enabled=True, containers=["wiki"], stacks=["blog"], keep=4, stop=False)
plan.update({"wiki": [(3, ["Another container backup or restore is running. Try again when it has finished.\n"]), OK("adminpanel-ctr--container--wiki--20261204-023000.tar.gz")],
             "blog": (1, ["Stopping blog-db-1...\n", "The backup destination is not connected (no such share). Check it on the Backups page.\n"])})
res = CB.run_schedule("system")
check(calls == [("cbackup", "container", "wiki", "0", "system", "4")] * 2 + [("cbackup", "stack", "blog", "0", "system", "4")], f"calls: {calls}")
check([(r["name"], r["ok"]) for r in res] == [("wiki", True), ("blog", False)], f"results {res}")
check(res[0]["file"].endswith("023000.tar.gz") and res[0]["size"] == 1234 and "not connected" in res[1]["why"], "what was saved, and why one failed")
st = CB.schedule_state()
check(st["last_day"] == CB._today() and list(st["failed"]) == ["s:blog"] and len(st["history"]) == 2, f"state {st}")
check([l[0] for l in logs] == ["container_backup", "container_backup"] and logs[0][1]["scheduled"] is True and logs[1][1]["ok"] is False, f"audit {logs}")
al = CB.alerts()
check(len(al) == 1 and al[0]["kind"] == "container-backup" and al[0]["container"] == "blog" and al[0]["severity"] == "warning" and "not connected" in al[0]["detail"], f"alert {al}")
import mobileevents
check(mobileevents.classify(al[0]) == ("container_backup_failed", "container", "blog", "containers", None), "the phone's type")
import alerts as AL
check(any(a["id"] == "cbackup:s:blog" for a in AL.container_backup_alerts({})), "on the Alerts page")
# the next one that works clears it; busy the whole time is a failure that says so
plan.update({"blog": OK("adminpanel-ctr--stack--blog--20261205-023000.tar.gz"), "wiki": (3, ["busy\n"])})
CB.BUSY_TRIES = 3; calls.clear()
res = CB.run_schedule("system")
check(len(calls) == 4 and res[0]["ok"] is False and "the whole time" in res[0]["why"] and res[1]["ok"], f"busy: {res}")
check(list(CB.schedule_state()["failed"]) == ["c:wiki"] and len(CB.schedule_state()["history"]) == 4, "blog cleared, wiki failed")
# one run at a time
CB._srun["on"] = True; check(CB.run_schedule() is None, "one at a time"); CB._srun["on"] = False

# the routes
from fastapi import FastAPI
from fastapi.testclient import TestClient
from auth import current_user
app = FastAPI(); app.include_router(CB.router)
app.dependency_overrides[current_user] = lambda: "boss"
c = TestClient(app)
g = c.get("/api/containers/backups/schedule").json()
check(g["settings"]["keep"] == 4 and g["running"] is False and "c:wiki" in g["failed"], f"get {g}")
body = {"enabled": True, "time": "03:15", "days": [5, 6, 6], "stop": True, "keep": 7, "containers": ["wiki", "jellyfin"], "stacks": []}
r = c.put("/api/containers/backups/schedule", json=body)
check(r.status_code == 200 and r.json()["days"] == [5, 6] and r.json()["containers"] == ["jellyfin", "wiki"], f"save {r.text}")
check(logs[-1][0] == "container_backup_schedule" and logs[-1][1]["keep"] == 7, "audited")
check(list(CB.schedule_state()["failed"]) == ["c:wiki"], "failures of what is still chosen are kept")
c.put("/api/containers/backups/schedule", json=dict(body, containers=["jellyfin"]))
check(CB.schedule_state()["failed"] == {} and CB.alerts() == [], "a failure goes when it is no longer chosen")
for bad in (dict(body, time="25:00"), dict(body, days=[]), dict(body, days=[7]), dict(body, keep=0), dict(body, keep=61), dict(body, stacks=["Bad Name"]), dict(body, containers=["../x"])):
    check(c.put("/api/containers/backups/schedule", json=bad).status_code in (400, 422), f"refused {bad}")
check(CB._keep() == "7", "Back up now keeps the same number")
CB.sched["cfg"] = dict(CB.DEFAULTS)
check(c.post("/api/containers/backups/schedule/run").status_code == 400, "nothing chosen")
CB._srun["on"] = True; CB.sched["cfg"] = dict(CB.DEFAULTS, containers=["wiki"])
check(c.post("/api/containers/backups/schedule/run").status_code == 409, "running already"); CB._srun["on"] = False
for role in ("operator", "viewer"):
    check(roles.decide(role, "GET", "/api/containers/backups/schedule") is not None and roles.decide(role, "PUT", "/api/containers/backups/schedule") is not None, role + " refused")
check(roles.decide("admin", "PUT", "/api/containers/backups/schedule", phone=True) is not None, "never from a phone")
check(roles.decide("admin", "PUT", "/api/containers/backups/schedule") is None, "administrators")

# the page and the packaging
h, j = open("static/backups.html").read(), open("static/page/backups.js").read()
check('id="cbsched"' in h and '"/api/containers/backups/schedule"' in j and '"/api/containers/backups/schedule/run"' in j, "the Backups page")
check("cbackups.start_watcher()" in open("app.py").read(), "the watcher starts with the panel")
check("cbackup *" in open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-backup").read(), "the sudo rule covers KEEP")
print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
