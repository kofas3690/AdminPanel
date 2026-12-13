"""7.9.28: Recreate on the phone. POST /api/mobile/v1/containers/{id}/recreate (capability container_recreate: administrators
on a full phone, as on the web; Idempotency-Key; audit with the phone) starts the web's Recreate job, followed at
GET /containers/jobs/{job}: its lines, then the new container's id, or unchanged when there was no newer image. A Compose
container is refused (its stack's Update does that). The real worker runs, with a stand-in for the helper. Fixtures for app 0.59.0."""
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

import time, containers
A_, B_, C_, N_ = "a" * 64, "b" * 64, "c" * 64, "d" * 64
class R:
    def __init__(self, out): self.stdout = out
def fake_run(*args, timeout=100):
    if args[0] == "list":
        return R(json.dumps({"installed": True, "running": True, "version": "27.3.1", "containers": [
            {"id": A_, "name": "jellyfin", "image": "lscr.io/linuxserver/jellyfin:latest", "state": "running", "status": "Up 3 hours", "ports": "", "project": "", "health": ""},
            {"id": B_, "name": "same", "image": "nginx:1.27", "state": "running", "status": "Up", "ports": "", "project": "", "health": ""},
            {"id": C_, "name": "blender-blender-1", "image": "lscr.io/linuxserver/blender", "state": "running", "status": "Up", "ports": "", "project": "blender", "health": ""}]}))
    raise AssertionError(args)
containers.run = fake_run
SCRIPT = {A_: (["Looking for a newer version of lscr.io/linuxserver/jellyfin:latest...", "Downloaded a newer version.", "Stopping the old container...",
                "Starting the new container...", "Done. The old image is still here; remove it on the Images page if nothing else needs it.",
                "RESULT " + json.dumps({"id": N_})], 0),
          B_: (["Looking for a newer version of docker.io/library/nginx:1.27...", "There is no newer version of docker.io/library/nginx:1.27. Nothing was changed.",
                "RESULT " + json.dumps({"id": B_, "unchanged": True})], 0)}
ran = []
class FakePopen:
    def __init__(self, argv, **kw):
        ran.append(argv)
        lines, self.rc = SCRIPT.get(argv[4], (["This container cannot be recreated from the panel, because it has log options. Nothing was changed."], 3))
        self.stdout = iter(l + "\n" for l in lines)
    def wait(self, timeout=None): return self.rc
containers.subprocess = type("S", (), {"Popen": FakePopen, "PIPE": -1, "STDOUT": -2, "DEVNULL": -3})

boss_ph, ops_ph, eye_ph, ro_ph = mk(boss, "Boss!pass123"), mk(ops, "Ops!pass1234"), mk(eye, "Eye!pass1234"), mk(boss, "Boss!pass123", ro=True, name="RO")
cap = boss_ph.get("/api/mobile/v1/capabilities"); save("capabilities_container_recreate_7928", cap)
cap = cap.json()["data"]
check(cap["features"]["container_recreate"] is True and cap["capabilities"]["container_recreate"] is True, "the feature, and an administrator may")
for c, who in ((ops_ph, "operator"), (eye_ph, "viewer"), (ro_ph, "read-only phone")):
    check(c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["container_recreate"] is False, f"a {who} may not")
    r = c.post(f"/api/mobile/v1/containers/{A_}/recreate", headers={"Idempotency-Key": "k-no-0000001"})
    check(r.status_code == 403 and not ran, f"a {who}: 403, nothing started")
    check(c.get("/api/mobile/v1/containers/jobs/0123456789abcdef").status_code == 403, f"a {who} cannot follow one either")

def follow(c, jid, name):
    for _ in range(100):
        r = c.get(f"/api/mobile/v1/containers/jobs/{jid}")
        if r.json()["data"]["status"] != "running":
            save(name, r)
            return r.json()["data"]
        time.sleep(0.05)
    raise AssertionError("the job did not end")

check(boss_ph.post(f"/api/mobile/v1/containers/{A_}/recreate").status_code == 400, "no Idempotency-Key: 400")
r = boss_ph.post(f"/api/mobile/v1/containers/{A_}/recreate", headers={"Idempotency-Key": "k-boss-000001"}); save("container_recreate_started_7928", r)
check(r.status_code == 202 and len(r.json()["data"]["job"]) == 16, f"started: 202 with a job: {r.status_code} {r.text[:200]}")
jid = r.json()["data"]["job"]
r2 = boss_ph.post(f"/api/mobile/v1/containers/{A_}/recreate", headers={"Idempotency-Key": "k-boss-000001"})
check(r2.status_code == 202 and r2.json()["data"]["job"] == jid and r2.headers.get("Idempotent-Replay") == "true", "the same key: the same job, not a second one")
j = follow(boss_ph, jid, "container_recreate_done_7928")
check(j["status"] == "done" and j["result"] == {"id": N_, "unchanged": False} and j["title"] == "Recreate jellyfin", f"done: the new id: {j}")
check(ran[0][3:] == ["recreate", A_, "boss"] and len(ran) == 1, f"the helper asked once, as the administrator: {ran}")
check(any("Starting the new container" in l for l in j["lines"]) and not any(l.startswith("RESULT") for l in j["lines"]), "its lines, without the RESULT line")

r = boss_ph.post(f"/api/mobile/v1/containers/{B_}/recreate", headers={"Idempotency-Key": "k-boss-000002"})
j = follow(boss_ph, r.json()["data"]["job"], "container_recreate_unchanged_7928")
check(j["status"] == "done" and j["result"] == {"id": B_, "unchanged": True}, f"no newer image: unchanged, the same id: {j['result']}")

SCRIPT.pop(A_)
r = boss_ph.post(f"/api/mobile/v1/containers/{A_}/recreate", headers={"Idempotency-Key": "k-boss-000003"})
j = follow(boss_ph, r.json()["data"]["job"], "container_recreate_failed_7928")
check(j["status"] == "failed" and "log options" in j["error"] and j["result"] is None, f"refused by the helper: failed, with why: {j['error']}")

n = len(ran)
r = boss_ph.post(f"/api/mobile/v1/containers/{C_}/recreate", headers={"Idempotency-Key": "k-boss-000004"}); save("container_recreate_compose_7928", r)
check(r.status_code == 409 and "update the stack" in r.text and "blender" in r.text and len(ran) == n, "a Compose container: 409, its stack, nothing started")
check(boss_ph.post(f"/api/mobile/v1/containers/{'e' * 64}/recreate", headers={"Idempotency-Key": "k-boss-000005"}).status_code == 404, "an unknown container: 404")
check(boss_ph.post("/api/mobile/v1/containers/nope/recreate", headers={"Idempotency-Key": "k-boss-000006"}).status_code == 400, "not an id: 400")
check(boss_ph.get("/api/mobile/v1/containers/jobs/0123456789abcdef").status_code == 404, "an unknown job: 404")
other = containers._new_job("pull", "Pull x", "boss")
check(boss_ph.get(f"/api/mobile/v1/containers/jobs/{other['id']}").status_code == 404, "only Recreate jobs")

import audit as A
rows = [json.loads(l) for l in open(A.LOG)] if hasattr(A, "LOG") and os.path.exists(str(A.LOG)) else []
src = open("mobilecontainers.py").read()
check('audit(user, request.client.host, "phone_container_recreate", target=row["name"][:100], ok=True, phone=ph.get("id", ""))' in src,
      "recorded in the audit log with the phone (and the worker records container_recreate, as on the web)")
doc = open("docs/mobile-api-v1.md").read()
check("POST /containers/{id}/recreate" in doc and "GET /containers/jobs/{job}" in doc and "- `recreate` (7.9.28)" in doc, "the contract, section 35")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
