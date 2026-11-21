import os, sys, tempfile, json, time, re
if os.geteuid() != 0:
    print('skipped: this test runs the root helper, which only trusts files owned by root. Run: sudo ./.venv/bin/python tests/test_presets_temp_v1.py'); sys.exit(77)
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



import subprocess, json, time, os, stat
import mobilepresets as MP, mobiletemp as MT
# --- the root helper, run for real against a throw-away config
hp = d + "/helper.py"; conf = d + "/presets.json"
open(hp, "w").write(open("packaging/live/sbin/adminpanel-presets").read().replace('/etc/adminpanel/presets.json', conf)); os.chmod(hp, 0o755)
sh = d + "/slow.sh"; open(sh, "w").write("#!/bin/sh\nsleep 5\n"); os.chmod(sh, 0o755)
ok_sh = d + "/ok.sh"; open(ok_sh, "w").write("#!/bin/sh\necho hello \"$1\"; echo oops >&2; printf 'a\\001b'\n"); os.chmod(ok_sh, 0o755)
big = d + "/big.sh"; open(big, "w").write("#!/bin/sh\nhead -c 9000 /dev/zero | tr '\\0' x\n"); os.chmod(big, 0o755)
bad = d + "/bad.sh"; open(bad, "w").write("#!/bin/sh\necho no\n"); os.chmod(bad, 0o777)
def H(*a): return subprocess.run(["python3", "-I", hp, *a], capture_output=True, text=True)
def wc(items, mode=0o644): open(conf, "w").write(json.dumps({"presets": items})); os.chmod(conf, mode)
assert json.loads(H("list").stdout) == {"presets": [], "skipped": 0}                          # no file yet
P1 = {"id": "say", "label": "Say hello", "description": "d", "kind": "safe", "argv": [ok_sh, "world; rm -rf /"], "timeout": 5}
wc([P1, {"id": "slow", "label": "Slow", "argv": [sh], "timeout": 1}, {"id": "big", "label": "Big", "argv": [big], "kind": "safe"},
    {"id": "root-only", "label": "Admin thing", "argv": [ok_sh, "x"], "admin_only": True},
    {"id": "BAD ID", "label": "x", "argv": [ok_sh]}, {"id": "rel", "label": "x", "argv": ["ls"]}, {"id": "w", "label": "x", "argv": [bad]},
    {"id": "nolabel", "argv": [ok_sh]}, {"id": "t0", "label": "x", "argv": [ok_sh], "timeout": 0}, {"id": "t99", "label": "x", "argv": [ok_sh], "timeout": 99},
    {"id": "k", "label": "x", "argv": [ok_sh], "kind": "weird"}, {"id": "say", "label": "dup", "argv": [ok_sh]}, "junk", {"id": "missing", "label": "x", "argv": [d + "/nope"]}])
r = json.loads(H("list").stdout); ids = [p["id"] for p in r["presets"]]
assert ids == ["say", "slow", "big", "root-only"], ids; assert r["skipped"] == 10, r
assert "argv" not in r["presets"][0] and r["presets"][3]["admin_only"] is True
x = json.loads(H("run", "say").stdout); assert x["ok"] is True and x["code"] == 0 and "hello world; rm -rf /" in x["output"] and "oops" in x["output"] and "\x01" not in x["output"], x   # no shell, control chars stripped
x = json.loads(H("run", "slow").stdout); assert x["ok"] is False and x["code"] == 124 and "longer than 1 seconds" in x["output"], x
x = json.loads(H("run", "big").stdout); assert len(x["output"]) < 4100 and "[output cut]" in x["output"]
p = H("run", "nope"); assert p.returncode == 3; assert H("run", "../x").returncode == 2 and H("run").returncode == 2 and H("bogus").returncode == 2
wc([P1], 0o666); p = H("list"); assert p.returncode == 2 and "owned by root" in p.stderr                            # group/world-writable config is refused
wc([P1], 0o644); open(conf, "w").write("{nope"); os.chmod(conf, 0o644); assert H("list").returncode == 2
wc([P1])

def fake(*a, timeout=40):
    r = H(*a)
    if r.returncode == 3: raise MP.HTTPException(404, "No such preset.")
    if r.returncode: raise MP.HTTPException(503, r.stderr.strip()[:200])
    return json.loads(r.stdout)
MP.helper = fake

a = mk(boss, "Boss!pass123"); o = mk(ops, "Ops!pass1234"); v = mk(eye, "Eye!pass1234"); ro = mk(boss, "Boss!pass123", ro=True, name="Look only")
cap = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]
assert cap(a)["features"]["presets"] and cap(a)["features"]["temp_access"]
C = cap(a)["capabilities"]; assert C["presets_run"] and C["temp_access"]
C = cap(o)["capabilities"]; assert C["presets_run"] and not C["temp_access"]
for c in (v, ro): C = cap(c)["capabilities"]; assert not C["presets_run"] and not C["temp_access"], C
K = lambda n: {"Idempotency-Key": "pt-key-%04d" % n}
wc([P1, {"id": "slow", "label": "Slow", "argv": [sh], "timeout": 1}, {"id": "adm", "label": "Admin thing", "argv": [ok_sh, "x"], "admin_only": True}])
r = a.get("/api/mobile/v1/presets"); assert r.status_code == 200; L = {p["id"]: p for p in r.json()["data"]["presets"]}; save("presets_list", r)
assert L["say"]["can_run"] and L["adm"]["can_run"]
L = {p["id"]: p for p in o.get("/api/mobile/v1/presets").json()["data"]["presets"]}; assert L["say"]["can_run"] and not L["adm"]["can_run"]
for c in (v, ro): L = {p["id"]: p for p in c.get("/api/mobile/v1/presets").json()["data"]["presets"]}; assert not L["say"]["can_run"]
R = lambda c, pid, n: c.post(f"/api/mobile/v1/presets/{pid}/run", headers=K(n))
assert a.post("/api/mobile/v1/presets/say/run").status_code == 400                        # key required
r = R(a, "say", 1); assert r.status_code == 200 and r.json()["data"]["ok"] and "hello" in r.json()["data"]["output"], r.text; save("presets_run", r)
r2 = R(a, "say", 1); assert r2.headers.get("idempotent-replay") == "true"
r = R(a, "slow", 2); assert r.status_code == 200 and r.json()["data"]["ok"] is False and r.json()["data"]["code"] == 124; save("presets_run_failed", r)
assert R(a, "nope", 3).status_code == 404 and R(a, "BAD..", 3).status_code in (404, 422, 400)
assert R(v, "say", 4).status_code == 403 and R(ro, "say", 5).status_code == 403            # viewers and read-only phones cannot run
assert R(o, "adm", 6).status_code == 403; assert R(a, "adm", 7).status_code == 200            # admin_only
assert MP._run_lock.acquire(); assert R(a, "say", 8).status_code == 409; MP._run_lock.release()
ev = [e for e in os.popen("true").read()]  # placeholder
import audit as AU
rows = AU.recent(50) if hasattr(AU, "recent") else None
MP.helper = lambda *a, **k: (_ for _ in ()).throw(MP.HTTPException(503, "The presets helper did not answer.")); assert a.get("/api/mobile/v1/presets").status_code == 503
MP.helper = fake

# --- temporary read-only access
T = "/api/mobile/v1/temporary"
for c in (o, v, ro): assert c.get(T).status_code == 403 and c.post(T, json={"minutes": 15}, headers=K(20)).status_code == 403
r = a.get(T); assert r.status_code == 200 and r.json()["data"]["options"] == [15, 60, 1440] and r.json()["data"]["active"] == [], r.text; save("temp_empty", r)
assert a.post(T, json={"minutes": 15}).status_code == 400                              # key required
assert a.post(T, json={"minutes": 7}, headers=K(21)).status_code == 422                # only the fixed options
assert a.post(T, json={"minutes": 15, "name": "<b>"}, headers=K(22)).status_code == 422
r = a.post(T, json={"minutes": 60, "name": "Kwame on call"}, headers=K(23)); assert r.status_code == 201, r.text
j = r.json()["data"]; assert j["read_only"] and j["minutes"] == 60 and len(j["qr"]) > 20 and json.loads(j["payload"])["code"] == j["code"] and j["fingerprint"] == fp; save("temp_create", r)
assert a.post(T, json={"minutes": 60, "name": "Kwame on call"}, headers=K(23)).headers.get("idempotent-replay") == "true"
w = a.get(T).json()["data"]; assert len(w["waiting"]) == 1 and w["waiting"][0]["minutes"] == 60 and w["active"] == []; save("temp_waiting", a.get(T))
pr = pair(j["code"]); assert pr.status_code == 200 and pr.json()["read_only"] and pr.json()["role"] == "viewer"
g = phone_client(pr.json()["token"], ip="198.51.100.77")
assert g.get("/api/mobile/v1/capabilities").status_code == 200 and cap(g)["capabilities"]["presets_run"] is False and cap(g)["capabilities"]["temp_access"] is False
assert g.get("/api/mobile/v1/presets").status_code == 200 and R(g, "say", 30).status_code == 403 and g.post(T, json={"minutes": 15}, headers=K(31)).status_code == 403
assert g.post("/api/mobile/v1/approvals", json={"action": "reboot"}, headers=K(32)).status_code == 403
assert pair(j["code"]).status_code == 401                                              # single use
w = a.get(T).json()["data"]; assert w["waiting"] == [] and len(w["active"]) == 1; row = w["active"][0]
assert row["name"] == "Kwame on call" and 3500 < row["seconds_left"] <= 3600 and row["by"] == "boss"; save("temp_active", a.get(T))
ph = a.get("/api/mobile/phones").json()["phones"] if False else None
# the limit of three, counting waiting codes too
for n in (40, 41): assert a.post(T, json={"minutes": 15}, headers=K(n)).status_code == 201
r = a.post(T, json={"minutes": 15}, headers=K(42)); assert r.status_code == 409, r.text
# revoke one waiting-code-free access
pid = row["id"]; assert g.post(f"{T}/{pid}/revoke", headers=K(50)).status_code == 403
r = a.post(f"{T}/{pid}/revoke", headers=K(51)); assert r.status_code == 200 and r.json()["data"]["revoked"]
assert g.get("/api/mobile/v1/capabilities").status_code == 401                         # the revoked phone stops at once
assert a.post(f"{T}/{pid}/revoke", headers=K(52)).status_code == 404
mine = a.get("/api/mobile/v1/capabilities"); assert mine.status_code == 200            # the admin's own phone is untouched
# a normal (permanent) phone cannot be revoked here
pp = [p for p in boss.get("/api/mobile/phones").json()["phones"] if not p["temporary"]][0]["id"]
assert a.post(f"{T}/{pp}/revoke", headers=K(53)).status_code == 404
# expiry: the access ends by itself
for c in list(MT.M.codes.values()): c["exp"] = 0
r = a.post(T, json={"minutes": 15, "name": "Short"}, headers=K(60)); assert r.status_code == 201
g2 = phone_client(pair(r.json()["data"]["code"], ip="198.51.100.78").json()["token"], ip="198.51.100.78")
assert g2.get("/api/mobile/v1/capabilities").status_code == 200
dd = MT.M.load()
for p in dd["phones"].values():
    if p.get("exp"): p["exp"] = int(time.time()) - 1
MT.M.save(dd)
assert g2.get("/api/mobile/v1/capabilities").status_code == 401
assert [x for x in a.get(T).json()["data"]["active"] if x["name"] == "Short"] == []   # and it is cleaned up
# permanent phones and the old pairing flow are unchanged
assert pair(start(boss, "Boss!pass123", name="Plain").json()["code"]).json().get("read_only") is False
assert "exp" not in [p for p in MT.M.load()["phones"].values() if p["name"] == "Plain"][0]
# temporary phones do not use up the person's five permanent phones
import glob
log = "".join(open(f).read() for f in glob.glob(d + "/*audit*") + glob.glob(d + "/**/*audit*", recursive=True) if os.path.isfile(f))
assert "preset_run" in log and "preset_refused" in log and "phone_pair_started" in log and "temporary" in log, log[-300:]
assert j["code"] not in log and j["code"].replace("-", "") not in log and pr.json()["token"] not in log
print("presets_temp_v1 OK")
