"""Stacks on the phone (6.89.0): the list (no compose file, with containers, updates, VPN addresses and automatic
updates), the log, deploy/update/down as jobs with an Idempotency-Key and the audit log, the job, and who may: an
administrator on a full phone only. Records fixtures for the app (*_689)."""
import os, sys, tempfile, json, time, threading, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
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

import compose, containers, vpnports, autoupdate, containericons
A_, B_, C_ = "a" * 64, "b" * 64, "c" * 64
LIST = {"installed": True, "compose": True, "base": "/srv/adminpanel-stacks", "stacks": [
    {"name": "blog", "status": "running(2)", "by": "boss", "saved": 1796200000, "path": "/srv/adminpanel-stacks/blog/compose.yaml", "vpn": [8086],
     "services": [{"service": "app", "image": "wordpress:latest", "ports": ["127.0.0.1:8086->80/tcp"]}, {"service": "db", "image": "mariadb:11", "ports": []}],
     "containers": [{"id": A_, "name": "blog-app-1", "service": "app", "state": "running", "status": "Up 2 hours", "image": "wordpress:latest"},
                    {"id": B_, "name": "blog-db-1", "service": "db", "state": "running", "status": "Up 2 hours", "image": "mariadb:11"}]},
    {"name": "git", "status": "", "by": "boss", "saved": 1796100000, "path": "/srv/adminpanel-stacks/git/compose.yaml", "vpn": [],
     "services": [{"service": "app", "image": "gitea/gitea:latest", "ports": ["3000->3000/tcp", "2222->22/tcp"]}], "containers": []}]}
LOG = ("app-1  | 2026-12-02T10:00:00.100000000Z WordPress ready\n"
       "db-1   | 2026-12-02T10:00:01.200000000Z mariadbd: ready for connections.\n")
ran = []
def fake_stacks_run(*a, text=None, timeout=120):
    ran.append(a)
    if a[0] == "list":
        return types.SimpleNamespace(stdout=json.dumps(LIST), returncode=0)
    if a[0] == "logs":
        return types.SimpleNamespace(stdout=LOG, returncode=0)
    if a[0] == "down":
        return types.SimpleNamespace(stdout=" Container blog-app-1  Removed\n Network blog_default  Removed\n", returncode=0)
    raise AssertionError(a)
compose.stacks_run = fake_stacks_run
containericons._load_catalog = lambda: {"wordpress", "mariadb", "gitea"}
import imageupdates
imageupdates.FILE.parent.mkdir(parents=True, exist_ok=True)
imageupdates.FILE.write_text(json.dumps({"checked": int(time.time()), "containers": {
    "blog-app-1": {"id": A_, "status": "update", "project": "blog", "ref": "wordpress:latest", "error": ""},
    "blog-db-1": {"id": B_, "status": "current", "project": "blog", "ref": "mariadb:11", "error": ""}}}))
vpnports.info = lambda: {"vpn": True, "address": "10.77.0.130", "ports": [{"port": 8086, "active": True}]}
autoupdate.store["cfg"] = {**autoupdate.DEFAULTS, "enabled": True, "stacks": ["blog"]}
autoupdate.store["state"] = {"last_day": "", "history": [], "held": {"s:git": {"remote": [], "t": 1, "why": "app stopped"}}}

# who may
caps = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]
check(caps(phone)["stacks_view"] and caps(phone)["stack_actions"], "an administrator on a full phone")
check(not caps(ro)["stacks_view"] and not caps(opp)["stacks_view"] and not caps(opp)["stack_actions"], "not a read-only phone, not an operator")
check(phone.get("/api/mobile/v1/capabilities").json()["data"]["features"]["stacks"] is True, "the feature")
for c in (ro, opp):
    check(c.get("/api/mobile/v1/stacks").status_code == 403 and c.get("/api/mobile/v1/stacks/blog/logs").status_code == 403
          and c.post("/api/mobile/v1/stacks/blog/action", json={"action": "down"}, headers={"Idempotency-Key": "k-12345678"}).status_code == 403, "refused for them")

# the list
r = phone.get("/api/mobile/v1/stacks"); fixturesave.save(FIX, "stacks_list_689", r)
data = r.json()["data"]
s = {x["name"]: x for x in data["stacks"]}
check(r.status_code == 200 and data["installed"] and data["compose"] and list(s) == ["blog", "git"], f"the list: {data}")
b, g = s["blog"], s["git"]
check(b["running"] == 2 and b["containers_total"] == 2 and b["updates"] == 1 and b["vpn"] == ["10.77.0.130:8086"] and b["auto_update"] and not b["auto_update_held"], f"blog: {b}")
check(b["containers"][0]["update"] == "update" and b["services"][0]["icon"] == "wordpress" and b["icon"] == "wordpress", "updates and logos")
check(g["status"] == "" and g["running"] == 0 and not g["auto_update"] and g["auto_update_held"] and g["vpn"] == [], f"git: {g}")
check("path" not in json.dumps(data) and "/srv/adminpanel-stacks" not in json.dumps(data), "no file path, no compose file")
vpnports.info = lambda: {"vpn": False, "address": "", "ports": []}
check(phone.get("/api/mobile/v1/stacks").json()["data"]["stacks"][0]["vpn"] == [], "no Quick VPN: no addresses")
vpnports.info = lambda: {"vpn": True, "address": "10.77.0.130", "ports": [{"port": 8086, "active": True}]}

# the log
r = phone.get("/api/mobile/v1/stacks/blog/logs?tail=100&since=1796200000"); fixturesave.save(FIX, "stack_logs_689", r)
lg = r.json()["data"]
check(lg["lines"][0].startswith("app-1  | 2026-12-02T10:00:00") and len(lg["lines"]) == 2 and lg["now"] > 0 and ("logs", "blog", "100", "1796200000") in ran, f"the log: {lg}")
check(phone.get("/api/mobile/v1/stacks/blog/logs?tail=5000").status_code == 400 and phone.get("/api/mobile/v1/stacks/Bad%20Name/logs").status_code == 400, "odd values refused")

# actions as jobs
started = []
def fake_up(j, name, ip):
    started.append(("deploy", name))
    containers._feed(j, " Container blog-app-1  Started")
    containers._finish(j, True)
def fake_update(j, name, ip):
    started.append(("update", name))
    containers._feed(j, "Looking for newer images...")
    containers._feed(j, "Could not download every image. Nothing was changed.")
    containers._finish(j, False, "Could not download every image. Nothing was changed.")
compose._up_worker, compose._update_worker = fake_up, fake_update
check(phone.post("/api/mobile/v1/stacks/blog/action", json={"action": "deploy"}).status_code == 400, "an Idempotency-Key is needed")
r = phone.post("/api/mobile/v1/stacks/blog/action", json={"action": "deploy"}, headers={"Idempotency-Key": "deploy-0001"}); fixturesave.save(FIX, "stack_action_689", r)
check(r.status_code == 202 and r.json()["data"]["action"] == "deploy", f"deploy: {r.text}")
jid = r.json()["data"]["job"]
r2 = phone.post("/api/mobile/v1/stacks/blog/action", json={"action": "deploy"}, headers={"Idempotency-Key": "deploy-0001"})
check(r2.json()["data"]["job"] == jid and r2.headers.get("Idempotent-Replay") == "true", "the same key: the same job, not a second deploy")
for _ in range(50):
    if containers.JOBS[jid]["status"] != "running":
        break
    time.sleep(0.05)
r = phone.get(f"/api/mobile/v1/stacks/jobs/{jid}"); fixturesave.save(FIX, "stack_job_done_689", r)
jd = r.json()["data"]
check(jd["status"] == "done" and jd["title"] == "Deploy stack blog" and "Started" in jd["lines"][0] and started == [("deploy", "blog")], f"the job: {jd}")
r = phone.post("/api/mobile/v1/stacks/blog/action", json={"action": "update"}, headers={"Idempotency-Key": "update-0001"})
jid2 = r.json()["data"]["job"]
for _ in range(50):
    if containers.JOBS[jid2]["status"] != "running":
        break
    time.sleep(0.05)
r = phone.get(f"/api/mobile/v1/stacks/jobs/{jid2}"); fixturesave.save(FIX, "stack_job_failed_689", r)
check(r.json()["data"]["status"] == "failed" and "Could not download" in r.json()["data"]["error"], "a failed job says why")
r = phone.post("/api/mobile/v1/stacks/blog/action", json={"action": "down"}, headers={"Idempotency-Key": "down-00001"})
jid3 = r.json()["data"]["job"]
for _ in range(50):
    if containers.JOBS[jid3]["status"] != "running":
        break
    time.sleep(0.05)
check(containers.JOBS[jid3]["status"] == "done" and ("down", "blog") in ran and "Removed" in " ".join(containers.JOBS[jid3]["lines"]), "take down")
check(phone.post("/api/mobile/v1/stacks/nope/action", json={"action": "deploy"}, headers={"Idempotency-Key": "nope-00001"}).status_code == 404, "an unknown stack")
check(phone.post("/api/mobile/v1/stacks/blog/action", json={"action": "delete"}, headers={"Idempotency-Key": "del-000001"}).status_code == 422, "no delete from a phone")
check(phone.get("/api/mobile/v1/stacks/jobs/nope").status_code == 404, "an unknown job")
pull = containers._new_job("pull", "Download x", "boss")
check(phone.get(f"/api/mobile/v1/stacks/jobs/{pull['id']}").status_code == 404, "only stack jobs")
import audit as A
ev = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event", "").startswith("phone_stack_")]
check([e["event"] for e in ev] == ["phone_stack_deploy", "phone_stack_update", "phone_stack_down"] and all(e.get("phone") for e in ev), f"audited with the phone: {ev}")
check("## 36. Stacks" in open("docs/mobile-api-v1.md").read() and "mobilestacks" in open("packaging/build.sh").read(), "documented and packaged")

print("stacks v1 ok" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
