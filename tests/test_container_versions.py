"""7.9.107: newer versions of a container's image (Docker Hub and LinuxServer.io) and Change version: which tags are
versions and on which track (shape and ending: -alpine stays -alpine, no -rc for a plain version, LinuxServer.io's -ls
builds), fix / minor / major, only tags for this processor; the Docker helper's `version ID BY TAG` (only the tag
changes, watched, put back when it stops; refused for a pinned build or a service); the routes (administrators, a
stack's container refused) and the phone (contract section 57). Docker Hub and the helper are stood in for. Records a
fixture for the app (container_versions_79107)."""
import contextlib, io, json, os, sys, tempfile, time, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import containerversions as V
check(V.version("1.29.3") == (("", 3, ""), (1, 29, 3, 0)), "1.29.3")
check(V.version("1.29.3-alpine") == (("", 3, "-alpine"), (1, 29, 3, 0)), "an ending")
check(V.version("v2.1") == (("v", 2, ""), (2, 1, 0)), "a v and two numbers")
check(V.version("10.10.3-ls45") == (("", 3, ""), (10, 10, 3, 45)), "LinuxServer.io's build number counts last")
check(V.version("4.0.1-ubuntu-ls12") == (("", 3, "-ubuntu"), (4, 0, 1, 12)), "an ending and a build number")
for t in ("latest", "stable", "alpine", "", "1.2.3.4.5", "x1.2"):
    check(V.version(t) is None, f"not a version: {t!r}")
T = [("2.0.1", True, "2026-12-20"), ("2.0.1-alpine", True, ""), ("1.30.0", True, "2026-12-01"), ("1.29.5-rc1", True, ""), ("1.29.4", True, "2026-11-20"),
     ("1.29.4-alpine", True, ""), ("1.29.10", False, ""), ("1.29.3", True, ""), ("1.28.9", True, ""), ("latest", True, ""), ("1.31", True, ""), ("3.0.0", False, "")]
n = V.newer("1.29.3", T)
check(n["fix"] == {"tag": "1.29.4", "updated": "2026-11-20"} and n["minor"]["tag"] == "1.30.0" and n["major"]["tag"] == "2.0.1",
      f"fix, minor and major; not -rc, not -alpine, not another shape, not one this server cannot run: {n}")
n = V.newer("1.29.3-alpine", T)
check(n["fix"]["tag"] == "1.29.4-alpine" and n["minor"] is None and n["major"]["tag"] == "2.0.1-alpine", f"-alpine stays -alpine: {n}")
check(V.newer("2.0.1", T) == {"fix": None, "minor": None, "major": None}, "the newest: nothing")
check(V.newer("latest", T) == {"fix": None, "minor": None, "major": None}, "latest has no versions (6.80.0 covers it)")
n = V.newer("1.30", [("1.31", True, ""), ("1.30.1", True, ""), ("2.0", True, "")])
check(n["fix"] is None and n["minor"]["tag"] == "1.31" and n["major"]["tag"] == "2.0", f"two numbers: minor and major: {n}")
n = V.newer("10.10.3-ls45", [("10.10.3-ls46", True, ""), ("10.10.4-ls1", True, ""), ("10.10.3", True, "")])
check(n["fix"]["tag"] == "10.10.4-ls1", f"a newer LinuxServer.io build of the same version is a fix too; the newest wins: {n}")
check(V.hub_repo("nginx:1.29.3") == ("library/nginx", "1.29.3") and V.hub_repo("grafana/grafana:11.2.0") == ("grafana/grafana", "11.2.0"), "Docker Hub")
check(V.hub_repo("lscr.io/linuxserver/jellyfin:10.10.3") == ("linuxserver/jellyfin", "10.10.3"), "LinuxServer.io is read from Docker Hub")
check(V.hub_repo("ghcr.io/x/y:1.0") is None and V.hub_repo("nginx@sha256:" + "a" * 64) is None, "another registry, a pinned build: none")

# ---- the Docker helper: version ID BY TAG
class Refused(Exception):
    def __init__(self, msg, code): super().__init__(msg); self.code = code
src = open("packaging/live/sbin/adminpanel-docker").read()
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-docker", "exec"), H)
H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg, code))
H["make_missing"] = lambda: None
H["SLEEP"] = lambda s: None
clock = {"t": 1_800_000_000.0}
H["time"] = types.SimpleNamespace(time=lambda: clock.__setitem__("t", clock["t"] + 5) or clock["t"], sleep=lambda s: None)
check(H["repo_of"]("nginx:1.29") == "nginx" and H["repo_of"]("localhost:5000/app:1") == "localhost:5000/app" and H["repo_of"]("lscr.io/linuxserver/x:2") == "lscr.io/linuxserver/x"
      and H["repo_of"]("nginx") == "nginx", "the name without its tag (a registry's port stays)")
OLD, NEW, CID, NID = "sha256:" + "1" * 64, "sha256:" + "2" * 64, "a" * 64, "b" * 64
IMG = {"Id": OLD, "Config": {"Env": ["PATH=/usr/bin"], "Cmd": ["/app"], "User": "", "Labels": {}, "Entrypoint": None, "WorkingDir": ""}}
def container(image):
    return {"Id": CID, "Name": "/web", "Image": OLD, "State": {"Running": True},
            "Config": {"Image": image, "Env": ["PATH=/usr/bin"], "Cmd": ["/app"], "User": "", "Labels": {}, "Entrypoint": None, "WorkingDir": "", "Tty": False, "OpenStdin": False},
            "HostConfig": {"PortBindings": {"80/tcp": [{"HostIp": "", "HostPort": "8080"}]}, "RestartPolicy": {"Name": "unless-stopped", "MaximumRetryCount": 0},
                           "NetworkMode": "bridge", "Memory": 0, "NanoCpus": 0, "ShmSize": 67108864, "Privileged": False, "CapAdd": None,
                           "LogConfig": {"Type": "json-file", "Config": {}}, "Runtime": "runc", "PidMode": "", "IpcMode": "private"},
            "Mounts": [], "NetworkSettings": {"Networks": {"bridge": {}}}}
C = {"c": container("nginx:1.29.3")}
calls, pulled, states = [], [], []
def fake(*a, timeout=30):
    calls.append(a)
    ok = lambda out="": types.SimpleNamespace(returncode=0, stdout=out, stderr="")
    if a[:3] == ("ps", "-a", "-q"):
        return ok(CID + "\n")
    if a[0] == "inspect" and "--format" in a:
        st = states.pop(0) if len(states) > 1 else states[0]
        return ok(json.dumps(st[0]) + "|" + str(st[1]) + "\n")
    if a[0] == "inspect":
        return ok(json.dumps([C["c"]]))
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
H["stream_pull"] = lambda ref: pulled.append(ref) or 0
H["svc_for"] = lambda cid: None
UP = ({"Running": True, "Restarting": False, "ExitCode": 0}, 0)
def run(tag, seq=(UP,)):
    calls.clear(); pulled.clear(); states[:] = list(seq); o = io.StringIO()
    try:
        with contextlib.redirect_stdout(o):
            H["cmd_version"](CID, "boss", tag)
        return o.getvalue(), 0
    except Refused as e:
        return o.getvalue() + str(e), e.code
out, code = run("1.29.4")
runs = [c for c in calls if c[0] == "run"]
check(code == 0 and pulled == ["nginx:1.29.4"] and runs and "nginx:1.29.4" in runs[0], f"changed to 1.29.4: only the tag: {code} {pulled} {out[-200:]}")
check("8080:80" in " ".join(runs[0]) and "unless-stopped" in " ".join(runs[0]), "with the same settings")
check("stayed up" in out and ("rm", CID) in calls, "watched, then the old one removed")
out, code = run("1.30.0", [UP, UP, ({"Running": False, "Restarting": False, "ExitCode": 1}, 0)])
check(code == 4 and "rolled back" in out and ("rename", CID, "web") in calls and ("start", CID) in calls, f"stops: the old one is back: {out[-200:]}")
out, code = run("1.29.3")
check(code == 3 and "that version already" in out and not pulled, f"the same version: refused, nothing done: {out[-120:]}")
for bad in ("-x", "a b", "../1", "x" * 129, ""):
    out, code = run(bad)
    check(code == 3 and not pulled, f"not a tag: {bad!r}")
C["c"] = container("lscr.io/linuxserver/jellyfin:10.10.3")
out, code = run("10.10.4")
check(code == 0 and pulled == ["lscr.io/linuxserver/jellyfin:10.10.4"], f"another registry keeps its name: {pulled}")
C["c"] = container("nginx@sha256:" + "c" * 64)
out, code = run("1.29.4")
check(code == 3 and "pinned" in out and not pulled, "a pinned build: refused")
C["c"] = container("nginx:1.29.3")
H["svc_for"] = lambda cid: "ap-web.service"
out, code = run("1.29.4")
check(code == 3 and "system service" in out and not pulled, "a container service: refused")
H["svc_for"] = lambda cid: None
check('a[0] == "version"' in src and "/usr/local/sbin/adminpanel-docker version *," in open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker").read(),
      "the command and its sudo rule")

# ---- the panel
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
import auth, containers, dockerhub, paneladmin, mobile
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "viv": {"hash": ph.hash("Viv!pass1234"), "totp": "x", "role": "viewer"},
                 "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
paneladmin.check_totp = auth.check_totp
dockerhub.here_arch = lambda: "amd64"
W, G, J = "c" * 64, "d" * 64, "e" * 64
ROWS = [{"id": W, "name": "web", "image": "nginx:1.29.3", "state": "running", "project": ""},
        {"id": G, "name": "jellyfin", "image": "lscr.io/linuxserver/jellyfin:10.10.3", "state": "running", "project": ""},
        {"id": J, "name": "db", "image": "postgres:16.4", "state": "running", "project": "blog"},
        {"id": "f" * 64, "name": "app", "image": "ghcr.io/me/app:1.0", "state": "running", "project": ""},
        {"id": "0" * 64, "name": "cache", "image": "redis:latest", "state": "running", "project": ""}]
containers.listing = lambda user=None: {"containers": ROWS, "running": True}
fetched = []
def tags(path):
    fetched.append(path)
    if "/linuxserver/jellyfin/" in path:
        return {"next": None, "results": [{"name": "10.10.4", "last_updated": "2026-12-01", "images": [{"architecture": "amd64", "os": "linux"}]},
                                          {"name": "10.10.3", "images": [{"architecture": "amd64"}]}]}
    if "/library/postgres/" in path:
        return {"next": None, "results": [{"name": "17.2", "images": []}, {"name": "16.6", "images": []}]}
    return {"next": None, "results": [{"name": n, "last_updated": u, "images": [{"architecture": "amd64" if h else "arm64", "os": "linux"}]} for n, h, u in T]}
dockerhub.fetch = tags
started = []
containers._recreate_worker = lambda j, cid, name, ip, verb="recreate", tag=None: (started.append((cid, name, verb, tag)), containers._finish(j, True, "", {"id": NID}))
from app import app
def login(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    check(c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200, f"{u} signed in")
    return c
boss, viv, op = login("boss", "Boss!pass123"), login("viv", "Viv!pass1234"), login("op", "Op!pass12345")
for who, c in (("a viewer", viv), ("an operator", op)):
    check(c.get("/api/containers/versions").status_code == 403, f"{who} cannot look for versions (it asks Docker Hub)")
    check(c.post("/api/containers/version", json={"id": W, "tag": "1.29.4"}).status_code == 403, f"{who} cannot change one")
check(fetched == [] and started == [], "nothing was asked or done for them")
r = boss.get("/api/containers/versions")
j = r.json()
names = [x["name"] for x in j["containers"]]
check(r.status_code == 200 and names[:2] == ["db", "jellyfin"] or names[:3] == ["db", "jellyfin", "web"], f"the ones with newer versions first: {names}")
check(set(names) == {"web", "jellyfin", "db"}, f"only Docker Hub and LinuxServer.io images with a version tag (not ghcr.io, not latest): {names}")
w = next(x for x in j["containers"] if x["name"] == "web")
check(w["fix"]["tag"] == "1.29.4" and w["minor"]["tag"] == "1.30.0" and w["major"]["tag"] == "2.0.1" and w["newer"] and w["repo"] == "library/nginx", f"web: {w}")
check(next(x for x in j["containers"] if x["name"] == "jellyfin")["fix"]["tag"] == "10.10.4", "LinuxServer.io's Jellyfin")
check(next(x for x in j["containers"] if x["name"] == "db")["stack"] == "blog", "a stack's container says so")
n = len(fetched)
boss.get("/api/containers/versions")
check(len(fetched) == n, "kept six hours")
boss.get("/api/containers/versions?refresh=true")
check(len(fetched) > n, "Check now asks again")
r = boss.post("/api/containers/version", json={"id": W, "tag": "1.29.4"})
check(r.status_code == 200 and started[-1] == (W, "web", "version", "1.29.4"), f"Change version: a job, the helper's version: {r.status_code} {started[-1:]}")
jb = boss.get(f"/api/containers/jobs/{r.json()['job']}").json()
check(jb["status"] == "done" and "Change web to 1.29.4" in jb["title"], f"followed as a job: {jb.get('title')}")
for body, code, why in (({"id": J, "tag": "17.2"}, 409, "a stack's container"), ({"id": W, "tag": "1.29.4-alpine"}, 400, "another track"),
                        ({"id": W, "tag": "1.29.3"}, 400, "the same version"), ({"id": "f" * 64, "tag": "1.1"}, 409, "another registry"),
                        ({"id": "9" * 64, "tag": "1.0"}, 404, "no such container"), ({"id": W, "tag": "a b"}, 422, "not a tag")):
    r = boss.post("/api/containers/version", json=body)
    check(r.status_code == code, f"refused: {why}: {r.status_code}")
check(len(started) == 1, "nothing else was started")

# ---- the phone
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
from pathlib import Path
mobile.CERT = Path(d + "/c.pem")
def pair(c, pw, ro=False):
    jj = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": "P", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver").post("/api/mobile/pair", json={"code": jj["code"], "device": "Pixel"}).json()["token"]
    return {"Authorization": f"Bearer {t}"}
phone = TestClient(app, base_url="https://testserver")
hb, hr, hv = pair(boss, "Boss!pass123"), pair(boss, "Boss!pass123", True), pair(viv, "Viv!pass1234")
V1 = "/api/mobile/v1"
check(phone.get(V1 + "/capabilities", headers=hb).json()["data"]["features"]["container_versions"] is True, "the feature")
r = phone.get(V1 + "/containers/versions", headers=hb)
check(r.status_code == 200 and {x["name"] for x in r.json()["data"]["containers"]} == {"web", "jellyfin", "db"}, "the phone sees them")
import fixturesave
fixturesave.save(os.environ.get("FIXDIR", d), "container_versions_79107", r)
for h, who in ((hr, "a read-only phone"), (hv, "a viewer's phone")):
    check(phone.get(V1 + "/containers/versions", headers=h).status_code == 403, f"{who} cannot look")
    check(phone.post(V1 + f"/containers/{W}/version", json={"tag": "1.30.0"}, headers={**h, "Idempotency-Key": "v" * 20}).status_code == 403, f"{who} cannot change")
r = phone.post(V1 + f"/containers/{W}/version", json={"tag": "1.30.0"}, headers={**hb, "Idempotency-Key": "k" * 20})
check(r.status_code == 202 and started[-1] == (W, "web", "version", "1.30.0"), f"the phone changes it: {r.status_code} {r.text[:150]}")
jid = r.json()["data"]["job"]
r2 = phone.post(V1 + f"/containers/{W}/version", json={"tag": "1.30.0"}, headers={**hb, "Idempotency-Key": "k" * 20})
check(r2.json()["data"]["job"] == jid and len(started) == 2, "the same request again does not start twice")
r = phone.get(V1 + f"/containers/jobs/{jid}", headers=hb)
check(r.status_code == 200 and r.json()["data"]["status"] == "done" and r.json()["data"]["result"]["id"] == NID, "followed with the Recreate job")
fixturesave.save(os.environ.get("FIXDIR", d), "container_version_job_79107", r)
r = phone.post(V1 + f"/containers/{J}/version", json={"tag": "17.2"}, headers={**hb, "Idempotency-Key": "s" * 20})
check(r.status_code == 409 and "stack" in r.text, "a stack's container: refused on the phone too")

# ---- the page
js = open("static/page/containers.js").read()
check('"/api/containers/versions"' in js and '"/api/containers/version"' in js and "New version " in js and "Change to " in js, "the Containers page")
print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
