"""App templates on the phone (6.90.0): the list and one template (filled in for this server, passwords left to the phone),
starting one (only its own settings, the same checks as the web's New container, a job that ends with the container's
id), making one a stack (saved through the helper's checks, never replacing one, deployed as a job), what cannot be
used, and who may: an administrator on a full phone only. Records fixtures for the app (*_690)."""
import os, sys, tempfile, json, time, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
from app import app
def phone_for(user, pw, ro=False, ip="198.51.100.9"):
    web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert web.post("/api/login", json={"username": user, "password": pw, "code": "123456"}).status_code == 200
    j = web.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": "Phone", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=(ip, 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "iPhone"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=(ip, 5555)); c.headers.update({"Authorization": "Bearer " + t})
    return c
phone = phone_for("boss", "Boss!pass123")
ro = phone_for("boss", "Boss!pass123", ro=True, ip="198.51.100.10")
opp = phone_for("op", "Op!pass12345", ip="198.51.100.11")
import fixturesave
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

import apptemplates, containers, compose, vpnports, containericons
A_ = "a" * 64
class R:
    def __init__(self, o): self.stdout = o; self.returncode = 0
containers.run = lambda *a, timeout=100: R(json.dumps({"installed": True, "running": True, "containers": [
    {"id": A_, "name": "blender", "image": "lscr.io/linuxserver/blender:latest", "state": "running", "ports": "127.0.0.1:3000->3000/tcp", "project": ""}]}))
vpnports.info = lambda: {"vpn": True, "address": "10.77.0.130", "ports": []}
apptemplates._listening = lambda: {"tcp": {8080}, "udp": set()}
apptemplates._ids = lambda user: (1000, 1000)
apptemplates._tz = lambda: "Africa/Accra"
containericons._load_catalog = lambda: {"blender", "code-server", "wordpress", "jellyfin"}
saved, stacks_list = [], {"installed": True, "compose": True, "base": "/srv/adminpanel-stacks", "stacks": [{"name": "taken", "status": "", "services": [], "containers": []}]}
def fake_stacks_run(*a, text=None, timeout=120):
    if a[0] == "list":
        return types.SimpleNamespace(stdout=json.dumps(stacks_list), returncode=0)
    if a[0] == "save":
        saved.append((a[1], a[2], text))
        return types.SimpleNamespace(stdout=json.dumps({"saved": True, "services": []}), returncode=0)
    raise AssertionError(a)
compose.stacks_run = fake_stacks_run
ran, deployed = [], []
def fake_run_worker(j, spec, ip, vpn_ports=()):
    ran.append((spec, list(vpn_ports)))
    containers._feed(j, "Downloading lscr.io/linuxserver/code-server:latest")
    containers._feed(j, "Started " + spec["name"])
    containers._finish(j, True, "", {"id": "c" * 64})
containers._run_worker = fake_run_worker
def fake_up(j, name, ip):
    deployed.append(name); containers._feed(j, " Container x  Started"); containers._finish(j, True)
compose._up_worker = fake_up
def wait(jid):
    for _ in range(60):
        if containers.JOBS[jid]["status"] != "running":
            return
        time.sleep(0.05)

# who may
caps = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]
check(caps(phone)["capabilities"]["templates"] and caps(phone)["features"]["templates"], "an administrator on a full phone")
check(not caps(ro)["capabilities"]["templates"] and not caps(opp)["capabilities"]["templates"], "not a read-only phone, not an operator")
for c in (ro, opp):
    check(c.get("/api/mobile/v1/templates").status_code == 403 and c.get("/api/mobile/v1/templates/blender").status_code == 403
          and c.post("/api/mobile/v1/templates/nginx/run", json={"name": "x", "ports": [{"host": 8088}]}, headers={"Idempotency-Key": "k-12345678"}).status_code == 403,
          "refused for them")

# the list
r = phone.get("/api/mobile/v1/templates"); fixturesave.save(FIX, "templates_list_690", r)
data = r.json()["data"]
ts = {t["id"]: t for t in data["templates"]}
check(r.status_code == 200 and len(ts) >= 200 and data["vpn"] and data["vpn_address"] == "10.77.0.130" and data["lsio"]["count"] >= 150, f"the list: {len(ts)} {data['lsio']}")
check(set(ts["blender"]) == set(("id", "title", "category", "about", "icon", "source", "kind", "needs", "stack_ok", "in_use")), f"rows are short: {ts['blender']}")
check(ts["blender"]["in_use"] == ["blender"] and ts["stack-wordpress"]["kind"] == "stack" and ts["lsio-plex"]["needs"] and not ts["lsio-plex"]["stack_ok"]
      and ts["lsio-wireguard"]["stack_ok"], "in use, stacks, needs")
check(len(r.content) < 400_000, f"the list stays small enough for a phone: {len(r.content)} bytes")

# one template
r = phone.get("/api/mobile/v1/templates/blender"); fixturesave.save(FIX, "template_detail_690", r)
b = r.json()["data"]
check(b["name"] == "blender-2" and b["ports"][0]["ip"] == "vpn" and b["ports"][0]["host"] == 3002 and b["ports"][0]["moved"] and b["ports"][1]["host"] == 3001, f"blender: a free name, the VPN, a port in use moved: {b['name']} {b['ports']}")
check(b["shm_mb"] == 1024 and b["volumes"][0]["source"] == "/srv/apps/{name}/config" and {e["name"]: e["value"] for e in b["env"]} == {"PUID": "1000", "PGID": "1000", "TZ": "Africa/Accra"},
      "shared memory, folders, PUID/PGID/TZ")
r = phone.get("/api/mobile/v1/templates/code-server"); fixturesave.save(FIX, "template_detail_secret_690", r)
cs = r.json()["data"]
check([e for e in cs["env"] if e["secret"]] == [{"name": "PASSWORD", "value": "", "secret": True}] and cs["ports"][0]["host"] == 8444, f"the password is left to the phone: {cs['env']}")
check(phone.get("/api/mobile/v1/templates/nope").status_code == 404 and phone.get("/api/mobile/v1/templates/..%2Fx").status_code in (400, 404), "unknown or odd ids")

# starting one
body = {"name": "code", "ports": [{"host": 8444, "ip": "127.0.0.1"}], "env": {"PASSWORD": "phone-made-password-123", "TZ": "Europe/London"}}
check(phone.post("/api/mobile/v1/templates/code-server/run", json=body).status_code == 400, "an Idempotency-Key is needed")
r = phone.post("/api/mobile/v1/templates/code-server/run", json=body, headers={"Idempotency-Key": "run-000001"}); fixturesave.save(FIX, "template_run_690", r)
check(r.status_code == 202 and r.json()["data"]["name"] == "code", f"run: {r.text}")
jid = r.json()["data"]["job"]; wait(jid)
spec = ran[0][0]
env = dict(spec["env"])
check(spec["image"] == "lscr.io/linuxserver/code-server:latest" and spec["ports"] == [{"host": 8444, "container": 8443, "proto": "tcp", "ip": "127.0.0.1"}]
      and spec["volumes"][0]["source"] == "/srv/apps/code/config" and env["PASSWORD"] == "phone-made-password-123" and env["TZ"] == "Europe/London" and env["PUID"] == "1000"
      and spec["by"] == "boss" and spec["restart"] == "unless-stopped", f"the template's settings with the phone's choices: {spec}")
r = phone.get(f"/api/mobile/v1/templates/jobs/{jid}"); fixturesave.save(FIX, "template_job_done_690", r)
check(r.json()["data"]["status"] == "done" and r.json()["data"]["container"] == "c" * 64, f"the job ends with the container: {r.text}")
r2 = phone.post("/api/mobile/v1/templates/code-server/run", json=body, headers={"Idempotency-Key": "run-000001"})
check(r2.json()["data"]["job"] == jid and len(ran) == 1, "the same key: not started twice")
r = phone.post("/api/mobile/v1/templates/blender/run", json={"name": "b3d", "ports": [{"host": 3001, "ip": "vpn"}, {"host": 3002, "ip": "vpn"}]}, headers={"Idempotency-Key": "run-000002"})
wait(r.json()["data"]["job"])
check(ran[1][1] == [3001, 3002] and all(p["ip"] == "127.0.0.1" for p in ran[1][0]["ports"]) and ran[1][0]["shm_mb"] == 1024, f"VPN only, as the web does it: {ran[1]}")
for t, b2, why in (("code-server", {"name": "x", "ports": [{"host": 9000}], "env": {}}, "needs a password"),
                   ("code-server", {"name": "x", "ports": [{"host": 9000}], "env": {"PASSWORD": "p" * 20, "EVIL": "1"}}, "own variables"),
                   ("code-server", {"name": "x", "ports": [], "env": {"PASSWORD": "p" * 20}}, "1 ports"),
                   ("lsio-plex", {"name": "x", "ports": [], "env": {}}, "needs"),
                   ("stack-gitea", {"name": "x", "ports": [], "env": {}}, "is a stack")):
    r = phone.post(f"/api/mobile/v1/templates/{t}/run", json=b2, headers={"Idempotency-Key": "bad-" + why.replace(" ", "")[:10] + "x"})
    check(r.status_code == 400 and why in r.text, f"refused ({why}): {r.status_code} {r.text[:200]}")
r = phone.post("/api/mobile/v1/templates/code-server/run", json={"name": "x", "ports": [{"host": 9000, "ip": "0.0.0.0"}], "env": {"PASSWORD": "p" * 20}},
               headers={"Idempotency-Key": "bad-ip-0001"})
check(r.status_code == 422, "only the three listen choices")
check(len(ran) == 2, "nothing refused was started")

# making one a stack
r = phone.post("/api/mobile/v1/templates/stack-wordpress/stack", json={"name": "blog"}, headers={"Idempotency-Key": "stack-00001"}); fixturesave.save(FIX, "template_stack_690", r)
check(r.status_code == 202 and r.json()["data"]["name"] == "blog", f"stack: {r.text}")
wait(r.json()["data"]["job"])
check(saved and saved[0][0] == "blog" and saved[0][1] == "boss" and "WORDPRESS_DB_PASSWORD" in saved[0][2] and deployed == ["blog"], "saved through the helper, then deployed")
check(phone.post("/api/mobile/v1/templates/blender/stack", json={"name": "taken"}, headers={"Idempotency-Key": "stack-00002"}).status_code == 409, "never replaces a stack")
check(phone.post("/api/mobile/v1/templates/lsio-plex/stack", json={"name": "plex"}, headers={"Idempotency-Key": "stack-00003"}).status_code == 400, "plex: stacks refuse it too")
check(phone.post("/api/mobile/v1/templates/lsio-wireguard/stack", json={"name": "wg"}, headers={"Idempotency-Key": "stack-00004"}).status_code == 202, "wireguard as a stack")
check(phone.post("/api/mobile/v1/templates/blender/stack", json={"name": "Bad Name"}, headers={"Idempotency-Key": "stack-00005"}).status_code == 422, "a stack name")
check(phone.get("/api/mobile/v1/templates/jobs/nope").status_code == 404, "an unknown job")
pull = containers._new_job("pull", "Download x", "boss")
check(phone.get(f"/api/mobile/v1/templates/jobs/{pull['id']}").status_code == 404, "only run and stack jobs")
import audit as A
ev = [x.get("event") for x in map(json.loads, A.AUDIT.read_text().splitlines())]
check(ev.count("phone_template_run") == 2 and ev.count("phone_template_stack") == 2 and "stack_save" in ev, f"audited: {[e for e in ev if 'template' in e or 'stack' in e]}")
check("## 37. App templates" in open("docs/mobile-api-v1.md").read() and "mobiletemplates" in open("packaging/build.sh").read(), "documented and packaged")

print("templates v1 ok" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
