import os, sys, tempfile, json, time, re
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth, roles
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "boss2": {"hash": ph.hash("Boss2!pass123"), "totp": sec},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile, ipallow
paneladmin.check_totp = auth.check_totp
# a throw-away certificate to fingerprint
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
fp = os.popen(f"openssl x509 -in {d}/c.pem -noout -fingerprint -sha256").read().split("=")[1].strip().replace(":", "")
from app import app
def web(u, p, ip="203.0.113.7"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text; return c
boss, ops, eye, boss2 = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234"), web("boss2", "Boss2!pass123")
def start(c, pw, name="Pixel", ro=False):
    r = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": name, "read_only": ro}); return r
def phone_client(token, ip="198.51.100.9"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 5555)); c.headers.update({"Authorization": "Bearer " + token}); return c
def pair(code, ip="198.51.100.9"):
    return TestClient(app, base_url="https://testserver", client=(ip, 5555)).post("/api/mobile/pair", json={"code": code, "device": "Pixel 8"})
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    open(f"{FIX}/{name}.json", "w").write(json.dumps({"status": r.status_code, "request_id_header": r.headers.get("x-request-id"), "body": r.json()}, indent=1, sort_keys=True))
def mk(c, pw, ro=False, name="Pixel"):
    j = start(c, pw, name=name, ro=ro).json(); return phone_client(pair(j["code"]).json()["token"])

# ---- software from the phone (6.47.0): fake apt underneath, real routes, roles, phone tokens and approvals above
import subprocess, packages, updates, mobilepackages as MP, mobileapprovals as AP
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
APT = {"helper": [], "helper_rc": 0, "helper_err": ""}
SEARCH = "htop - interactive processes viewer\nbtop - modern resource monitor\nnot a line\nBAD_NAME - nope\n"
DPKG = "htop\t3.3.0-4\tinstalled\tno\toptional\tinteractive processes viewer\nbash\t5.2-6\tinstalled\tyes\trequired\tGNU Bourne Again SHell\n"
PLAN_INSTALL = "NOTE: This is only a simulation!\nInst libnl-3-200 (3.7.0-0.3 Ubuntu:26.04/main [amd64])\nInst btop (1.3.0-1 Ubuntu:26.04/universe [amd64])\nConf btop (1.3.0-1)\nAfter this operation, 1,024 kB of additional disk space will be used.\n"
def fake_run(args, timeout=60):
    if args[0] == packages.APT_CACHE:
        return subprocess.CompletedProcess(args, 0, SEARCH, "")
    if args[0] == packages.DPKG_QUERY:
        return subprocess.CompletedProcess(args, 0, DPKG, "")
    if args[0] == packages.APT_GET:
        if args[-1] == "nosuchpkg":
            return subprocess.CompletedProcess(args, 100, "", "E: Unable to locate package nosuchpkg\n")
        return subprocess.CompletedProcess(args, 0, PLAN_INSTALL, "")
    if args[0] == updates.SUDO:
        APT["helper"].append(args[3:])
        return subprocess.CompletedProcess(args, APT["helper_rc"], "", APT["helper_err"])
    raise AssertionError(args)
packages.run = fake_run
JOB = {"n": 0}
def fake_read(name):
    return f"170000000{JOB['n']}" if name == "apt-job.id" else ""
updates.read = fake_read

BOSS, RO, OPS = mk(boss, "Boss!pass123"), mk(boss, "Boss!pass123", ro=True, name="RO"), mk(ops, "Ops!pass1234", name="Ops")
V = "/api/mobile/v1"
caps = lambda c: c.get(V + "/capabilities").json()["data"]
check(caps(BOSS)["features"]["packages"] is True, "the feature is announced")
check(caps(BOSS)["capabilities"]["packages_change"] is False, "off by default, even for an administrator")

# searching: everyone who may look
for nm, c in (("boss", BOSS), ("ro", RO), ("ops", OPS)):
    r = c.get(V + "/packages?q=monitor")
    check(r.status_code == 200, f"{nm} can search: {r.status_code} {r.text[:120]}")
r = BOSS.get(V + "/packages?q=monitor"); save("packages_search_647", r); j = r.json()["data"]
check([x["name"] for x in j["results"]] == ["btop", "htop"] or [x["name"] for x in j["results"]] == ["htop", "btop"], f"results: {j['results']}")
check(next(x for x in j["results"] if x["name"] == "htop")["installed"] is True and next(x for x in j["results"] if x["name"] == "htop")["version"] == "3.3.0-4", "installed ones say so")
check(BOSS.get(V + "/packages?q=" + "x").status_code == 400 and BOSS.get(V + "/packages?q=a%3Brm").status_code == 400, "bad searches are refused")

# off: no plan, no change
r = BOSS.get(V + "/packages/plan?action=install&name=btop")
check(r.status_code == 403 and "switched off" in r.json()["error"]["message"], f"plan refused while off: {r.text[:200]}")
r = BOSS.post(V + "/packages/run", json={"action": "install", "name": "btop"}, headers={"Idempotency-Key": "k-00000001"})
check(r.status_code == 403 and APT["helper"] == [], "change refused while off, nothing run")

# the switch: administrators in the web panel only
check(ops.put("/api/packages/phone", json={"enabled": True}).status_code == 403, "an operator cannot switch it on")
check(BOSS.put("/api/packages/phone", json={"enabled": True}).status_code == 403 and BOSS.get("/api/packages/phone").status_code == 403, "a phone cannot see or flip the switch")
r = boss.put("/api/packages/phone", json={"enabled": True})
check(r.status_code == 200 and r.json()["enabled"] is True, f"an administrator switches it on in the web panel: {r.text}")
check(caps(BOSS)["capabilities"]["packages_change"] is True, "now an administrator's full phone may change software")
check(caps(RO)["capabilities"]["packages_change"] is False and caps(OPS)["capabilities"]["packages_change"] is False, "a read-only phone and an operator's phone still may not")
check(RO.get(V + "/packages/plan?action=install&name=btop").status_code == 403 and OPS.post(V + "/packages/run", json={"action": "install", "name": "btop"}, headers={"Idempotency-Key": "k-00000002"}).status_code == 403,
      "and the server refuses them, not only the app")

# the plan: apt's own dry run
r = BOSS.get(V + "/packages/plan?action=install&name=btop"); save("packages_plan_647", r); j = r.json()["data"]
check(r.status_code == 200 and j["add"] == ["libnl-3-200", "btop"] and j["remove"] == [] and "1,024 kB" in j["size"], f"plan: {j}")
r = BOSS.get(V + "/packages/plan?action=install&name=nosuchpkg")
check(r.status_code == 400 and "Unable to locate" in r.json()["error"]["message"], "apt's own refusal is passed on")
check(BOSS.get(V + "/packages/plan?action=install&name=Bad%20Name").status_code == 400 and BOSS.get(V + "/packages/plan?action=purge&name=btop").status_code == 422, "bad names and actions are refused")

# the change
r = BOSS.post(V + "/packages/run", json={"action": "install", "name": "btop"})
check(r.status_code == 400 and "Idempotency-Key" in r.json()["error"]["message"] and APT["helper"] == [], "an Idempotency-Key is required")
JOB["n"] = 1
r = BOSS.post(V + "/packages/run", json={"action": "install", "name": "btop"}, headers={"Idempotency-Key": "k-10000001"}); save("packages_run_647", r)
check(r.status_code == 202 and r.json()["data"]["id"] == "1700000001" and r.json()["data"]["job"] == "/api/updates/job" and APT["helper"] == [["install", "btop"]], f"started through the root helper: {r.text} {APT['helper']}")
r2 = BOSS.post(V + "/packages/run", json={"action": "install", "name": "btop"}, headers={"Idempotency-Key": "k-10000001"})
check(r2.status_code == 202 and r2.headers.get("idempotent-replay") == "true" and len(APT["helper"]) == 1, "a retry with the same key starts nothing new")
check(BOSS.post(V + "/packages/run", json={"action": "remove", "name": "btop"}, headers={"Idempotency-Key": "k-10000001"}).status_code == 409, "the same key for something else is refused")
APT["helper_rc"], APT["helper_err"] = 4, "Removing sudo is not allowed: the machine needs it"
r = BOSS.post(V + "/packages/run", json={"action": "remove", "name": "sudo"}, headers={"Idempotency-Key": "k-10000002"})
check(r.status_code == 400 and "needs it" in r.json()["error"]["message"], f"the helper's refusal reaches the phone: {r.text[:200]}")
APT["helper_rc"], APT["helper_err"] = 3, ""
r = BOSS.post(V + "/packages/run", json={"action": "install", "name": "htop"}, headers={"Idempotency-Key": "k-10000003"})
check(r.status_code == 409 and "already running" in r.json()["error"]["message"], "one job at a time")
APT["helper_rc"] = 0
r = BOSS.post(V + "/packages/run", json={"action": "install", "name": "htop"}, headers={"Idempotency-Key": "k-10000003"})
check(r.status_code == 202, "a failure is not remembered: the same key retries for real")
audit = open(os.path.join(d, "audit.log")).read()
check('"apt_phone"' in audit and '"apt_phone_refused"' in audit and '"packages_phone"' in audit, "the switch, the changes and the refusals are audited")

# a second administrator's approval for updates switches it off on the phone
AP.q("INSERT OR REPLACE INTO approval_policy (action, required) VALUES ('updates_install', 1)")
check(caps(BOSS)["capabilities"]["packages_change"] is False, "approval rule on: the phone may not change software")
r = BOSS.post(V + "/packages/run", json={"action": "install", "name": "btop"}, headers={"Idempotency-Key": "k-20000001"})
check(r.status_code == 403 and "approval" in r.json()["error"]["message"], f"and the server says why: {r.text[:200]}")
check(boss.get("/api/packages/phone").json() == {"enabled": True, "approval_on": True}, "the web page says the switch is on but blocked")
AP.q("INSERT OR REPLACE INTO approval_policy (action, required) VALUES ('updates_install', 0)")
boss.put("/api/packages/phone", json={"enabled": False})
check(caps(BOSS)["capabilities"]["packages_change"] is False, "switched off again")
r = BOSS.get(V + "/capabilities"); save("capabilities_packages_647", r)

# an unreadable switch is "off"
real = MP.store._conn
class Broken:
    def execute(self, *a): raise RuntimeError("db gone")
    def commit(self): pass
MP.store._conn = Broken()
check(MP.enabled() is False, "an unreadable switch reads as off")
MP.store._conn = real

page = open("static/page/packages.js").read() + open("static/packages.html").read()
check('id="phonepkg"' in page and '"/api/packages/phone"' in page, "the web Packages page has the switch")
print("\n".join(fails) if fails else "packages v1 ok")
sys.exit(1 if fails else 0)
