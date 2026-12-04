"""Container log size limits (6.98.0): the cleanup helper's logs, emptylog, setlogs and restartdocker, Recreate carrying a
container's log limits over (a daemon default puts them on every new container, which Recreate used to refuse), the
routes (administrators only, audited, "restart" typed) and the page. Docker is stood in for, with real files."""
import io, json, os, sys, tempfile, contextlib, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
class Refused(Exception):
    def __init__(self, msg, code): super().__init__(msg); self.code = code
def load(path):
    H = {"__name__": "helper"}
    src = open(path).read()
    exec(compile(src.rstrip()[: -len("main()")], path, "exec"), H)
    H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg, code))
    return H
def run(H, f, *a):
    b = io.StringIO()
    try:
        with contextlib.redirect_stdout(b):
            H[f](*a)
        return json.loads(b.getvalue())
    except Refused as e:
        return ("REFUSED", e.code, str(e))

H = load("packaging/live/sbin/adminpanel-dockerclean")
root = os.path.join(d, "docker"); A, B = "a" * 64, "b" * 64
for cid, n in ((A, 5_000_000), (B, 0)):
    os.makedirs(f"{root}/containers/{cid}")
    open(f"{root}/containers/{cid}/{cid}-json.log", "wb").write(b"x" * n)
open(f"{root}/containers/{A}/{A}-json.log.1", "wb").write(b"y" * 1000)
open(f"{root}/containers/{A}/config.v2.json", "w").write("{}")                     # not a log: never touched
os.symlink("/etc/hostname", f"{root}/containers/{A}/{A}-json.log.2")                 # a link is never followed
H["DAEMON"] = os.path.join(d, "etc-docker", "daemon.json")
def inspect(cid, lc, running=True, restart="no", labels=None):
    return {"Id": cid, "Name": "/" + ("chatty" if cid == A else "quiet"), "LogPath": f"{root}/containers/{cid}/{cid}-json.log",
            "HostConfig": {"LogConfig": lc, "RestartPolicy": {"Name": restart}}, "State": {"Running": running}, "Config": {"Labels": labels or {}}}
CS = {A: inspect(A, {"Type": "json-file", "Config": {}}), B: inspect(B, {"Type": "json-file", "Config": {"max-size": "10m", "max-file": "3"}}, restart="always", labels={"com.docker.compose.project": "blog"})}
def fake(*a, timeout=120):
    ok = lambda out: types.SimpleNamespace(returncode=0, stdout=out, stderr="")
    if a[:2] == ("info", "--format") and a[2] == "{{json .}}": return ok(json.dumps({"DockerRootDir": root, "LoggingDriver": "json-file", "LiveRestoreEnabled": False}))
    if a[:2] == ("info", "--format"): return ok(json.dumps(root))
    if a[:2] == ("ps", "-a"): return ok(A + "\n" + B + "\n")
    if a[0] == "inspect" and a[1] == "--format": return ok(json.dumps(CS[a[-1]])) if a[-1] in CS else types.SimpleNamespace(returncode=1, stdout="", stderr="no such")
    if a[0] == "inspect": return ok(json.dumps([CS[x] for x in a[1:]]))
    raise AssertionError(a)
H["docker"] = fake
H["os"] = types.SimpleNamespace(**{k: getattr(os, k) for k in dir(os) if not k.startswith("__")})
H["os"].path = types.SimpleNamespace(**{k: getattr(os.path, k) for k in dir(os.path) if not k.startswith("__")})
H["os"].path.exists = lambda p: True if p == H["DOCKER"] else os.path.exists(p)
L = run(H, "cmd_logs")
check(L["total"] == 5_001_000 and L["containers"][0]["name"] == "chatty" and L["containers"][0]["files"] == 2 and L["containers"][0]["max_size"] == "", f"logs {L}")
check(L["containers"][1]["max_size"] == "10m" and L["containers"][1]["project"] == "blog" and L["default"]["max_size"] == "" and L["live_restore"] is False, "limits and default")
out = run(H, "cmd_emptylog", A)
check(out == {"freed": 5_001_000} and os.path.getsize(f"{root}/containers/{A}/{A}-json.log") == 0 and os.path.getsize(f"{root}/containers/{A}/{A}-json.log.1") == 0, f"emptied {out}")
check(open(f"{root}/containers/{A}/config.v2.json").read() == "{}" and open("/etc/hostname").read(), "nothing else touched, links not followed")
check(run(H, "cmd_emptylog", "../x")[0] == "REFUSED", "not an id")
CS[A]["HostConfig"]["LogConfig"]["Type"] = "journald"
check("journald" in run(H, "cmd_emptylog", A)[2], "another driver"); CS[A]["HostConfig"]["LogConfig"]["Type"] = "json-file"
CS[A]["LogPath"] = "/etc/passwd"
check("not where Docker keeps logs" in run(H, "cmd_emptylog", A)[2], "a log path elsewhere is refused"); CS[A]["LogPath"] = f"{root}/containers/{A}/{A}-json.log"
# the default for new containers, keeping what else daemon.json says
H["shutil"] = types.SimpleNamespace(which=lambda *a, **k: None)
os.makedirs(os.path.dirname(H["DAEMON"])); open(H["DAEMON"], "w").write('{"data-root": "/srv/docker", "log-opts": {"compress": "true"}}')
check(run(H, "cmd_setlogs", "20m", "5") == {"max_size": "20m", "max_file": "5"}, "set")
dj = json.load(open(H["DAEMON"]))
check(dj == {"data-root": "/srv/docker", "log-opts": {"compress": "true", "max-size": "20m", "max-file": "5"}} and os.path.exists(H["DAEMON"] + ".adminpanel-bak"), f"kept the rest {dj}")
run(H, "cmd_setlogs", "-", "3")
check(json.load(open(H["DAEMON"])) == {"data-root": "/srv/docker", "log-opts": {"compress": "true"}}, "removed")
for a in (("10x", "3"), ("10m", "0"), ("10m", "101"), ("", "3")):
    check(run(H, "cmd_setlogs", *a)[0] == "REFUSED", f"refused {a}")
open(H["DAEMON"], "w").write('{"log-driver": "journald"}')
check("journald" in run(H, "cmd_setlogs", "10m", "3")[2], "another driver")
open(H["DAEMON"], "w").write("{bad")
check("not valid JSON" in run(H, "cmd_setlogs", "10m", "3")[2] and open(H["DAEMON"]).read() == "{bad", "broken file left alone")
os.unlink(H["DAEMON"])
check(run(H, "cmd_setlogs", "10m", "3")["max_size"] == "10m" and json.load(open(H["DAEMON"])) == {"log-opts": {"max-size": "10m", "max-file": "3"}}, "no file yet")
# dockerd --validate refusing puts nothing in place
fakebin = os.path.join(d, "dockerd"); open(fakebin, "w").write("#!/bin/sh\necho 'invalid log-opts' >&2\nexit 1\n"); os.chmod(fakebin, 0o755)
H["shutil"] = types.SimpleNamespace(which=lambda *a, **k: fakebin)
before = open(H["DAEMON"]).read()
r = run(H, "cmd_setlogs", "50m", "2")
check(r[0] == "REFUSED" and "invalid log-opts" in r[2] and open(H["DAEMON"]).read() == before and not os.path.exists(H["DAEMON"] + ".adminpanel-new"), f"validate {r}")

# Recreate carries a container's log limits over, and still refuses other log options
D = load("packaging/live/sbin/adminpanel-docker")
def c_with(lc):
    return {"Name": "/web", "Config": {"Image": "nginx", "Labels": {}, "Env": [], "Cmd": []}, "HostConfig": {"LogConfig": lc, "RestartPolicy": {"Name": "no"}}, "NetworkSettings": {"Networks": {}}}
spec, _, probs = D["spec_from"](c_with({"Type": "json-file", "Config": {"max-size": "10m", "max-file": "3"}}), {"Config": {}})
check(not probs and spec["log_opts"] == {"max-size": "10m", "max-file": "3"}, f"carried over {spec} {probs}")
_, _, probs = D["spec_from"](c_with({"Type": "json-file", "Config": {"mode": "non-blocking"}}), {"Config": {}})
check(probs == ["log options"], f"other options still refused {probs}")
_, _, probs = D["spec_from"](c_with({"Type": "syslog", "Config": {"max-size": "10m"}}), {"Config": {}})
check(probs == ["log options"], "another driver's options refused")
D["image_ok"] = lambda ref: None
args = D["build_run"]({"image": "nginx", "by": "kofi", "log_opts": {"max-size": "10m", "max-file": "3"}})
check(args[args.index("--log-opt"):args.index("--log-opt") + 4] == ["--log-opt", "max-file=3", "--log-opt", "max-size=10m"], f"run args {args}")
for bad in ({"max-size": "10m; rm"}, {"mode": "x"}, "10m"):
    try:
        D["build_run"]({"image": "nginx", "by": "kofi", "log_opts": bad}); check(False, f"accepted {bad}")
    except Refused:
        pass

# the routes
import dockerclean as DC, roles
logs = []
DC.audit = lambda *a, **k: logs.append((a[2], k))
calls = []
def frun(*a, timeout=120):
    calls.append(a)
    if a[0] == "logs": return {"containers": [{"id": A, "name": "chatty"}], "total": 5}
    if a[0] == "emptylog": return {"freed": 5_001_000}
    if a[0] == "setlogs": return {"max_size": "" if a[1] == "-" else a[1], "max_file": a[2]}
    if a[0] == "restartdocker": return {"ok": True}
DC._helper = frun
from fastapi import FastAPI
from fastapi.testclient import TestClient
from auth import current_user
app = FastAPI(); app.include_router(DC.router); app.dependency_overrides[current_user] = lambda: "boss"
c = TestClient(app)
check(c.get("/api/docker/cleanup/logs").json()["total"] == 5, "logs route")
check(c.post("/api/docker/cleanup/logs/empty", json={"id": A}).json()["freed"] == 5_001_000 and logs[-1] == ("docker_log_empty", {"target": "chatty", "ok": True, "freed": 5_001_000}), "empty, audited")
check(c.post("/api/docker/cleanup/logs/empty", json={"id": B}).status_code == 404 and c.post("/api/docker/cleanup/logs/empty", json={"id": "../x"}).status_code == 422, "unknown, not an id")
c.post("/api/docker/cleanup/logs/default", json={"max_size": "20m", "max_file": 5})
check(calls[-1] == ("setlogs", "20m", "5") and logs[-1][0] == "docker_log_default", "default")
c.post("/api/docker/cleanup/logs/default", json={"max_size": "", "max_file": 3})
check(calls[-1] == ("setlogs", "-", "3"), "no limit")
check(c.post("/api/docker/cleanup/logs/default", json={"max_size": "1t"}).status_code == 422, "bad size")
check(c.post("/api/docker/cleanup/logs/restart-docker", json={"confirm": "yes"}).status_code == 400, "restart typed")
check(c.post("/api/docker/cleanup/logs/restart-docker", json={"confirm": "Restart"}).json() == {"ok": True} and logs[-1] == ("docker_restart", {"ok": True}), "restart, audited")
for role in ("operator", "viewer"):
    check(roles.decide(role, "POST", "/api/docker/cleanup/logs/default") is not None, role + " refused")
check(roles.decide("admin", "POST", "/api/docker/cleanup/logs/restart-docker", phone=True) is not None, "never from a phone")
s = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-dockerclean").read()
check(all(x in s for x in ("dockerclean logs,", "emptylog *", "setlogs *", "dockerclean restartdocker,")), "sudo rules")
h, js = open("static/dockerclean.html").read(), open("static/page/dockerclean.js").read()
check('id="logsec"' in h and '"/api/docker/cleanup/logs/restart-docker"' in js and "live_restore" in js, "the page")
print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
