"""7.9.57: the Hang guard on the phone (the web's 7.9.48). GET /hangguard says how the last boot ended and the state of
the three protections; POST /hangguard/{item} {on} and POST /hangguard/recommended change them (hangguard_manage: admin
on a full phone; Idempotency-Key). features.hangguard. Fixtures for the app (0.70.0)."""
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
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)


import subprocess, time
from fastapi import HTTPException
import hangguard, sysctl, mobileapi
now = int(time.time())
proc = tempfile.mkdtemp(); hangguard.PROC = proc
def kset(k, v):
    p = os.path.join(proc, k.replace(".", "/")); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(f"{v}\n")
for k in hangguard.RESTART:
    kset(k, 0)
S = {"journal": {"kept": False, "storage": "auto", "ours": False, "size": ""},
     "earlyoom": {"installed": True, "active": False, "enabled": False, "ours": False},
     "memory_mb": 940, "swap_mb": 0, "watchdog": {"device": False, "runtime": ""}, "boot": now - 3600, "made_dir": False,
     "last_boot": {"known": True, "boots": 4, "start": now - 90000, "end": now - 4000, "clean": False,
                   "signs": [{"t": now - 4100 - i, "kind": "memory", "m": "Out of memory: Killed process 812 (python3) " + "x" * 400, "u": "kernel"} for i in range(14)]
                            + [{"t": now - 4050, "kind": "lockup", "m": "watchdog: BUG: soft lockup - CPU#0 stuck for 22s!", "u": "kernel"}]}}
helper_calls = []
def fake_helper(*a):
    helper_calls.append(a)
    if a == ("status",):
        return subprocess.CompletedProcess(a, 0, json.dumps(S), "")
    if a[0] == "earlyoom":
        if not S["earlyoom"]["installed"]:
            raise HTTPException(400, "earlyoom is not installed")
        S["earlyoom"]["active"] = a[1] == "on"
    if a[0] == "journal":
        S["journal"].update(kept=a[1] == "on", size="24.0MB" if a[1] == "on" else "")
    return subprocess.CompletedProcess(a, 0, "ok\n", "")
hangguard.run = fake_helper
def fake_sysctl(*a):
    if a[0] == "set":
        kset(a[1], a[2])
    return subprocess.CompletedProcess(a, 0, "ok\n", "")
sysctl.run = fake_sysctl

boss_ph, eye_ph = mk(boss, "Boss!pass123"), mk(eye, "Eye!pass1234")
ops_ph = mk(ops, "Ops!pass1234")
ro_ph = mk(boss, "Boss!pass123", ro=True, name="Tablet")
check(mobileapi.FEATURES.get("hangguard") is True, "features.hangguard")
caps = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]
check(caps(boss_ph).get("hangguard_manage") is True and not caps(ops_ph).get("hangguard_manage") and not caps(ro_ph).get("hangguard_manage"),
      "hangguard_manage: an administrator on a full phone only")

r = eye_ph.get("/api/mobile/v1/hangguard")
save("hangguard_stopped_7957", r)
v = r.json().get("data", {})
lb = v.get("last_boot", {})
check(r.status_code == 200 and lb["known"] and not lb["clean"] and lb["end"] == now - 4000 and lb["kinds"] == ["memory", "lockup"], f"a viewer reads it: {str(v)[:300]}")
check(lb["title"] == "The server stopped without shutting down" and "ran out of memory" in lb["detail"], "the verdict in words")
check(len(lb["signs"]) == 10 and all(len(s["m"]) <= 300 for s in lb["signs"]) and lb["signs"][-1]["kind"] == "lockup", "the newest 10 signs, each at most 300 characters")
ids = [p["id"] for p in v["protections"]]
check(ids == ["earlyoom", "restart", "journal"] and not any(p["on"] for p in v["protections"]) and v["todo"] == ids, "three protections, all off, all to do")
check(v["memory_mb"] == 940 and v["swap_mb"] == 0 and v["watchdog"] == {"device": False, "runtime": ""}, "memory, swap and the watchdog")

for c, who in ((eye_ph, "a viewer"), (ops_ph, "an operator"), (ro_ph, "a read-only phone")):
    r = c.post("/api/mobile/v1/hangguard/earlyoom", json={"on": True}, headers={"Idempotency-Key": "hg-no-000000001"})
    check(r.status_code == 403, f"{who} cannot switch: {r.status_code}")
r = boss_ph.post("/api/mobile/v1/hangguard/earlyoom", json={"on": True})
check(r.status_code == 400 and "Idempotency-Key" in r.text, "a switch needs an Idempotency-Key")
r = boss_ph.post("/api/mobile/v1/hangguard/swap", json={"on": True}, headers={"Idempotency-Key": "hg-bad-00000001"})
check(r.status_code == 404, "an unknown protection: 404")

r = boss_ph.post("/api/mobile/v1/hangguard/earlyoom", json={"on": True}, headers={"Idempotency-Key": "hg-eo-000000001"})
save("hangguard_earlyoom_on_7957", r)
v = r.json().get("data", {})
check(r.status_code == 200 and v["protections"][0]["on"] and v["todo"] == ["restart", "journal"], f"earlyoom on, and the answer is the new state: {r.text[:200]}")
n = len(helper_calls)
r = boss_ph.post("/api/mobile/v1/hangguard/earlyoom", json={"on": True}, headers={"Idempotency-Key": "hg-eo-000000001"})
check(r.status_code == 200 and r.headers.get("Idempotent-Replay") == "true" and len(helper_calls) == n, "the same key again replays, without running the helper")

r = boss_ph.post("/api/mobile/v1/hangguard/recommended", headers={"Idempotency-Key": "hg-all-00000001"})
save("hangguard_all_on_7957", r)
v = r.json().get("data", {})
check(r.status_code == 200 and all(p["on"] for p in v["protections"]) and v["todo"] == [], f"turn on everything recommended: {r.text[:200]}")
check(hangguard.kernel("kernel.panic") == 10 and hangguard.kernel("kernel.panic_on_oops") == 1 and hangguard.kernel("kernel.softlockup_panic") == 1, "the three kernel settings are set")
check(v["protections"][2]["note"] == "Now 24.0MB on disk.", "the journal's size")

r = boss_ph.post("/api/mobile/v1/hangguard/restart", json={"on": False}, headers={"Idempotency-Key": "hg-rs-000000001"})
check(r.status_code == 200 and not r.json()["data"]["protections"][1]["on"] and hangguard.kernel("kernel.panic") == 0, "restart after a crash: off")

S["earlyoom"].update(installed=False, active=False)
r = boss_ph.post("/api/mobile/v1/hangguard/recommended", headers={"Idempotency-Key": "hg-all-00000002"})
v = r.json().get("data", {})
check(r.status_code == 200 and v["protections"][1]["on"] and not v["protections"][0]["available"] and "sudo apt install earlyoom" in v["protections"][0]["note"]
      and v["todo"] == [], "earlyoom not installed: everything else is turned on, and it says how to install it")

S["last_boot"] = {"known": True, "boots": 5, "start": now - 9000, "end": now - 3700, "clean": True, "signs": []}
r = eye_ph.get("/api/mobile/v1/hangguard")
hangguard._cache["v"] = None
r = eye_ph.get("/api/mobile/v1/hangguard")
save("hangguard_clean_7957", r)
lb = r.json()["data"]["last_boot"]
check(lb["clean"] and lb["title"] == "" and lb["signs"] == [] and lb["kinds"] == [], "a clean shutdown: no verdict")

import mobileevents
check(mobileevents.classify({"kind": "hang", "id": f"hang-{now - 4000}"}) == ("server_stopped", "host", None, "hangguard", None),
      "the alert after a boot that stopped: type server_stopped, opens the phone's Hang guard")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
