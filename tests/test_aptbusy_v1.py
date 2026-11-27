"""Who is holding apt, on the phone (6.57.0): GET /api/mobile/v1/apt-busy, the same answer as the Software updates page, cleaned."""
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
boss, ops, eye = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234")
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
import mobileevents as E, alerts, reboot, store
# ---- fake machine state: the sweep reads alerts.scan(), reboot.info() and security_names()
M = {"alerts": [], "reboot": {"required": False, "days": None, "packages": []}, "sec": []}
alerts.scan = lambda: ({}, list(M["alerts"]), [])
reboot.info = lambda now=None: dict(M["reboot"])
E.security_names = lambda: list(M["sec"])
def al(id, sev, kind, title, **kw): return {"id": id, "severity": sev, "kind": kind, "title": title, "detail": kw.pop("detail", "d"), "link": "/x", **kw}
NGINX = al("unit:nginx.service", "critical", "unit", "nginx.service has failed", unit="nginx.service")
DISKW = al("disk:/", "warning", "disk", "/ is 88% full")
BKP = al("backup-failed", "critical", "backup", "The last backup failed")
def go(): E.sweep(force=True)
N = "/api/mobile/v1/notifications"
a = mk(boss, "Boss!pass123"); b = mk(ops, "Ops!pass1234"); ro = mk(boss, "Boss!pass123", ro=True, name="Look only"); v = mk(eye, "Eye!pass1234")

# ---- who is holding apt (6.57.0)
import aptbusy
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
P = "/api/mobile/v1/apt-busy"
ROWS = []
aptbusy.scan = lambda me=None: [dict(x) if isinstance(x, dict) else x for x in ROWS]
r = a.get(P); dd = r.json()["data"]
check(r.status_code == 200 and dd == {"free": True, "busy": []}, f"nothing using apt: {dd}")

ROWS[:] = [
    {"pid": 103, "program": "apt", "command": "apt install ./adminpanel/dist/adminpanel_6.52.0_all.deb", "user": "root", "started_by": "kofas", "tty": "pts/2",
     "seconds": 600, "locks": ["dpkg frontend", "dpkg", "downloads"], "kind": "stopped", "stopped": True,
     "hint": "It was paused (Ctrl+Z) in terminal pts/2 and keeps the lock while paused. In that terminal type fg, then answer it or press Ctrl+C."},
    {"pid": 300, "program": "apt-get", "command": "apt-get -y upgrade", "user": "root", "started_by": "", "tty": "", "seconds": 5, "locks": [], "kind": "panel", "stopped": False, "hint": "The panel's own update job."},
    {"pid": 4242, "program": "?", "command": "", "user": "?", "started_by": "?", "tty": "", "seconds": None, "locks": ["dpkg frontend", "/etc/shadow"], "kind": "hidden", "stopped": False, "hint": "h"},
    {"pid": 7, "program": "x" * 100, "command": "c" * 900, "user": "u" * 99, "started_by": 5, "tty": "t" * 40, "seconds": True, "locks": "dpkg", "kind": "busy", "stopped": "yes", "hint": "h" * 999, "secret": "no"},
    {"pid": "8", "kind": "busy"}, {"pid": 9, "kind": "exploding"}, "not a row",
]
r = a.get(P); dd = r.json()["data"]
check(r.status_code == 200 and dd["free"] is False, f"busy: {dd.get('free')}")
check([x["pid"] for x in dd["busy"]] == [103, 300, 4242, 7], f"good rows kept in order, bad ones left out: {[x['pid'] for x in dd['busy']]}")
check(dd["busy"][0] == ROWS[0], f"fields copied one by one: {dd['busy'][0]}")
check(dd["busy"][2]["locks"] == ["dpkg frontend"], "only apt's lock names pass")
odd = dd["busy"][3]
check(len(odd["program"]) == 32 and len(odd["command"]) == 160 and len(odd["user"]) == 32 and odd["started_by"] == "" and len(odd["tty"]) == 16
      and odd["seconds"] is None and odd["locks"] == [] and odd["stopped"] is False and len(odd["hint"]) == 300 and "secret" not in odd, f"odd values cleaned: {odd}")
save("apt_busy_657", r)
ROWS[:] = [ROWS[1]]
check(a.get(P).json()["data"]["free"] is True, "only the panel's own job: free")
ROWS[:] = [dict(ROWS[0], pid=i) for i in range(1, 40)]
check(len(a.get(P).json()["data"]["busy"]) == 16, "at most 16")
for who, ph in (("read-only", ro), ("operator", b), ("viewer", v)):
    check(ph.get(P).status_code == 200, f"a {who} phone may look")
check(a.post(P).status_code in (404, 405), "looking only: no POST")
caps = a.get("/api/mobile/v1/capabilities").json()["data"]
check(caps["features"].get("apt_busy") is True, "features.apt_busy")
print("\n".join(fails) if fails else "apt-busy v1 ok")
sys.exit(1 if fails else 0)
