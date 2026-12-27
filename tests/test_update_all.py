"""7.9.109: Update all on the app store's Installed tab. The plan: a newer build of its tag (as the automatic update does it,
with its holds), a stack with a newer image, a newer fix version (Change version); left out with why: not running, held,
a minor or major version only. Then one job, one at a time, a failure not stopping the others, sharing the automatic
update's lock and history. The real autoupdate.py with stand-ins for the helpers. Administrators on the web; on the phone
with templates and container_recreate (contract section 59). Fixtures for the app (update_all_plan_79109,
update_all_job_79109)."""
import os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from pathlib import Path
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import auth, containers, lsiocatalog, containerversions, dockerhub, paneladmin, mobile, mobilecontainers
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
paneladmin.check_totp = auth.check_totp
A, B, C, D, E = ("a" * 64, "b" * 64, "c" * 64, "d" * 64, "e" * 64)
ROWS = [
    {"id": A, "name": "jellyfin", "image": "lscr.io/linuxserver/jellyfin:latest", "state": "running", "status": "Up 2 days", "ports": "0.0.0.0:8096->8096/tcp", "project": "", "icon": "jellyfin", "update": "update"},
    {"id": B, "name": "web", "image": "grafana/grafana:11.2.0", "state": "running", "status": "Up", "ports": "127.0.0.1:8080->80/tcp, 0.0.0.0:8443->443/tcp", "project": "", "icon": "nginx", "update": ""},
    {"id": C, "name": "app", "image": "ghcr.io/me/app:1.0", "state": "exited", "status": "Exited (0)", "ports": "", "project": "", "icon": None, "update": ""},
    {"id": D, "name": "blog-db-1", "image": "postgres:16.4", "state": "running", "status": "Up", "ports": "", "project": "blog", "icon": None, "update": "update"},
    {"id": "9" * 64, "name": "old", "image": "redis:7.4.1", "state": "exited", "status": "Exited (0)", "ports": "", "project": "", "icon": None, "update": "update"},
    {"id": E, "name": "sonarr", "image": "lscr.io/linuxserver/sonarr:4.0.11", "state": "running", "status": "Up", "ports": "", "project": "", "icon": None, "update": ""},
]
state = {"rows": ROWS}
containers.listing = lambda user=None: {"installed": True, "running": True, "containers": state["rows"]}
lsiocatalog.templates = lambda: ([{"id": "sonarr", "title": "Sonarr", "category": "Media", "image": "lscr.io/linuxserver/sonarr:latest",
                                   "about": "Finds and downloads TV shows.", "docs": "", "source": "lsio", "ports": [], "volumes": [], "env": []}], {"count": 1})
mobilecontainers._vpn = lambda: {}
asked = []
dockerhub.fetch = lambda path: asked.append(path) or {"results": [], "next": None}
import threading
import autoupdate, imageupdates, updatemaint
RES = {"checked": int(time.time()), "containers": {
    "jellyfin": {"status": "update", "remote": "sha256:" + "1" * 64}, "blog-db-1": {"status": "update", "remote": "sha256:" + "3" * 64, "project": "blog"},
    "old": {"status": "update", "remote": "sha256:" + "4" * 64}}}
imageupdates.results = lambda: RES
imageupdates.run_check = lambda who: None
imageupdates.forget = lambda names=(), project=None: None
updatemaint.begin = lambda source, minutes: None
updatemaint.finish = lambda source: None
gate = threading.Event()
calls = []
roll = {"jellyfin": True}
def fake_helper(cmd, *args, timeout=1800):
    calls.append((cmd.rsplit("-", 1)[-1], args[1]))
    gate.wait(20)
    if args[1] == A and roll["jellyfin"]:
        return 4, ["Pulling...", "ROLLED BACK: the new container did not stay up"]
    return 0, ["done"]
autoupdate._helper = fake_helper
def fake_worker(j, cid, name, ip, verb="recreate", tag=None):
    calls.append(("version", name, tag))
    containers._finish(j, True, "", {"id": "f" * 64, "unchanged": False})
containers._recreate_worker = fake_worker
containerversions._tags["grafana/grafana"] = (time.time(), [("11.2.1", True, "2026-12-01"), ("11.3.0", True, "")])
containerversions._tags["linuxserver/sonarr"] = (time.time(), [("4.1.0", True, "2026-12-01")])
from app import app
def login(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    check(c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200, f"{u} signed in")
    return c
boss, op = login("boss", "Boss!pass123"), login("op", "Op!pass12345")
check(op.get("/api/containers/templates/update-all").status_code == 403, "an operator cannot see the plan")
check(op.post("/api/containers/templates/update-all", json={"keys": ["c:jellyfin"]}).status_code == 403, "nor start one")

p = boss.get("/api/containers/templates/update-all").json()
how = {a["key"]: (a["how"], a["tag"]) for a in p["apps"]}
check(how == {"c:jellyfin": ("build", "latest"), "s:blog": ("stack", ""), "c:web": ("version", "11.2.1")}, f"the plan: {how}")
sk = {a["key"]: a["why"] for a in p["skipped"]}
check(set(sk) == {"c:old", "c:sonarr"} and "not running" in sk["c:old"] and "4.1.0" in sk["c:sonarr"], f"left out, with why: {sk}")
a = {x["key"]: x for x in p["apps"]}
check(a["c:jellyfin"]["title"] == "Jellyfin" and a["c:jellyfin"]["id"] == A and a["s:blog"]["title"] == "Stack blog" and a["c:web"]["id"] == B, "titles and ids")
check(p["job"] == "" and p["checked"] == RES["checked"], "no job yet; when the images were checked")
for bad, why in (({"keys": []}, "no keys"), ({"keys": ["x"]}, "not a key"), ({"keys": ["c:a b"]}, "a space"), ({"keys": ["c:web"], "all": True}, "an extra field"),
                 ({"keys": ["c:web"] * 31}, "too many")):
    check(boss.post("/api/containers/templates/update-all", json=bad).status_code in (400, 422), f"refused: {why}")
check(boss.post("/api/containers/templates/update-all", json={"keys": ["c:old", "c:sonarr", "c:app"]}).status_code == 409, "apps with no update now: 409")

r = boss.post("/api/containers/templates/update-all", json={"keys": ["c:jellyfin", "s:blog", "c:web", "c:old"]})
jid = r.json().get("job", "")
check(r.status_code == 200 and jid, f"started: {r.status_code}")
time.sleep(0.3)
check(boss.post("/api/containers/templates/update-all", json={"keys": ["c:web"]}).status_code == 409, "one at a time")
autoupdate.store["cfg"] = {**autoupdate.DEFAULTS, "containers": ["jellyfin"]}
check(boss.post("/api/containers/autoupdate/run").status_code == 409, "the automatic update waits for it (one lock)")
pr = autoupdate.progress()
check(pr.get("on") and pr.get("total") == 3 and pr.get("all"), f"the automatic update's progress shows it: {pr.get('on')} {pr.get('total')}")
check(boss.get("/api/containers/templates/update-all").json()["job"] == jid, "the plan says one is running")
v = boss.get(f"/api/containers/templates/update-all/{jid}").json()
check(v["status"] == "running" and v["current"] == {"step": 1, "of": 3, "name": "jellyfin"}, f"running, step 1 of 3: {v.get('current')}")
gate.set()
for _ in range(100):
    v = boss.get(f"/api/containers/templates/update-all/{jid}").json()
    if v["status"] != "running":
        break
    time.sleep(0.1)
check(calls == [("docker", A), ("stacks", "blog"), ("version", "web", "11.2.1")], f"one at a time, as planned: {calls}")
st = {x["key"]: x for x in v["steps"]}
check(v["status"] == "failed" and "1 of 3" in v["error"] and not st["c:jellyfin"]["ok"] and st["c:jellyfin"]["rolled_back"]
      and st["s:blog"]["ok"] and st["c:web"]["ok"], f"a put-back app does not stop the others: {v['status']} {v['error']}")
check("did not stay up" in st["c:jellyfin"]["error"] and any("jellyfin: put back as it was" in x for x in v["lines"]), "it says why")
check(not autoupdate._run["on"] and not autoupdate.progress()["on"], "the lock is let go")
stt = autoupdate.state()
check("c:jellyfin" in stt["held"] and any(h["kind"] == "skip" and h["name"] == "old" for h in stt["history"])
      and any(h.get("tag") == "11.2.1" and h["name"] == "web" for h in stt["history"]), "held, and in the automatic update's history")
p = boss.get("/api/containers/templates/update-all").json()
check("c:jellyfin" not in {a["key"] for a in p["apps"]} and "Held" in {a["key"]: a["why"] for a in p["skipped"]}.get("c:jellyfin", ""), "held now: left out")
check(boss.get("/api/containers/jobs/" + jid).json()["status"] == "failed", "the web page follows it as any job")
check(boss.get("/api/containers/templates/update-all/" + "0" * 16).status_code == 404, "no such job: 404")

held = containers._new_job("update-all", "held", "boss")
for i in range(25):
    containers._finish(containers._new_job("recreate", f"r{i}", "boss"), True)
check(held["id"] in containers.JOBS, "a running job is kept when twenty newer ones end")
containers._finish(held, True)

# the phone
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
def pair(c, pw, ro=False):
    jj = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": "P", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver").post("/api/mobile/pair", json={"code": jj["code"], "device": "Pixel"}).json()["token"]
    return {"Authorization": f"Bearer {t}"}
phone = TestClient(app, base_url="https://testserver")
hb, hr, ho = pair(boss, "Boss!pass123"), pair(boss, "Boss!pass123", True), pair(op, "Op!pass12345")
check(phone.get("/api/mobile/v1/capabilities", headers=hb).json()["data"]["features"]["store_update_all"] is True, "the feature")
import fixturesave
r = phone.get("/api/mobile/v1/templates/update-all", headers=hb)
check(r.status_code == 200 and {a["key"] for a in r.json()["data"]["apps"]} == {"s:blog", "c:web"} and r.json()["data"]["job"] == "", f"the phone sees the plan: {r.status_code}")
fixturesave.save(os.environ.get("FIXDIR", d), "update_all_plan_79109", r)
for h, who in ((hr, "a read-only phone"), (ho, "an operator's phone")):
    check(phone.get("/api/mobile/v1/templates/update-all", headers=h).status_code == 403, f"{who} cannot see it")
    check(phone.post("/api/mobile/v1/templates/update-all", headers={**h, "Idempotency-Key": "key-" + who[:5].replace(" ", "-")}, json={"keys": ["c:web"]}).status_code == 403, f"{who} cannot start it")
calls.clear()
r = phone.post("/api/mobile/v1/templates/update-all", headers={**hb, "Idempotency-Key": "update-all-1"}, json={"keys": ["s:blog", "c:web"]})
check(r.status_code == 202, f"the phone starts it: {r.status_code} {r.text[:200]}")
pj = r.json()["data"]["job"]
r2 = phone.post("/api/mobile/v1/templates/update-all", headers={**hb, "Idempotency-Key": "update-all-1"}, json={"keys": ["s:blog", "c:web"]})
check(r2.status_code == 202 and r2.json()["data"]["job"] == pj, "the same key: the same job, not a second one")
for _ in range(100):
    r = phone.get(f"/api/mobile/v1/templates/update-all/{pj}", headers=hb)
    if r.json()["data"]["status"] != "running":
        break
    time.sleep(0.1)
check(r.json()["data"]["status"] == "done" and len(r.json()["data"]["steps"]) == 2 and len(calls) == 2, f"done: {r.json()['data']['status']} {calls}")
fixturesave.save(os.environ.get("FIXDIR", d), "update_all_job_79109", r)
check(phone.get(f"/api/mobile/v1/templates/update-all/{pj}", headers=hr).status_code == 403, "a read-only phone cannot follow it")
check(phone.get("/api/mobile/v1/templates/update-all/nope", headers=hb).status_code == 404, "no such job")
check(phone.get("/api/mobile/v1/containers/update-all", headers=hb).status_code == 200, "section 35's progress still answers")

html, js = open("static/containers.html").read(), open("static/page/containers.js").read()
check('"/api/containers/templates/update-all"' in js and "Update all…" in js and "keys: p.apps.map" in js and ".updbar" in html, "the Update all button")
print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
