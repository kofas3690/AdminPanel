"""Docker containers on the phone (6.79.0): /api/mobile/v1/containers, one container, its log, start/stop/restart
(capability container_actions, Idempotency-Key, audit log with the phone), no environment values, fixtures for the app."""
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

import containers, containericons, audit as A
A_, B_ = "a" * 64, "b" * 64
STATE = {"a": "running", "installed": True, "running": True}
LOG = "2026-12-02T10:00:00.100000000Z [INF] Jellyfin started\n2026-12-02T10:00:05.200000000Z [WRN] Slow request\n"
calls = []
class R:
    def __init__(self, out): self.stdout = out
def fake_run(*args, timeout=100):
    calls.append(args)
    if args[0] == "list":
        if not STATE["installed"]:
            return R(json.dumps({"installed": False, "running": False, "containers": []}))
        if not STATE["running"]:
            return R(json.dumps({"installed": True, "running": False, "containers": [], "error": "the Docker service is not running"}))
        return R(json.dumps({"installed": True, "running": True, "version": "27.3.1", "containers": [
            {"id": B_, "name": "wiki-db-1", "image": "postgres:17", "state": "exited", "status": "Exited (0) 2 hours ago", "ports": "", "project": "wiki", "health": "", "icon_label": ""},
            {"id": A_, "name": "jellyfin", "image": "lscr.io/linuxserver/jellyfin:latest", "state": STATE["a"], "status": "Up 3 hours (healthy)" if STATE["a"] == "running" else "Exited (0) 1 second ago",
             "ports": "0.0.0.0:8096->8096/tcp", "project": "", "health": "healthy" if STATE["a"] == "running" else "", "icon_label": ""}]}))
    if args[0] == "stats":
        return R(json.dumps({"stats": {A_: {"cpu": 12.5, "mem_pct": 31.2, "mem": "640MiB / 2GiB", "net": "1GB / 2MB", "block": "1MB / 2MB", "pids": 23}}}))
    if args[0] == "inspect":
        return R(json.dumps({"id": A_, "name": "jellyfin", "image": "lscr.io/linuxserver/jellyfin:latest", "created": "2026-12-01T10:00:00Z", "command": ["/init"],
                             "state": {"status": "running", "started": "2026-12-02T07:00:00Z", "finished": "0001-01-01T00:00:00Z", "exit_code": 0, "error": "",
                                       "oom_killed": False, "pid": 123, "health": "healthy", "failing_streak": 0, "health_log": []},
                             "restarts": 0, "restart_policy": "unless-stopped", "user": "", "network_mode": "bridge", "memory_limit": 0, "cpus": 0,
                             "compose_project": "", "privileged": False, "size_rw": 1024, "hostname": "x", "cap_add": [],
                             "ports": [{"container": "8096/tcp", "host_ip": "0.0.0.0", "host_port": "8096"}],
                             "networks": [{"name": "bridge", "ip": "172.17.0.2", "gateway": "172.17.0.1", "ipv6": "", "mac": "02:42:ac:11:00:02", "aliases": []}],
                             "mounts": [{"type": "bind", "name": "", "source": "/srv/jf/config", "destination": "/config", "rw": True, "mode": ""}],
                             "env": [["TZ", "Africa/Accra", False], ["DB_PASSWORD", "(hidden)", True], ["SMTP_URL", "smtp://me@x", False]],
                             "labels": [["a", "b"], ["c", "d"]]}))
    if args[0] == "logs":
        return R(LOG)
    if args[0] in ("start", "stop", "restart"):
        STATE["a"] = "exited" if args[0] == "stop" else "running"
        return R("ok")
    raise AssertionError(args)
containers.run = fake_run
containericons._load_catalog = lambda: {"jellyfin", "postgres"}

boss_ph, ops_ph, eye_ph, ro_ph = mk(boss, "Boss!pass123"), mk(ops, "Ops!pass1234"), mk(eye, "Eye!pass1234"), mk(boss, "Boss!pass123", ro=True, name="RO")
cap = boss_ph.get("/api/mobile/v1/capabilities").json()["data"]
check(cap["features"]["containers"] is True and cap["capabilities"]["container_actions"] is True, "the feature, and an administrator may act")
check(ops_ph.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["container_actions"] is True, "an operator may act")
check(not eye_ph.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["container_actions"]
      and not ro_ph.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["container_actions"], "a viewer and a read-only phone may not")

r = eye_ph.get("/api/mobile/v1/containers"); save("containers_list_679", r)
dd = r.json()["data"]
check(r.status_code == 200 and [c["name"] for c in dd["containers"]] == ["jellyfin", "wiki-db-1"] and dd["counts"] == {"running": 1, "stopped": 1, "unhealthy": 0},
      f"the list, running first: {dd}")
check(dd["containers"][0]["icon"] == "jellyfin" and dd["containers"][1]["icon"] == "postgres" and "cpu" not in dd["containers"][0], "logos; no stats unless asked")
check(not [c for c in calls if c[0] == "stats"], "docker stats is not run unless asked")
r = eye_ph.get("/api/mobile/v1/containers?stats=1"); save("containers_list_stats_679", r)
row = r.json()["data"]["containers"][0]
check(row["cpu"] == 12.5 and row["mem"] == "640MiB / 2GiB" and row["mem_pct"] == 31.2 and row["pids"] == 23 and r.json()["data"]["containers"][1]["cpu"] is None, f"stats: {row}")
STATE["running"] = False
r = eye_ph.get("/api/mobile/v1/containers"); save("containers_not_running_679", r)
check(r.status_code == 200 and r.json()["data"]["running"] is False and "not running" in r.json()["data"]["error"], "Docker stopped is an answer")
STATE["installed"] = False
r = eye_ph.get("/api/mobile/v1/containers"); save("containers_not_installed_679", r)
check(r.json()["data"]["installed"] is False, "Docker missing is an answer")
STATE.update(installed=True, running=True)

r = eye_ph.get(f"/api/mobile/v1/containers/{A_}"); save("container_detail_679", r)
c = r.json()["data"]
check(c["env_names"] == ["TZ", "DB_PASSWORD", "SMTP_URL"] and "env" not in c and "Africa/Accra" not in r.text and c["labels"] == 2 and c["icon"] == "jellyfin"
      and c["mounts"][0]["destination"] == "/config" and c["state"]["health"] == "healthy", f"details, names only: {c}")
r = boss_ph.get(f"/api/mobile/v1/containers/{A_}")
check("Africa/Accra" not in r.text, "not even an administrator's phone gets values")
check(eye_ph.get("/api/mobile/v1/containers/nope").status_code == 400 and eye_ph.get("/api/mobile/v1/containers/nope").json()["error"]["code"] == "bad_request", "a bad id")

r = eye_ph.get(f"/api/mobile/v1/containers/{A_}/logs?tail=100"); save("container_logs_679", r)
lg = r.json()["data"]
check(lg["lines"][0].endswith("Jellyfin started") and len(lg["lines"]) == 2 and lg["truncated"] is False and lg["now"] > 0, f"the log: {lg}")
eye_ph.get(f"/api/mobile/v1/containers/{A_}/logs?tail=300&since=1796032800")
check(("logs", A_, "300", "1796032800") in calls and ("logs", A_, "100") in calls, f"the helper is asked: {[c for c in calls if c[0] == 'logs']}")
check(eye_ph.get(f"/api/mobile/v1/containers/{A_}/logs?tail=5000").status_code == 400, "at most 1000 lines on a phone")

url = f"/api/mobile/v1/containers/{A_}/action"
r = eye_ph.post(url, json={"action": "stop"}, headers={"Idempotency-Key": "k-eye-0001"})
check(r.status_code == 403, "a viewer cannot stop it")
r = ro_ph.post(url, json={"action": "stop"}, headers={"Idempotency-Key": "k-ro-00001"})
check(r.status_code == 403, "nor a read-only phone")
check(ops_ph.post(url, json={"action": "stop"}).status_code == 400, "an Idempotency-Key is needed")
check(ops_ph.post(url, json={"action": "remove"}, headers={"Idempotency-Key": "k-ops-00009"}).status_code == 422, "only start, stop, restart")
r = ops_ph.post(url, json={"action": "stop"}, headers={"Idempotency-Key": "k-ops-00001"}); save("container_action_stop_679", r)
check(r.status_code == 200 and r.json()["data"]["container"]["state"] == "exited", f"stopped: {r.text}")
n = len([c for c in calls if c[0] == "stop"])
r2 = ops_ph.post(url, json={"action": "stop"}, headers={"Idempotency-Key": "k-ops-00001"})
check(r2.headers.get("idempotent-replay") == "true" and len([c for c in calls if c[0] == "stop"]) == n, "a retry is not done twice")
r = boss_ph.post(url, json={"action": "start"}, headers={"Idempotency-Key": "k-boss-0001"})
check(r.json()["data"]["container"]["state"] == "running", "started again")
check(boss_ph.post(f"/api/mobile/v1/containers/{'c' * 64}/action", json={"action": "start"}, headers={"Idempotency-Key": "k-boss-0002"}).status_code == 404, "an unknown container")
ev = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") in ("container_stop", "container_start")]
check([(x["event"], x["user"], x["target"], bool(x.get("phone"))) for x in ev] == [("container_stop", "ops", "jellyfin", True), ("container_start", "boss", "jellyfin", True)], f"audited with the phone: {ev}")
check(boss_ph.post("/api/containers/remove", json={"id": A_, "name": "jellyfin"}).status_code == 403 and boss_ph.post("/api/containers/run", json={"image": "x"}).status_code == 403,
      "the web routes that create or remove stay closed to phones")
check(boss_ph.get("/api/containers/logo/jellyfin.png").status_code in (200, 404), "the phone may fetch logos")
PNG = containericons.PNG + b"\x00" * 40
containericons._get_png = lambda name: PNG if name == "jellyfin" else (b"<svg/>" if name == "evil" else None)
r = eye_ph.get("/api/mobile/v1/containers/logo/jellyfin"); save("container_logo_679", r)
import base64
lg = r.json()["data"]["logo"]
check(lg["type"] == "image/png" and base64.b64decode(lg["data"]) == PNG, f"a logo as base64 in the envelope: {r.text[:200]}")
check(eye_ph.get("/api/mobile/v1/containers/logo/evil").json()["data"]["logo"] is None and eye_ph.get("/api/mobile/v1/containers/logo/nothere").json()["data"]["logo"] is None
      and eye_ph.get("/api/mobile/v1/containers/logo/UPPER").json()["data"]["logo"] is None, "no logo: null, never something else")
containericons._get_png = lambda name: containericons.PNG + b"\x00" * (200 * 1024)
check(eye_ph.get("/api/mobile/v1/containers/logo/jellyfin").json()["data"]["logo"] is None, "too large: null")
doc = open("docs/mobile-api-v1.md").read()
check("## 35. Docker containers (since 6.79.0, `features.containers`)" in doc, "the contract")
print("\n".join(fails) if fails else "containers v1 ok")
sys.exit(1 if fails else 0)
