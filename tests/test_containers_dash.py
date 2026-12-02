"""Containers dashboard and details (6.69.0): the Docker helper's new reading commands (overview, inspect, stats) on
made-up Docker answers, secrets kept out of what it prints, the routes (values of environment variables only for
administrators), the sudo rule and the page."""
import io, json, os, sys, tempfile, contextlib, subprocess, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

CID = "a" * 64
INFO = {"ServerVersion": "27.5.1", "Containers": 3, "ContainersRunning": 2, "ContainersPaused": 0, "ContainersStopped": 1, "Images": 5,
        "Driver": "overlay2", "DockerRootDir": "/var/lib/docker", "NCPU": 2, "MemTotal": 2 * 1024 ** 3, "OperatingSystem": "Ubuntu 26.04"}
DF = [{"Type": "Images", "TotalCount": "5", "Active": "3", "Size": "1.2GB", "Reclaimable": "400MB (33%)"},
      {"Type": "Containers", "TotalCount": "3", "Active": "2", "Size": "12MB", "Reclaimable": "0B (0%)"}]
INSPECT = [{"Name": "/web", "Created": "2026-11-30T10:00:00Z", "Image": "sha256:" + "b" * 64, "RestartCount": 2,
            "State": {"Status": "running", "StartedAt": "2026-12-01T08:00:00Z", "FinishedAt": "0001-01-01T00:00:00Z", "ExitCode": 0,
                      "OOMKilled": False, "Pid": 1234, "Health": {"Status": "unhealthy", "FailingStreak": 3, "Log": [{"Output": "curl: (7) refused\x1b[0m"}]}},
            "Config": {"Image": "nginx:1.27", "User": "", "WorkingDir": "/", "Hostname": "abc", "Cmd": ["nginx", "-g", "daemon off;"], "Entrypoint": ["/docker-entrypoint.sh"],
                       "Env": ["TZ=Africa/Accra", "POSTGRES_PASSWORD=hunter2", "API_KEY=abc123", "DATABASE_URL=postgres://app:s3cret@db:5432/app",
                               "PATH=/usr/bin", "EMPTY="],
                       "Labels": {"com.docker.compose.project": "shop", "maintainer": "x"}},
            "HostConfig": {"RestartPolicy": {"Name": "unless-stopped", "MaximumRetryCount": 0}, "Privileged": True, "CapAdd": ["NET_ADMIN"],
                           "Memory": 512 * 1024 ** 2, "NanoCpus": 1500000000, "NetworkMode": "shop_default", "ReadonlyRootfs": False, "LogConfig": {"Type": "json-file"}},
            "NetworkSettings": {"Ports": {"80/tcp": [{"HostIp": "0.0.0.0", "HostPort": "8080"}, {"HostIp": "::", "HostPort": "8080"}], "443/tcp": None},
                                "Networks": {"shop_default": {"IPAddress": "172.18.0.2", "Gateway": "172.18.0.1", "MacAddress": "02:42:ac:12:00:02", "Aliases": ["web"]}}},
            "Mounts": [{"Type": "volume", "Name": "shop_data", "Source": "/var/lib/docker/volumes/shop_data/_data", "Destination": "/data", "RW": True, "Mode": "z"},
                       {"Type": "bind", "Source": "/etc/shop", "Destination": "/etc/nginx/conf.d", "RW": False, "Mode": "ro"}],
            "SizeRw": 4096, "SizeRootFs": 190000000}]
STATS = [{"ID": CID, "Name": "web", "CPUPerc": "1.25%", "MemUsage": "12.3MiB / 512MiB", "MemPerc": "2.40%", "NetIO": "1kB / 2kB", "BlockIO": "0B / 0B", "PIDs": "7"},
         {"ID": "zz", "CPUPerc": "x"}]

src = open("packaging/live/sbin/adminpanel-docker").read()
assert src.rstrip().endswith("main()")
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-docker", "exec"), H)
def fake_docker(*args, timeout=30):
    ok = lambda out: types.SimpleNamespace(returncode=0, stdout=out, stderr="")
    if args[0] == "info":
        return ok(json.dumps(INFO))
    if args[:2] == ("network", "ls"):
        return ok("n1\nn2\nn3\n")
    if args[:2] == ("volume", "ls"):
        return ok("v1\n")
    if args[:2] == ("system", "df"):
        return ok("\n".join(json.dumps(x) for x in DF))
    if args[:2] == ("ps", "-a"):
        return ok(CID + "\n")
    if args[0] == "inspect":
        return ok(json.dumps(INSPECT))
    if args[0] == "stats":
        return ok("\n".join(json.dumps(x) for x in STATS))
    return types.SimpleNamespace(returncode=1, stdout="", stderr="no")
H["docker"] = fake_docker
H["os"] = types.SimpleNamespace(path=types.SimpleNamespace(exists=lambda p: True))
class Died(Exception):
    pass
def die(msg, code=2):
    raise Died(msg)
H["die"] = die
def out(f, *a):
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        H[f](*a)
    return json.loads(b.getvalue())

o = out("cmd_overview")
check(o["running"] and o["containers"] == {"total": 3, "running": 2, "paused": 0, "stopped": 1} and o["images"] == 5 and o["networks"] == 3
      and o["volumes"] == 1 and o["disk"][0]["reclaimable"] == "400MB (33%)" and o["version"] == "27.5.1", f"overview: {o}")
i = out("cmd_inspect", CID)
env = {k: (v, h) for k, v, h in i["env"]}
raw = json.dumps(i)
check("hunter2" not in raw and "abc123" not in raw and "s3cret" not in raw, "no secret reaches the panel")
check(env["POSTGRES_PASSWORD"] == ("(hidden)", True) and env["API_KEY"] == ("(hidden)", True) and env["TZ"] == ("Africa/Accra", False)
      and env["DATABASE_URL"] == ("postgres://app:***@db:5432/app", True) and env["EMPTY"] == ("", False), f"environment: {env}")
check(i["name"] == "web" and i["image"] == "nginx:1.27" and i["restart_policy"] == "unless-stopped" and i["restarts"] == 2 and i["privileged"]
      and i["cpus"] == 1.5 and i["memory_limit"] == 512 * 1024 ** 2 and i["compose_project"] == "shop" and i["command"][0] == "/docker-entrypoint.sh", f"settings: {i}")
check(i["state"]["health"] == "unhealthy" and i["state"]["health_log"] == ["curl: (7) refused"] and "\x1b" not in raw, f"health, control characters removed: {i['state']}")
check([(p["container"], p["host_ip"], p["host_port"]) for p in i["ports"]] == [("443/tcp", "", ""), ("80/tcp", "0.0.0.0", "8080"), ("80/tcp", "::", "8080")], f"ports: {i['ports']}")
check(i["networks"][0]["ip"] == "172.18.0.2" and i["mounts"][1]["rw"] is False and i["size_rw"] == 4096, "networks, mounts, size")
try:
    out("cmd_inspect", "nope"); ok = False
except Died:
    ok = True
check(ok, "an id that is not 64 letters is refused")
try:
    out("cmd_inspect", "c" * 64); ok = False
except Died as e:
    ok = "no such container" in str(e)
check(ok, "an id Docker does not list is refused")
# 6.72.0: the list carries the Compose project, networks, health and who made it in the panel
PS = [{"ID": CID, "Names": "web", "Image": "nginx", "State": "running", "Status": "Up 3 hours (unhealthy)", "Ports": "", "CreatedAt": "x",
       "Labels": "com.docker.compose.project=shop,adminpanel.created-by=kofi,maintainer=a=b", "Networks": "shop_default"},
      {"ID": "c" * 64, "Names": "db", "Image": "postgres", "State": "exited", "Status": "Exited (0) 1 hour ago", "Labels": "", "Networks": "bridge"}]
old = H["docker"]
H["docker"] = lambda *a, timeout=30: types.SimpleNamespace(returncode=0, stdout="27.5.1" if a[0] == "version" else "\n".join(json.dumps(x) for x in PS), stderr="") if a[0] in ("version", "ps") else old(*a, timeout=timeout)
lst = out("cmd_list")["containers"]
check(lst[0]["project"] == "shop" and lst[0]["health"] == "unhealthy" and lst[0]["by"] == "kofi" and lst[0]["networks"] == "shop_default"
      and lst[1]["project"] == "" and lst[1]["health"] == "", f"6.72.0: list fields: {lst}")
H["docker"] = old
s = out("cmd_stats")
check(list(s["stats"]) == [CID] and s["stats"][CID]["cpu"] == 1.25 and s["stats"][CID]["mem_pct"] == 2.4 and s["stats"][CID]["pids"] == 7, f"stats: {s}")

# ---- the routes
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s_, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, eye = web("boss", "Boss!pass123"), web("eye", "Eye!pass1234")
import containers
CALLS = []
def fake_run(*args, timeout=100):
    CALLS.append(args)
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        {"overview": lambda: H["cmd_overview"](), "stats": lambda: H["cmd_stats"](), "inspect": lambda: H["cmd_inspect"](args[1])}[args[0]]()
    return types.SimpleNamespace(stdout=b.getvalue())
containers.run = fake_run
check(eye.get("/api/containers/overview").json()["images"] == 5 and eye.get("/api/containers/stats").json()["stats"][CID]["cpu"] == 1.25, "a viewer sees the dashboard and use")
r = boss.get("/api/containers/inspect?id=" + CID).json()
check(r["env_values"] is True and ["TZ", "Africa/Accra", False] in r["env"], f"an administrator sees the values that are not secret: {r['env'][:2]}")
r = eye.get("/api/containers/inspect?id=" + CID).json()
check(r["env_values"] is False and all(v == "" for _k, v, _h in r["env"]) and [k for k, _v, _h in r["env"]][0] == "TZ", "others see only the names")
check(boss.get("/api/containers/inspect?id=../x").status_code == 400 and CALLS[-1][0] == "inspect" and CALLS[-1][1] == CID, "a bad id never reaches the helper")

rule = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker").read()
check("adminpanel-docker overview," in rule and "adminpanel-docker inspect *," in rule and "adminpanel-docker stats," in rule, "the sudo rule allows the three")
if os.path.exists("/usr/sbin/visudo"):
    check(subprocess.run(["/usr/sbin/visudo", "-cf", "packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker"], capture_output=True).returncode == 0, "the rule parses")
js = open("static/page/containers.js").read()
dj = open("static/page/container.js").read()           # 6.77.0: one container's details have their own page
check("innerHTML" not in js + dj and "/api/containers/overview" in js and "/api/containers/inspect" in dj and "/api/containers/stats" in js + dj
      and "document.hidden" in js and "document.hidden" in dj and "/container.html?id=" in js,
      "the page: dashboard, details and use, text only, sampling only while visible")
check("function containerCard(" in js and "function card(" in js and js.count("function card(") == 1, "6.72.0: the container cards do not replace the dashboard's cards")
for e in ("dash", "q", "summary", "sorts", "rows", "statsline"):
    check(f'id="{e}"' in open("static/containers.html").read(), f"the page has #{e}")
print("\n".join(fails) if fails else "containers dashboard ok")
sys.exit(1 if fails else 0)
