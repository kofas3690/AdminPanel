"""New containers (6.70.0): the Docker helper's `run` description and what it refuses (privileged, system folders,
Docker's socket, unknown settings, a shell), `pull` and `remove`; the routes (administrators only, jobs, the typed name
for remove, the audit log) and the page."""
import io, json, os, sys, tempfile, contextlib, subprocess, types, time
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
def die(msg, code=2):
    raise Refused(f"{code}:{msg}")
H["die"] = die
NETS = "bridge\nhost\nnone\nshop_default\n"
H["docker"] = lambda *a, timeout=30: types.SimpleNamespace(returncode=0, stdout=NETS if a[:2] == ("network", "ls") else "", stderr="")
def build(**spec):
    spec.setdefault("by", "boss")
    return H["build_run"](spec)
def refused(why, **spec):
    try:
        build(**spec)
    except Refused as e:
        if why.lower() in str(e).lower():
            return True
        print("  refused, but said:", e)
    return False

a = build(image="nginx:1.27", name="web", ports=[{"host": 8080, "container": 80}, {"host": 5353, "container": 53, "proto": "udp", "ip": "127.0.0.1"}],
          volumes=[{"source": "web_data", "target": "/usr/share/nginx/html"}, {"source": "/srv/web/conf", "target": "/etc/nginx/conf.d", "read_only": True}],
          env=[["TZ", "Africa/Accra"], ["MSG", "a b; rm -rf /"]], restart="unless-stopped", memory_mb=256, cpus=0.5, network="shop_default",
          user="1000:1000", command=["nginx", "-g", "daemon off;"])
check(a[:2] == ["run", "-d"] and a[2:4] == ["--label", "adminpanel.created-by=boss"] and ["--name", "web"] == a[4:6], f"the start: {a[:8]}")
check("-p" in a and "8080:80/tcp" in a and "127.0.0.1:5353:53/udp" in a, "published ports")
check("type=volume,source=web_data,target=/usr/share/nginx/html" in a and "type=bind,source=/srv/web/conf,target=/etc/nginx/conf.d,readonly" in a, "volumes and folders")
check("TZ=Africa/Accra" in a and "MSG=a b; rm -rf /" in a, "environment, values passed as one word")
check(a[a.index("--memory") + 1] == "256m" and a[a.index("--cpus") + 1] == "0.5" and a[a.index("--network") + 1] == "shop_default" and a[a.index("--user") + 1] == "1000:1000", "limits, network, user")
check(a[-4:] == ["nginx:1.27", "nginx", "-g", "daemon off;"], f"the image, then the command as separate words: {a[-4:]}")
check(not any(x.startswith("--privileged") or x.startswith("--cap") or x.startswith("--device") or x == "--pid" for x in a), "nothing that gives the machine away")
check(build(image="alpine")[-1] == "alpine" and "--restart" in build(image="alpine"), "the smallest description")

check(refused("Unknown settings", image="alpine", privileged=True), "privileged is not a setting")
check(refused("Unknown settings", image="alpine", cap_add=["SYS_ADMIN"], devices=["/dev/sda"]), "capabilities and devices are not settings")
for path, why in (("/", "cannot be mounted"), ("/etc", "system itself"), ("/etc/nginx", "system itself"), ("/var/run/docker.sock", "whole machine"),
                  ("/srv/docker.sock", "whole machine"), ("/var", "holds"), ("/opt", "holds"), ("/var/lib/docker/volumes/x", "system itself"),
                  ("/home/../etc", "cannot be mounted"), ("/srv/a:b", "full path"), ("/proc/1", "system itself"), ("/opt/adminpanel/data", "system itself")):
    check(refused(why, image="alpine", volumes=[{"source": path, "target": "/x"}]), f"mounting {path} is refused ({why})")
link = os.path.join(tempfile.mkdtemp(), "sneaky"); os.symlink("/etc", link)
check(refused("system itself", image="alpine", volumes=[{"source": link, "target": "/x"}]), "a link to /etc is refused too")
check(refused("full path", image="alpine", volumes=[{"source": "data", "target": "relative"}]) and refused("full path", image="alpine", volumes=[{"source": "data", "target": "/"}]),
      "the place in the container must be a real path")
check(refused("image name", image="--privileged") and refused("image name", image="a b") and refused("image name", image="../x"), "an image name cannot be an option")
check(refused("letters, digits", image="alpine", name="-x") and refused("letters, digits", image="alpine", name="a b"), "names")
check(refused("all addresses", image="alpine", ports=[{"host": 1, "container": 1, "ip": "10.0.0.5"}]) and refused("1 to 65535", image="alpine", ports=[{"host": 0, "container": 80}]), "ports")
check(refused("Not a variable name", image="alpine", env=[["A-B", "x"]]) and refused("control characters", image="alpine", env=[["A", "x\x01y"]]), "environment")
check(refused("no network called", image="alpine", network="nope"), "only a network Docker has")
check(refused("Restart must be", image="alpine", restart="sometimes") and refused("memory limit", image="alpine", memory_mb=2) and refused("user is", image="alpine", user="root;id"), "restart, memory, user")
check(refused("who asked", image="alpine", by="a b"), "the panel account is required")

# remove only when not running
state = {"running": "true"}
H["docker"] = lambda *a, timeout=30: types.SimpleNamespace(returncode=0, stdout=("a" * 64 + "\n") if a[:2] == ("ps", "-a") else (state["running"] + "\n") if a[0] == "inspect" else "", stderr="")
try:
    H["cmd_remove"]("a" * 64); ok = False
except Refused as e:
    ok = "Stop the container first" in str(e)
check(ok, "a running container is not removed")
state["running"] = "false"
b = io.StringIO()
with contextlib.redirect_stdout(b):
    H["cmd_remove"]("a" * 64)
check(b.getvalue().strip() == "ok", "a stopped one is")

rule = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker").read()
check("adminpanel-docker pull *," in rule and "adminpanel-docker run," in rule and "adminpanel-docker remove *," in rule, "the sudo rule")
check(subprocess.run(["/usr/sbin/visudo", "-cf", "packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker"], capture_output=True).returncode == 0
      if os.path.exists("/usr/sbin/visudo") else True, "it parses")

# ---- the routes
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
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, ops = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234")
import containers, audit as A
SEEN = {}
class FakePopen:
    def __init__(self, args, **kw):
        SEEN["pull"] = args
        self.stdout = iter(["latest: Pulling from library/alpine\n", "Status: Downloaded newer image for alpine:latest\n"])
    def wait(self, timeout=None):
        return 0
def fake_run(args, input=None, **kw):
    SEEN["run"] = (args, json.loads(input))
    return types.SimpleNamespace(returncode=0, stdout=json.dumps({"id": "f" * 64}), stderr="")
containers.subprocess = types.SimpleNamespace(Popen=FakePopen, run=fake_run, PIPE=-1, STDOUT=-2, DEVNULL=-3, TimeoutExpired=subprocess.TimeoutExpired)
def wait_job(c, jid):
    for _ in range(50):
        j = c.get("/api/containers/jobs/" + jid).json()
        if j["status"] != "running":
            return j
        time.sleep(0.05)
    return j
check(ops.post("/api/containers/pull", json={"image": "alpine"}).status_code == 403 and ops.post("/api/containers/run", json={"image": "alpine"}).status_code == 403
      and ops.post("/api/containers/remove", json={"id": "a" * 64, "name": "x"}).status_code == 403, "operators may not pull, run or remove")
j = wait_job(boss, boss.post("/api/containers/pull", json={"image": "alpine"}).json()["job"])
check(j["status"] == "done" and SEEN["pull"][-2:] == ["pull", "alpine"] and "Downloaded newer image" in j["lines"][-1], f"pull: {j}")
check(boss.post("/api/containers/pull", json={"image": "--help"}).status_code == 422, "an option is not an image")
spec = {"image": "nginx:1.27", "name": "web", "ports": [{"host": 8080, "container": 80}], "env": [["TZ", "Africa/Accra"]], "memory_mb": 0}
j = wait_job(boss, boss.post("/api/containers/run", json=spec).json()["job"])
args, sent = SEEN["run"]
check(j["status"] == "done" and j["result"]["id"] == "f" * 64 and args[-1] == "run" and sent["by"] == "boss" and "memory_mb" not in sent
      and sent["ports"] == [{"host": 8080, "container": 80, "proto": "tcp", "ip": ""}] and sent["restart"] == "unless-stopped", f"run: {j} {sent}")
check(boss.post("/api/containers/run", json=dict(spec, privileged=True)).status_code == 422, "the route refuses settings it does not know")
check(boss.post("/api/containers/run", json=dict(spec, ports=[{"host": 70000, "container": 80}])).status_code == 422, "a bad port stops at the route")
containers.listing = lambda user=None: {"containers": [{"id": "a" * 64, "name": "old"}]}
removed = []
containers.run = lambda *a, timeout=100: removed.append(a) or types.SimpleNamespace(stdout="ok")
r = boss.post("/api/containers/remove", json={"id": "a" * 64, "name": "olx"})
check(r.status_code == 400 and "Type the container's name" in r.json()["detail"] and not removed, "remove needs the name typed exactly")
check(boss.post("/api/containers/remove", json={"id": "a" * 64, "name": "old"}).status_code == 200 and removed == [("remove", "a" * 64)], "then it removes")
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event", "").startswith("container_")]
check([x["event"] for x in rows] == ["container_pull", "container_run", "container_remove"] and all(x["ok"] for x in rows) and rows[1]["image"] == "nginx:1.27", f"audited: {rows}")
js = open("static/page/containers.js").read()
check("innerHTML" not in js and "/api/containers/run" in js and "/api/containers/pull" in js and "/api/containers/remove" in js and "function words(" in js, "the page")
print("\n".join(fails) if fails else "new containers ok")
sys.exit(1 if fails else 0)
