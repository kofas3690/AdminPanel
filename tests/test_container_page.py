"""One container's page (6.77.0): the log with a line count and a start time (for following it), Recreate (the
settings carried over exactly, or the container left alone with the reasons; a failed start puts the old container
back), the routes and roles, the sudo rule and the page."""
import copy, io, contextlib, json, os, sys, tempfile, time, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

src = open("packaging/live/sbin/adminpanel-docker").read()
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-docker", "exec"), H)
class Refused(Exception):
    pass
H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg))
H["make_missing"] = lambda: None       # 6.81.0: a test never makes folders on the machine it runs on (and cannot, without root)
OLD, NEW, CID, NID = "sha256:" + "1" * 64, "sha256:" + "2" * 64, "a" * 64, "b" * 64
IMG = {"Id": OLD, "Config": {"Env": ["PATH=/usr/bin", "LANG=C.UTF-8"], "Cmd": ["/jellyfin/jellyfin"], "User": "", "Labels": {"org.opencontainers.image.version": "10.10"},
                             "Entrypoint": None, "WorkingDir": ""}}
BASE = {"Id": CID, "Name": "/jellyfin", "Image": OLD, "State": {"Running": True},
        "Config": {"Image": "jellyfin/jellyfin:latest", "Env": ["PATH=/usr/bin", "LANG=C.UTF-8", "TZ=Africa/Accra", "JF_URL=http://x"],
                   "Cmd": ["/jellyfin/jellyfin"], "User": "", "Labels": {"org.opencontainers.image.version": "10.10", "adminpanel.created-by": "boss", "adminpanel.icon": "jellyfin"},
                   "Entrypoint": None, "WorkingDir": "", "Tty": False, "OpenStdin": False},
        "HostConfig": {"PortBindings": {"8096/tcp": [{"HostIp": "", "HostPort": "8096"}], "7359/udp": [{"HostIp": "127.0.0.1", "HostPort": "7359"}]},
                       "RestartPolicy": {"Name": "unless-stopped", "MaximumRetryCount": 0}, "NetworkMode": "media", "Memory": 2147483648,
                       "MemorySwap": 4294967296, "NanoCpus": 1500000000, "ShmSize": 67108864, "Privileged": False, "CapAdd": None, "LogConfig": {"Type": "json-file", "Config": {}},
                       "Runtime": "runc", "PidMode": "", "IpcMode": "private"},
        "Mounts": [{"Type": "bind", "Source": "/srv/jellyfin/config", "Destination": "/config", "RW": True},
                   {"Type": "volume", "Name": "jf_cache", "Driver": "local", "Destination": "/cache", "RW": True},
                   {"Type": "bind", "Source": "/srv/media", "Destination": "/media", "RW": False}],
        "NetworkSettings": {"Networks": {"media": {"IPAMConfig": None}}}}

# ---- what is carried over
spec, labels, probs = H["spec_from"](copy.deepcopy(BASE), IMG)
check(probs == [], f"an ordinary container can be recreated: {probs}")
check(spec["image"] == "jellyfin/jellyfin:latest" and spec["name"] == "jellyfin" and spec["restart"] == "unless-stopped" and spec["network"] == "media"
      and spec["memory_mb"] == 2048 and spec["cpus"] == 1.5 and spec["command"] == [] and spec["user"] == "", f"the settings: {spec}")
check(sorted(map(tuple, spec["env"])) == [("JF_URL", "http://x"), ("TZ", "Africa/Accra")], f"only its own variables, not the image's: {spec['env']}")
check(sorted((p["container"], p["host"], p["proto"], p["ip"]) for p in spec["ports"]) == [(7359, 7359, "udp", "127.0.0.1"), (8096, 8096, "tcp", "")], f"ports: {spec['ports']}")
check([(v["source"], v["target"], v["read_only"]) for v in spec["volumes"]] == [("/srv/jellyfin/config", "/config", False), ("jf_cache", "/cache", False), ("/srv/media", "/media", True)], "folders and volumes")
check(labels == [("adminpanel.icon", "jellyfin")], f"its own labels, not the image's, not who made it: {labels}")
H["docker"] = lambda *a, timeout=30: types.SimpleNamespace(returncode=0, stdout="media\nbridge\n", stderr="")
args = H["build_run"](dict(spec, by="boss"), labels)
check("adminpanel.icon=jellyfin" in args and "type=volume,source=jf_cache,target=/cache" in args and "type=bind,source=/srv/media,target=/media,readonly" in args
      and "--memory" in args and "2048m" in args and "127.0.0.1:7359:7359/udp" in args, f"the docker run arguments: {args}")

def problems(change):
    c = copy.deepcopy(BASE)
    for path, v in change.items():
        o = c
        for k in path[:-1]:
            o = o[k]
        o[path[-1]] = v
    return " | ".join(H["spec_from"](c, IMG)[2])
for change, why in (({("HostConfig", "Privileged"): True}, "privileged"), ({("HostConfig", "CapAdd"): ["NET_ADMIN"]}, "capabilities"),
                    ({("HostConfig", "Devices"): [{"PathOnHost": "/etc/passwd"}]}, "a device the panel cannot carry over"), ({("HostConfig", "ExtraHosts"): ["a:1.2.3.4"]}, "extra host names"),
                    ({("HostConfig", "NetworkMode"): "host"}, "network mode host"), ({("HostConfig", "PidMode"): "host"}, "processes"),
                    ({("HostConfig", "PortBindings"): {"80/tcp": [{"HostIp": "", "HostPort": ""}]}}, "random port"),
                    ({("HostConfig", "LogConfig"): {"Type": "json-file", "Config": {"mode": "non-blocking"}}}, "log options"),   # 6.98.0: max-size/max-file are carried over
                    ({("HostConfig", "ShmSize"): (1 << 30) + 5}, "/dev/shm size that is not whole MB"), ({("Config", "Entrypoint"): ["/bin/sh"]}, "entry point"),
                    ({("Config", "Tty"): True}, "terminal"), ({("Config", "Image"): "sha256:" + "1" * 64}, "image id"),
                    ({("Config", "Labels"): {"com.docker.compose.project": "media"}}, "Compose"),
                    ({("Mounts",): [{"Type": "tmpfs", "Destination": "/tmp"}]}, "tmpfs mount"),
                    ({("NetworkSettings", "Networks"): {"media": {"IPAMConfig": {"IPv4Address": "10.0.0.5"}}}}, "fixed address"),
                    ({("NetworkSettings", "Networks"): {"media": {}, "other": {}}}, "more than one network"),
                    ({("HostConfig", "Memory"): 1000}, "whole MB")):
    p = problems(change)
    check(why in p, f"refused ({why}): {p}")

# ---- the recreate itself, with Docker stood in for
calls, STATE = [], {}
def fake(*a, timeout=30):
    calls.append(a)
    ok = lambda out="": types.SimpleNamespace(returncode=0, stdout=out, stderr="")
    if a[:3] == ("ps", "-a", "-q"):
        return ok(CID + "\n")
    if a[0] == "inspect":
        return ok(json.dumps([STATE["c"]]))
    if a[:2] == ("image", "inspect") and a[2] == "--format":
        return ok(STATE["newid"] + "\n")
    if a[:2] == ("image", "inspect"):
        return ok(json.dumps([IMG]))
    if a[:2] == ("network", "ls"):
        return ok("media\nbridge\n")
    if a[0] in ("run", "create"):                  # 7.9.26: a stopped one is made again with create
        return types.SimpleNamespace(returncode=1, stdout="", stderr="Error: port is already allocated\n") if STATE.get("runfail") else ok(NID + "\n")
    return ok()
H["docker"] = fake
H["stream_pull"] = lambda ref: (print("pulled " + ref), 0)[1]
def recreate():
    calls.clear(); o = io.StringIO()
    try:
        with contextlib.redirect_stdout(o):
            H["cmd_recreate"](CID, "admin2")
        return o.getvalue()
    except Refused as e:
        return o.getvalue() + "REFUSED " + str(e)
STATE.update(c=copy.deepcopy(BASE), newid=OLD)
out = recreate()
check("no newer version" in out and '"unchanged": true' in out and not [x for x in calls if x[0] in ("stop", "rename", "run", "rm")], f"no newer image: nothing touched: {out}")
STATE.update(newid=NEW)
out = recreate()
seq = [x[0] for x in calls if x[0] in ("stop", "rename", "run", "rm")]
check(seq == ["stop", "rename", "run", "rm"] and f'"id": "{NID}"' in out, f"stop, set aside, start the new one, remove the old: {seq} {out}")
run_args = next(x for x in calls if x[0] == "run")
check("adminpanel.created-by=boss" in run_args and "jellyfin" in run_args and run_args[-1] == "jellyfin/jellyfin:latest", f"who made it stays: {run_args}")
check(("rm", CID) in calls and not [x for x in calls if x[0] == "rm" and "-v" in x], "the old one is removed without its volumes")
STATE.update(runfail=True)
out = recreate()
seq = [x for x in calls if x[0] in ("stop", "rename", "run", "rm", "start")]
check("port is already allocated" in out and "back as it was" in out and seq[-3:] == [("rm", "-f", "jellyfin"), ("rename", CID, "jellyfin"), ("start", CID)]
      and ("rm", CID) not in calls, f"a failed start puts the old container back: {seq} {out}")
STATE.update(runfail=False, c=dict(copy.deepcopy(BASE), State={"Running": False}))
out = recreate()
seq = [x[0] for x in calls if x[0] in ("stop", "rename", "run", "create", "start", "rm")]
check(seq == ["rename", "create", "rm"], f"a stopped container stays stopped: made with create, never started (7.9.26): {seq}")
STATE.update(c=dict(copy.deepcopy(BASE), HostConfig=dict(BASE["HostConfig"], Privileged=True)))
out = recreate()
check("cannot be recreated" in out and "privileged" in out and "Nothing was changed" in out and not [x for x in calls if x[0] in ("pull", "stop", "run")], f"refused before anything: {out}")
STATE.update(c=copy.deepcopy(BASE))
try:
    H["cmd_recreate"](CID, "bad name"); r = ""
except Refused as e:
    r = str(e)
check("who asked" in r, "who asked must be a plain name")

# ---- the log
calls.clear()
H["cmd_logs"](CID, "1000", "1796032800")
check(("logs", "--timestamps", "--tail", "1000", "--since", "1796032800", CID) in calls, f"lines and since: {calls}")
for a, why in ((("12",), "lines"), (("100", "yesterday"), "since"), (("all", "1" * 13), "since")):
    try:
        H["cmd_logs"](CID, *a); r = ""
    except Refused as e:
        r = str(e)
    check(why in r, f"refused log arguments {a}: {r}")
rule = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker").read()
check("adminpanel-docker recreate *," in rule and "adminpanel-docker logs *," in rule, "the sudo rule")

# ---- routes
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s_, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app
def web(u, p):
    cl = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert cl.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return cl
boss, ops = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234")
import containers, audit as A
fake_sudo = os.path.join(d, "fakesudo")
open(fake_sudo, "w").write('#!/bin/sh\nshift\nshift\necho "$*" >> ' + d + '/sudo.log\ncase "$1" in\n'
                           '  list) echo \'{"installed": true, "running": true, "containers": [{"id": "' + CID + '", "name": "jellyfin", "image": "jellyfin/jellyfin"}]}\' ;;\n'
                           '  logs) echo "2026-12-02T10:00:00.1Z hello" ;;\n'
                           '  recreate) echo "Looking for a newer version..."; echo " abcdef123456: Pull complete"; echo "Done."; echo \'RESULT {"id": "' + NID + '"}\' ;;\n'
                           '  *) echo ok ;;\nesac\n')
os.chmod(fake_sudo, 0o755)
containers.SUDO = fake_sudo
r = ops.get(f"/api/containers/logs?id={CID}&tail=1000&since=1796032800").json()
check(r["log"].startswith("2026-12-02T10:00:00.1Z hello") and abs(r["now"] - time.time()) < 5, f"the log route: {r}")
check(ops.get(f"/api/containers/logs?id={CID}&tail=7").status_code == 400 and ops.get(f"/api/containers/logs?id={CID}&since=-1").status_code == 400, "bad log arguments")
log = open(os.path.join(d, "sudo.log")).read()
check(f"logs {CID} 1000 1796032800" in log, f"the helper is asked: {log}")
check(ops.post("/api/containers/recreate", json={"id": CID}).status_code == 403, "operators cannot recreate")
check(boss.post("/api/containers/recreate", json={"id": "c" * 64}).status_code == 404, "an unknown container")
jid = boss.post("/api/containers/recreate", json={"id": CID}).json()["job"]
for _ in range(50):
    j = boss.get("/api/containers/jobs/" + jid).json()
    if j["status"] != "running":
        break
    time.sleep(0.1)
check(j["status"] == "done" and j["result"] == {"id": NID, "unchanged": False} and j["kind"] == "recreate" and "RESULT" not in "".join(j["lines"]), f"the recreate job: {j}")
check(f"recreate {CID} boss" in open(os.path.join(d, "sudo.log")).read(), "the helper is told who asked")
ev = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "container_recreate"]
check(len(ev) == 1 and ev[0]["target"] == "jellyfin" and ev[0]["ok"] is True, f"audited: {ev}")

js = open("static/page/container.js").read()
html = open("static/container.html").read()
check("innerHTML" not in js and "/api/containers/recreate" in js and "&since=" in js and "/api/containers/stats" in js and "Blob(" in js
      and "DK.logoBox(" in js and "closeConsole" in js, "the page: log, live use, console, recreate, logo")
for e in ("head", "tabs", "tab-overview", "tab-log", "tab-stats", "tab-console", "tab-settings", "logbox", "cpuchart", "memchart", "jobsec"):
    check(f'id="{e}"' in html, f"the page has #{e}")
check("/container.html?id=" in open("static/page/containers.js").read(), "the Containers page opens it")
print("\n".join(fails) if fails else "container page ok")
sys.exit(1 if fails else 0)
