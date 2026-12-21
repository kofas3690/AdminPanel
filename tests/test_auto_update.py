"""Automatic updates (6.88.0): the Docker helper's autoupdate (recreate, watch, the old container back when the new one
stops, restarts, turns unhealthy or never passes its health check), the stacks helper's autoupdate (pull, up, watch,
previous images tagged back and up again), and the panel: what a run updates or skips, held rollbacks (not tried again
until another version), their alerts and phone events, the time of day, the routes (administrators) and the page."""
import copy, io, contextlib, json, os, sys, tempfile, time, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

class Refused(Exception):
    def __init__(self, msg, code): super().__init__(msg); self.code = code
clock = {"t": 1_800_000_000.0}
fake_time = types.SimpleNamespace(time=lambda: clock["t"], sleep=lambda s: None, strftime=time.strftime, localtime=time.localtime)
def advance(s):
    clock["t"] += s

# ---- the Docker helper
src = open("packaging/live/sbin/adminpanel-docker").read()
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-docker", "exec"), H)
H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg, code))
H["make_missing"] = lambda: None
H["time"] = fake_time
H["SLEEP"] = advance
OLD, NEW, CID, NID = "sha256:" + "1" * 64, "sha256:" + "2" * 64, "a" * 64, "b" * 64
IMG = {"Id": OLD, "Config": {"Env": ["PATH=/usr/bin"], "Cmd": ["/app"], "User": "", "Labels": {}, "Entrypoint": None, "WorkingDir": ""}}
C = {"Id": CID, "Name": "/web", "Image": OLD, "State": {"Running": True},
     "Config": {"Image": "nginx:latest", "Env": ["PATH=/usr/bin"], "Cmd": ["/app"], "User": "", "Labels": {}, "Entrypoint": None, "WorkingDir": "", "Tty": False, "OpenStdin": False},
     "HostConfig": {"PortBindings": {"80/tcp": [{"HostIp": "", "HostPort": "8080"}]}, "RestartPolicy": {"Name": "unless-stopped", "MaximumRetryCount": 0},
                    "NetworkMode": "bridge", "Memory": 0, "NanoCpus": 0, "ShmSize": 67108864, "Privileged": False, "CapAdd": None, "LogConfig": {"Type": "json-file", "Config": {}},
                    "Runtime": "runc", "PidMode": "", "IpcMode": "private"},
     "Mounts": [], "NetworkSettings": {"Networks": {"bridge": {}}}}
calls, states = [], []
def fake(*a, timeout=30):
    calls.append(a)
    ok = lambda out="": types.SimpleNamespace(returncode=0, stdout=out, stderr="")
    if a[:3] == ("ps", "-a", "-q"):
        return ok(CID + "\n")
    if a[0] == "inspect" and "--format" in a:
        st = states.pop(0) if len(states) > 1 else states[0]
        return ok(json.dumps(st[0]) + "|" + str(st[1]) + "\n")
    if a[0] == "inspect":
        return ok(json.dumps([C]))
    if a[:2] == ("image", "inspect") and a[2] == "--format":
        return ok(NEW + "\n")
    if a[:2] == ("image", "inspect"):
        return ok(json.dumps([IMG]))
    if a[:2] == ("network", "ls"):
        return ok("bridge\n")
    if a[0] == "run":
        return ok(NID + "\n")
    return ok()
H["docker"] = fake
H["stream_pull"] = lambda ref: 0
def run(seq):
    calls.clear(); states[:] = seq; o = io.StringIO()
    try:
        with contextlib.redirect_stdout(o):
            H["cmd_recreate"](CID, "system", 60)
        return o.getvalue(), 0
    except Refused as e:
        return o.getvalue() + str(e), e.code
UP = ({"Running": True, "Restarting": False, "ExitCode": 0}, 0)
out, code = run([UP])
check(code == 0 and "stayed up" in out and ("rm", CID) in calls and ("rename", CID, "web") not in calls, f"stays up: kept, old one removed: {code} {out}")
out, code = run([UP, UP, ({"Running": False, "Restarting": False, "ExitCode": 1}, 0)])
check(code == 4 and "ROLLED BACK: the new container stopped (exit code 1)" in out and ("rm", "-f", "web") in calls and ("rename", CID, "web") in calls
      and ("start", CID) in calls and ("rm", CID) not in calls, f"stops: the old one is back: {out}")
out, code = run([UP, ({"Running": True, "Restarting": True, "ExitCode": 137}, 1)])
check(code == 4 and "restarted" in out, f"restarts: rolled back: {out}")
out, code = run([({"Running": True, "Health": {"Status": "unhealthy"}}, 0)])
check(code == 4 and "health check failed" in out, "unhealthy: rolled back")
out, code = run([({"Running": True, "Health": {"Status": "starting"}}, 0)])
check(code == 4 and "did not pass in time" in out, f"a health check that never passes: rolled back after 3 minutes more: {out}")
out, code = run([({"Running": True, "Health": {"Status": "starting"}}, 0)] * 5 + [({"Running": True, "Health": {"Status": "healthy"}}, 0)])
check(code == 0, f"a health check that passes late is fine: {out}")
check(H["watch"].__doc__ and "/usr/local/sbin/adminpanel-docker autoupdate *," in open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker").read(), "sudo rule")
check('a[0] == "autoupdate"' in src and "30 <= int(a[3]) <= 600" in src and "Only a running container" in src, "the command checks its arguments")

# ---- the stacks helper
src2 = open("packaging/live/sbin/adminpanel-stacks").read()
S = {"__name__": "helper"}
exec(compile(src2.rstrip()[: -len("main()")], "adminpanel-stacks", "exec"), S)
S["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg, code))
S["time"] = fake_time
S["SLEEP"] = advance
base = tempfile.mkdtemp(); S["BASE"] = base
os.makedirs(os.path.join(base, "blog")); open(os.path.join(base, "blog", "compose.yaml"), "w").write("services: {}\n")
S["check_text"] = lambda name, text: ([], {})
proj = {"before": {}, "after": {}, "phase": "before", "health": []}
def ps(name):
    if proj["phase"] == "before":
        return copy.deepcopy(proj["before"])
    cur = copy.deepcopy(proj["after"])
    if proj["health"]:
        h = proj["health"].pop(0) if len(proj["health"]) > 1 else proj["health"][0]
        for c in cur.values():
            if c["service"] == "app":
                c.update(h)
    return cur
S["project_state"] = ps
streamed = []
def stream(args):
    streamed.append(args[-3:] if "up" in args else args[-1:])
    if "up" in args:
        proj["phase"] = "after"
    return 0
S["stream"] = stream
tagged = []
S["docker"] = lambda *a, timeout=60, stdin=None: (tagged.append(a), types.SimpleNamespace(returncode=0, stdout="", stderr=""))[1]
def svc(service, image, ref, **kw):
    c = {"service": service, "ref": ref, "image": image, "running": True, "restarting": False, "restarts": 0, "health": "", "exit": 0}
    c.update(kw); return c
OLDA, NEWA, DB = "sha256:" + "3" * 64, "sha256:" + "4" * 64, "sha256:" + "5" * 64
def stack_run(health):
    proj.update(before={"x1": svc("app", OLDA, "wordpress:latest"), "x2": svc("db", DB, "mariadb:11")},
                after={"y1": svc("app", NEWA, "wordpress:latest"), "x2": svc("db", DB, "mariadb:11")}, phase="before", health=health)
    streamed.clear(); tagged.clear(); o = io.StringIO()
    try:
        with contextlib.redirect_stdout(o):
            S["cmd_autoupdate"]("blog", 60)
        return o.getvalue(), 0
    except Refused as e:
        return o.getvalue() + str(e), e.code
out, code = stack_run([])
check(code == 0 and "Updated app" in out and "stayed up" in out and not tagged, f"a stack that stays up: {out}")
out, code = stack_run([{}, {"running": False, "exit": 1}])
check(code == 4 and "ROLLED BACK: app stopped" in out and ("tag", OLDA, "wordpress:latest") in tagged and len([s for s in streamed if "up" in s]) == 2
      and not any(t[1] == DB for t in tagged), f"a stack that breaks: its changed image is tagged back, up again: {out} {tagged}")
proj["after"] = None
proj.update(before={"x1": svc("app", OLDA, "w:1")}, after={"x1": svc("app", OLDA, "w:1")}, phase="before", health=[])
o = io.StringIO()
with contextlib.redirect_stdout(o):
    S["cmd_autoupdate"]("blog", 60)
check("No newer images" in o.getvalue(), "nothing newer: nothing changed")
proj.update(before={"x1": svc("app", OLDA, "w:1", running=False)}, phase="before")
try:
    S["cmd_autoupdate"]("blog", 60); check(False, "a stopped stack is not updated")
except Refused as e:
    check(e.code == 3 and "running" in str(e), "a stopped stack is not updated")
check("/usr/local/sbin/adminpanel-stacks autoupdate *," in open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-stacks").read(), "stacks sudo rule")

# ---- the panel
import autoupdate as AU
cfg = {**AU.DEFAULTS, "enabled": True, "containers": ["web", "db-1", "gone", "off"], "stacks": ["blog", "quiet"]}
listing = [{"name": "web", "id": CID, "state": "running", "project": ""}, {"name": "db-1", "id": NID, "state": "running", "project": "blog"},
           {"name": "off", "id": "c" * 64, "state": "exited", "project": ""}, {"name": "blog-app-1", "id": "d" * 64, "state": "running", "project": "blog"}]
results = {"containers": {"web": {"status": "update", "remote": "sha256:r1"}, "blog-app-1": {"status": "update", "remote": "sha256:r2", "project": "blog"},
                          "db-1": {"status": "current", "project": "blog"}, "quiet-x-1": {"status": "current", "project": "quiet"}}}
todo, skipped = AU.plan(cfg, results, listing, AU.state())
check([t[:2] for t in todo] == [("container", "web"), ("stack", "blog")], f"what is updated: {todo}")
sk = dict(skipped)
check("belongs to a Compose project" in sk["db-1"] and "gone" in sk["gone"] and "not running" in sk["off"] and "quiet" not in sk, f"what is skipped: {skipped}")
held = {**AU.state(), "held": {"c:web": {"remote": ["sha256:r1"]}}}
todo, skipped = AU.plan(cfg, results, listing, held)
check([t[1] for t in todo] == ["blog"] and "held" in dict(skipped)["web"], "a held update is not tried again for the same version")
results["containers"]["web"]["remote"] = "sha256:r9"
check([t[1] for t in AU.plan(cfg, results, listing, held)[0]] == ["web", "blog"], "a newer version still: tried again")

# a run, with the helpers and the registry check stood in for
import imageupdates, containers, mobileevents, audit as auditmod
imageupdates.run_check = lambda who="system": True
imageupdates.results = lambda: results
forgot = []
imageupdates.forget = lambda names=(), project=None: forgot.append((tuple(names), project))
class R:
    def __init__(self, o): self.stdout = o
containers.run = lambda *a, timeout=100: R(json.dumps({"running": True, "containers": listing}))
events = []
mobileevents.emit = lambda *a, **k: events.append(a)
answers = {}
ran = []
def helper(cmd, *args, timeout=1800):
    ran.append((cmd.rsplit("/", 1)[-1], args))
    return answers.get(args[1] if args[0] == "autoupdate" else args[0], (0, ["The new container stayed up."]))
AU._helper = helper
AU.store["cfg"] = cfg
answers["web"] = (0, ["Watching...", "The new container stayed up."])
answers["blog"] = (4, ["Looking for newer images...", "ROLLED BACK: app stopped (exit code 1)", "The update was rolled back"])
done = AU.run_once("boss", "1.2.3.4")
check(("adminpanel-docker", ("autoupdate", CID, "boss", "90")) in ran and ("adminpanel-stacks", ("autoupdate", "blog", "90")) in ran, f"the helpers: {ran}")
r = {x["name"]: x for x in done}
check(r["web"]["ok"] and not r["blog"]["ok"] and r["blog"]["rolled_back"] and r["blog"]["why"] == "app stopped (exit code 1)", f"results: {done}")
st = AU.state()
check(list(st["held"]) == ["s:blog"] and st["held"]["s:blog"]["remote"] == ["sha256:r2"] and st["last_day"] == AU._today(), f"held: {st['held']}")
check(((("web",), None) in forgot) and not any(p == "blog" for _, p in forgot), "the update tags go for what was updated")
ev = [e for e in events if e[0] == "container_auto_updated"]   # 7.9.58: a maintenance_started comes with the run too
check(ev and ev[0][6] == "containers", f"phone event: {events}")
al = AU.alerts()
check(len(al) == 1 and al[0]["id"] == "auto-update:s:blog" and al[0]["kind"] == "auto-update" and "rolled back" in al[0]["title"], f"alert: {al}")
check(mobileevents.classify(al[0]) == ("container_update_rolled_back", "container", "blog", "containers", None), "phone: rolled back")
import alerts
check(any(a["id"] == "auto-update:s:blog" for a in alerts.scan()[1]), "on the Alerts page")
check(len(st["history"]) >= 2 and any(h["kind"] == "skip" for h in st["history"]), "kept for the page")

# the time of day
cfg2 = {**cfg, "time": "04:00"}
day = time.mktime((2026, 12, 3, 3, 59, 0, 0, 0, -1))
check(not AU.due(day, cfg2, {"last_day": ""}) and AU.due(day + 120, cfg2, {"last_day": ""}), "due after the time")
check(not AU.due(day + 120, cfg2, {"last_day": "2026-12-03"}), "once a day")
check(not AU.due(day + 120, {**cfg2, "enabled": False}, {"last_day": ""}) and not AU.due(day + 120, {**cfg2, "containers": [], "stacks": []}, {"last_day": ""}), "off or empty: never")

# the routes
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert web.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
op = TestClient(app, base_url="https://testserver", client=("203.0.113.8", 4444))
assert op.post("/api/login", json={"username": "op", "password": "Op!pass12345", "code": "123456"}).status_code == 200
j = op.get("/api/containers/autoupdate").json()
check(j["settings"]["containers"] and "s:blog" in j["held"], "anyone signed in may look")
good = {"enabled": True, "time": "05:30", "wait": 120, "containers": ["web", "web"], "stacks": ["blog"]}
check(op.put("/api/containers/autoupdate/settings", json=good).status_code == 403 and op.post("/api/containers/autoupdate/run").status_code == 403
      and op.post("/api/containers/autoupdate/release", json={"key": "s:blog"}).status_code == 403, "operators may not change anything")
r = web.put("/api/containers/autoupdate/settings", json=good)
check(r.status_code == 200 and r.json()["containers"] == ["web"] and AU.settings()["wait"] == 120, f"saved: {r.text}")
for bad in ({**good, "time": "25:00"}, {**good, "wait": 5}, {**good, "stacks": ["Bad Name"]}):
    check(web.put("/api/containers/autoupdate/settings", json=bad).status_code in (400, 422), f"refused: {bad}")
r = web.post("/api/containers/autoupdate/release", json={"key": "s:blog"})
check(r.status_code == 200 and AU.state()["held"] == {} and web.post("/api/containers/autoupdate/release", json={"key": "s:blog"}).status_code == 404, "Try again")
AU._run["on"] = True
check(web.post("/api/containers/autoupdate/run").status_code == 409, "one run at a time")
AU._run["on"] = False
AU.run_once = lambda who="system", ip="-": None
check(web.post("/api/containers/autoupdate/run").status_code == 200, "Run now")
import glob
check(any("container_auto_update_settings" in open(p, errors="replace").read() for p in glob.glob(d + "/**", recursive=True) if os.path.isfile(p)), "audited")

# the page and the package
html, js = open("static/containers.html").read(), open("static/page/containers.js").read()
check('id="auform"' in html and 'id="autime"' in html and 'id="auwait"' in html and 'id="auheld"' in html, "the form")
check('"/api/containers/autoupdate/settings"' in js and '"/api/containers/autoupdate/run"' in js and '"/api/containers/autoupdate/release"' in js and "if (isAdmin) loadAuto();" in js, "the page uses the routes")
check("autoupdate" in open("packaging/build.sh").read() and "autoupdate.start_watcher()" in open("app.py").read(), "packaged and started")

print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
