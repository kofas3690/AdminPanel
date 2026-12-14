"""7.9.33: Update all on the phone. POST /api/mobile/v1/containers/update-all (container_update_all: administrators on a
full phone; Idempotency-Key) runs the automatic update now for every container and stack with a newer image, each
watched and rolled back if it does not stay up; GET /containers/update-all is its progress. The real run (autoupdate.py)
with stand-ins for the helpers. Fixtures for app 0.61.0."""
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



import time, containers, autoupdate, imageupdates
A_, B_, C_, D_ = "a" * 64, "b" * 64, "c" * 64, "d" * 64
LIST = [{"id": A_, "name": "jellyfin", "image": "lscr.io/linuxserver/jellyfin", "state": "running", "status": "Up", "ports": "", "project": "", "health": ""},
        {"id": B_, "name": "web", "image": "nginx", "state": "running", "status": "Up", "ports": "", "project": "", "health": ""},
        {"id": C_, "name": "blender-blender-1", "image": "lscr.io/linuxserver/blender", "state": "running", "status": "Up", "ports": "", "project": "blender", "health": ""},
        {"id": D_, "name": "old", "image": "redis", "state": "exited", "status": "Exited", "ports": "", "project": "", "health": ""}]
RES = {"checked": int(time.time()), "containers": {
    "jellyfin": {"status": "update", "remote": "sha256:" + "1" * 64}, "web": {"status": "update", "remote": "sha256:" + "2" * 64},
    "blender-blender-1": {"status": "update", "remote": "sha256:" + "3" * 64, "project": "blender"},
    "old": {"status": "update", "remote": "sha256:" + "4" * 64}}}
results = {"r": RES}
imageupdates.results = lambda: results["r"]
checks = []
imageupdates.run_check = lambda who: checks.append(who)
imageupdates.forget = lambda names=(), project=None: None
class R:
    def __init__(self, out): self.stdout = out
containers.run = lambda *a, timeout=100: R(json.dumps({"installed": True, "running": True, "containers": LIST}))
gate = {"wait": 0.0}
helped = []
def fake_helper(cmd, *args, timeout=1800):
    helped.append((cmd.rsplit("/", 1)[-1],) + args)
    time.sleep(gate["wait"])
    if args[1] == B_:
        return 4, ["Watching the new container for 90 seconds...", "ROLLED BACK: it stopped 12 seconds after it started (exit code 1)"]
    return 0, ["Done."]
autoupdate._helper = fake_helper
events = []
import mobileevents
mobileevents.emit = lambda *a, **k: events.append(a)

boss_ph, ops_ph, eye_ph, ro_ph = mk(boss, "Boss!pass123"), mk(ops, "Ops!pass1234"), mk(eye, "Eye!pass1234"), mk(boss, "Boss!pass123", ro=True, name="RO")
cap = boss_ph.get("/api/mobile/v1/capabilities"); save("capabilities_container_update_all_7933", cap)
check(cap.json()["data"]["features"]["container_update_all"] is True and cap.json()["data"]["capabilities"]["container_update_all"] is True, "the feature; an administrator may")
r = eye_ph.get("/api/mobile/v1/containers/update-all"); save("container_update_all_none_7933", r)
check(r.status_code == 200 and r.json()["data"] == {"on": False, "started": 0}, f"before any run: {r.text[:200]}")
for c, who in ((ops_ph, "operator"), (eye_ph, "viewer"), (ro_ph, "read-only phone")):
    check(c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["container_update_all"] is False, f"a {who} may not")
    check(c.post("/api/mobile/v1/containers/update-all", headers={"Idempotency-Key": "k-no-0000001"}).status_code == 403 and not helped, f"a {who}: 403, nothing ran")
check(boss_ph.post("/api/mobile/v1/containers/update-all").status_code == 400, "no Idempotency-Key: 400")

results["r"] = {}
r = boss_ph.post("/api/mobile/v1/containers/update-all", headers={"Idempotency-Key": "k-boss-0000001"}); save("container_update_all_nocheck_7933", r)
check(r.status_code == 409 and "Check now first" in r.text and not helped, "no recent check: 409, nothing ran")
results["r"] = {"checked": int(time.time()), "containers": {"web": {"status": "current"}}}
r = boss_ph.post("/api/mobile/v1/containers/update-all", headers={"Idempotency-Key": "k-boss-0000002"}); save("container_update_all_nothing_7933", r)
check(r.status_code == 400 and "No container or stack has a newer image" in r.text, "nothing newer: 400")
results["r"] = RES

gate["wait"] = 0.3
st0 = autoupdate.state()["last_day"]
r = boss_ph.post("/api/mobile/v1/containers/update-all", headers={"Idempotency-Key": "k-boss-0000003"}); save("container_update_all_started_7933", r)
d = r.json()["data"]
check(r.status_code == 202 and d["started"] > 0 and d["all"] is True and d["containers"] == ["jellyfin", "old", "web"] and d["stacks"] == ["blender"],
      f"started: every container and stack with a newer image: {r.text[:300]}")
r2 = boss_ph.post("/api/mobile/v1/containers/update-all", headers={"Idempotency-Key": "k-boss-0000003"})
check(r2.status_code == 202 and r2.headers.get("Idempotent-Replay") == "true", "the same key: the same answer, not a second run")
time.sleep(0.15)
r = eye_ph.get("/api/mobile/v1/containers/update-all"); save("container_update_all_running_7933", r)
p = r.json()["data"]
check(p["on"] is True and p["all"] is True and p["by"] == "boss" and p["total"] == 3 and p["current"].startswith(("container ", "stack ")),
      f"while it runs: what now, of how many: {p}")
check([s["name"] for s in p["skipped"]] == ["old"] and "not running" in p["skipped"][0]["why"], f"a stopped container is skipped, with why: {p['skipped']}")
r3 = boss_ph.post("/api/mobile/v1/containers/update-all", headers={"Idempotency-Key": "k-boss-0000004"})
check(r3.status_code == 409 and "going on already" in r3.text, "a second one while it runs: 409")
check(autoupdate.run_once("system") is None, "the daily run waits for it (one lock)")
for _ in range(100):
    p = eye_ph.get("/api/mobile/v1/containers/update-all").json()["data"]
    if not p["on"]:
        break
    time.sleep(0.1)
r = eye_ph.get("/api/mobile/v1/containers/update-all"); save("container_update_all_done_7933", r)
p = r.json()["data"]
by = {x["name"]: x for x in p["done"]}
check(p["on"] is False and p["ended"] >= p["started"] and p["current"] == "" and [x["name"] for x in p["done"]] == ["jellyfin", "web", "blender"],
      f"ended: each in order: {p}")
check(by["jellyfin"]["ok"] is True and by["blender"]["ok"] is True and by["web"]["ok"] is False and by["web"]["rolled_back"] is True
      and "stopped 12 seconds" in by["web"]["why"], "one rolled back, with why; the others updated")
check([h[0] for h in helped] == ["adminpanel-docker", "adminpanel-docker", "adminpanel-stacks"] and helped[0][1:3] == ("autoupdate", A_) and helped[2][1:3] == ("autoupdate", "blender"),
      f"the watching helpers, as the daily run: {helped}")
check(not checks, "the last check was used, the registries were not asked again")
check(autoupdate.state()["last_day"] == st0, "it does not count as the day's automatic run")
check("c:web" in autoupdate.state()["held"], "the rolled-back one is held, as after the daily run")
check([e[2] for e in events if e[0] == "container_auto_updated"] == ["jellyfin was updated", "blender was updated"], f"events say updated, not automatically: {events}")
helped.clear()
gate["wait"] = 0
r = boss_ph.post("/api/mobile/v1/containers/update-all", headers={"Idempotency-Key": "k-boss-0000005"})
for _ in range(100):
    if not eye_ph.get("/api/mobile/v1/containers/update-all").json()["data"]["on"]:
        break
    time.sleep(0.05)
p = eye_ph.get("/api/mobile/v1/containers/update-all").json()["data"]
check("web" in [s["name"] for s in p["skipped"]] and "held" in [s["why"] for s in p["skipped"] if s["name"] == "web"][0] and B_ not in [h[2] for h in helped],
      f"again: the held one is skipped, with why: {p['skipped']}")
src = open("mobilecontainers.py").read()
check('"phone_container_update_all"' in src and '"container_update_all" if all_now' in open("autoupdate.py").read(), "the audit log: the start with the phone, and each update")
doc = open("docs/mobile-api-v1.md").read()
check("POST /containers/update-all" in doc and "- `update-all` (7.9.33)" in doc, "the contract, section 35")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
