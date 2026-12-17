"""7.9.38: Recreate says what blocks it before it is pressed. Found from the phone on testserver1: Recreate showed only
after pressing it that code-server could not be recreated ("because it has ulimits", fixed in 7.9.37). The container's
details now carry recreate_blocked, from the same check Recreate runs (spec_from): the web page disables Recreate and says
why, and so does the phone (GET /api/mobile/v1/containers/{id}). A service and a Compose container are never blocked
(they are made from their file or their stack), and a check that fails blocks nothing (Recreate still checks)."""
import os, sys, tempfile, json
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
from app import app
def web(u, p, ip="203.0.113.7"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text; return c
boss, ops, eye = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234")
def phone_client(token, ip="198.51.100.9"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 5555)); c.headers.update({"Authorization": "Bearer " + token}); return c
def mk(c, pw, ro=False, name="Pixel"):
    j = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": name, "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel 8"}).json()["token"]
    return phone_client(t)
import fixturesave
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    fixturesave.save(FIX, name, r)
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)


import contextlib, io, types
from pathlib import Path
ROOT = Path(".").resolve()

# ---- the helper: the same check as Recreate
SRC = (ROOT / "packaging/live/sbin/adminpanel-docker").read_text()
def helper():
    src = SRC.replace("DOCKER, ENGINE = _engine()", 'DOCKER, ENGINE = "/usr/bin/docker", "docker"', 1)
    g = {"__name__": "h"}
    exec(compile(src[:src.rindex("\nmain()")], "h", "exec"), g)
    g["selinux_enforcing"] = lambda: False
    return g
g = helper()
IMG = {"Config": {"Env": [], "Cmd": ["/init"], "Labels": {}}}
asked = []
def docker(*a, timeout=30):
    asked.append(a)
    if a[:2] == ("image", "inspect"):
        return types.SimpleNamespace(returncode=0, stdout=json.dumps([IMG]), stderr="")
    return types.SimpleNamespace(returncode=0, stdout="bridge\n", stderr="")
g["docker"] = docker
def ctr(**hc):
    h = {"RestartPolicy": {"Name": "unless-stopped"}, "NetworkMode": "bridge", "PortBindings": {}, "Binds": [], "LogConfig": {"Type": "json-file", "Config": {}}}
    h.update(hc)
    return {"Name": "/code-server", "Image": "sha256:" + "1" * 64, "Config": {"Image": "lscr.io/linuxserver/code-server:latest", "Env": [], "Cmd": None, "Labels": {}},
            "HostConfig": h, "NetworkSettings": {"Networks": {"bridge": {}}}, "Mounts": []}
check(g["recreate_blocked"](ctr(), None) == [], "an ordinary container: nothing blocks it")
check(g["recreate_blocked"](ctr(Ulimits=[{"Name": "nofile", "Soft": 1024, "Hard": 524288}]), None) == [], "ulimits: carried over since 7.9.37, so not blocked")
b = g["recreate_blocked"](ctr(Privileged=True, PidMode="host"), None)
check(len(b) == 2 and any("privileged" in x for x in b) and any("host's processes" in x for x in b), f"privileged and the host's processes: said by name: {b}")
check(g["recreate_blocked"](ctr(Devices=[{"PathOnHost": "/dev/dri", "PathInContainer": "/dev/dri", "CgroupPermissions": "rwm"}]), None) == [],
      "devices: carried over since 7.9.39, so not blocked")
c = ctr(Privileged=True); c["Config"]["Labels"] = {"com.docker.compose.project": "media"}
check(g["recreate_blocked"](c, None) == [], "a Compose container: its stack is updated instead")
check(g["recreate_blocked"](ctr(Privileged=True), ("ap-x.service", "x", {}, True)) == [], "a service: made from its file")
g["docker"] = lambda *a, timeout=30: types.SimpleNamespace(returncode=1, stdout="", stderr="no such image")
check(g["recreate_blocked"](ctr(Privileged=True), None) == [], "the image cannot be read: nothing blocked (Recreate still checks)")
def boom(*a, **k):
    raise SystemExit(3)
g["docker"], g["spec_from"] = docker, boom
check(g["recreate_blocked"](ctr(), None) == [], "a check that stops: nothing blocked, and no error")
check('"recreate_blocked": recreate_blocked(c, svc)' in SRC, "on the details (inspect)")

# ---- the phone
import containers
A_ = "a" * 64
BLOCK = ["devices", "the host's processes"]
def fake_run(*args, timeout=100):
    if args[0] == "inspect":
        return types.SimpleNamespace(stdout=json.dumps({"id": A_, "name": "jellyfin", "image": "lscr.io/linuxserver/jellyfin:latest", "created": "2026-12-01T10:00:00Z",
            "command": ["/init"], "state": {"status": "running", "started": "2026-12-16T09:00:00Z"}, "restarts": 0, "restart_policy": "unless-stopped",
            "user": "", "network_mode": "bridge", "memory_limit": 0, "cpus": 0, "compose_project": "", "ports": [], "networks": [], "privileged": False,
            "size_rw": 0, "mounts": [], "env": [["PUID", "1000", False]], "labels": [], "schedule": None, "recreate_blocked": STATE["rb"]}))
    raise AssertionError(args)
STATE = {"rb": BLOCK}
containers.run = fake_run
boss_ph, eye_ph = mk(boss, "Boss!pass123"), mk(eye, "Eye!pass1234")
r = eye_ph.get(f"/api/mobile/v1/containers/{A_}"); save("container_recreate_blocked_7938", r)
check(r.status_code == 200 and r.json()["data"]["recreate_blocked"] == BLOCK, f"the phone gets it: {r.text[:300]}")
STATE["rb"] = []
r = eye_ph.get(f"/api/mobile/v1/containers/{A_}")
check(r.json()["data"]["recreate_blocked"] == [], "nothing blocks it: empty")
STATE["rb"] = ["x" * 500, 7, None] + ["y"] * 20
r = eye_ph.get(f"/api/mobile/v1/containers/{A_}"); rb = r.json()["data"]["recreate_blocked"]
check(len(rb) <= 10 and all(isinstance(x, str) and len(x) <= 120 for x in rb), "odd values are cut and bounded")
STATE["rb"] = "devices"
check(eye_ph.get(f"/api/mobile/v1/containers/{A_}").json()["data"]["recreate_blocked"] == [], "not a list: empty")

# ---- the web page
js = open("static/page/container.js").read()
check("rb.disabled = !!blocked" in js and "It cannot be recreated from the panel, because it has ${blocked}" in js, "the web page disables Recreate and says why")
doc = open("docs/mobile-api-v1.md").read()
check("`recreate_blocked` (7.9.38" in doc, "in the contract")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
