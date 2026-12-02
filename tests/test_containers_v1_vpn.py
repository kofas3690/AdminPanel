"""The phone's container screen, part two (6.82.0): each row's Quick VPN addresses (ports on 127.0.0.1 passed on from the
VPN), each detail port's `vpn`, and the update status in the details; with fixtures for the app (*_682)."""
import os, sys, tempfile, json, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
from app import app
web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert web.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
j = web.post("/api/mobile/pair/start", json={"password": "Boss!pass123", "code": "123456", "name": "Phone", "read_only": False}).json()
t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "iPhone"}).json()["token"]
phone = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); phone.headers.update({"Authorization": "Bearer " + t})
import fixturesave
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

import containers, containericons, vpnports, imageupdates
A_, B_ = "a" * 64, "b" * 64
class R:
    def __init__(self, o): self.stdout = o
def fake_run(*args, timeout=100):
    if args[0] == "list":
        return R(json.dumps({"installed": True, "running": True, "version": "27.3.1", "containers": [
            {"id": A_, "name": "blender", "image": "linuxserver/blender:latest", "state": "running", "status": "Up 4 minutes", "ports": "3000/tcp, 127.0.0.1:3001->3001/tcp",
             "project": "", "health": "", "icon_label": ""},
            {"id": B_, "name": "web", "image": "nginx:1.27", "state": "running", "status": "Up 1 hour", "ports": "0.0.0.0:8080->80/tcp", "project": "", "health": "", "icon_label": ""}]}))
    if args[0] == "inspect":
        return R(json.dumps({"id": A_, "name": "blender", "image": "linuxserver/blender:latest", "created": "2026-12-02T15:00:00Z", "command": ["/init"],
                             "state": {"status": "running", "started": "2026-12-02T17:29:00Z", "finished": "0001-01-01T00:00:00Z", "exit_code": 0, "error": "",
                                       "oom_killed": False, "pid": 1, "health": "", "failing_streak": 0, "health_log": []},
                             "restarts": 0, "restart_policy": "unless-stopped", "user": "", "network_mode": "bridge", "memory_limit": 0, "cpus": 0,
                             "compose_project": "", "privileged": False, "size_rw": 0, "cap_add": [],
                             "ports": [{"container": "3001/tcp", "host_ip": "127.0.0.1", "host_port": "3001"}, {"container": "3000/tcp", "host_ip": "", "host_port": ""}],
                             "networks": [], "mounts": [], "env": [["PASSWORD", "(hidden)", True]], "labels": []}))
    raise AssertionError(args)
containers.run = fake_run
containericons._load_catalog = lambda: {"blender", "nginx"}
vpnports.info = lambda: {"vpn": True, "address": "10.77.0.130", "ports": [{"port": 3001, "active": True}, {"port": 9999, "active": True}]}
imageupdates.FILE.parent.mkdir(parents=True, exist_ok=True)
imageupdates.FILE.write_text(json.dumps({"checked": int(time.time()), "containers": {
    "blender": {"id": A_, "image": "linuxserver/blender:latest", "ref": "linuxserver/blender:latest", "status": "update", "error": "", "project": ""},
    "web": {"id": B_, "image": "nginx:1.27", "ref": "nginx:1.27", "status": "current", "error": "", "project": ""}}}))

r = phone.get("/api/mobile/v1/containers"); fixturesave.save(FIX, "containers_list_682", r)
rows = {x["name"]: x for x in r.json()["data"]["containers"]}
check(rows["blender"]["vpn"] == ["10.77.0.130:3001"] and rows["web"]["vpn"] == [], f"rows: the VPN addresses of ports on 127.0.0.1: {rows}")
check(rows["blender"]["update"] == "update" and rows["web"]["update"] == "current", "rows: the update status")
r = phone.get(f"/api/mobile/v1/containers/{A_}"); fixturesave.save(FIX, "container_detail_682", r)
dd = r.json()["data"]
check([p["vpn"] for p in dd["ports"]] == ["10.77.0.130:3001", None], f"details: each port's vpn: {dd['ports']}")
check(dd["update"] == {"status": "update", "ref": "linuxserver/blender:latest", "error": ""}, f"details: the update: {dd['update']}")
vpnports.info = lambda: {"vpn": False, "address": "", "ports": []}
check(phone.get("/api/mobile/v1/containers").json()["data"]["containers"][0]["vpn"] == [], "no VPN: empty")
def boom():
    raise RuntimeError("helper missing")
vpnports.info = boom
check(phone.get("/api/mobile/v1/containers").status_code == 200, "a broken VPN helper never breaks the list")
check("`vpn` (6.82.0)" in open("docs/mobile-api-v1.md").read(), "the contract")
print("\n".join(fails) if fails else "containers v1 vpn ok")
sys.exit(1 if fails else 0)
