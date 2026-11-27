"""Disk health on the phone (6.55.0): the last SMART reading, looking only, cleaned field by field."""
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

# ---- disk health on the phone (6.55.0)
import smart
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
P = "/api/mobile/v1/disks"
smart._cache.update({"t": 0, "data": None})
r = a.get(P); d = r.json()["data"]
check(r.status_code == 200 and d["checked"] is None and d["disks"] == [], f"no reading yet: {d}")
called = []
real_read = smart.read; smart.read = lambda: called.append(1) or {}
a.get(P)
check(not called, "the phone never starts a reading")
smart.read = real_read

smart._cache.update({"t": 1795740000, "data": {"installed": True, "disks": [
    {"device": "nvme0n1", "model": "Samsung SSD 980 1TB", "kind": "nvme", "size": 1000204886016, "status": "ok", "reasons": [], "temp": 41, "hours": 5321, "cycles": 812, "wear": 7, "firmware": "2B4QFXO7", "serial": "S64DNX0SECRET"},
    {"device": "sda", "model": "WDC WD40EFRX", "kind": "hdd", "size": 4000787030016, "status": "failing", "reasons": ["The disk reports that it is failing its own health check.", "8 reallocated sectors."], "temp": 47, "hours": 41230, "cycles": 210, "wear": None},
    {"device": "sdb", "model": "", "kind": "disk", "size": 0, "status": "unavailable", "reasons": ["SMART is not available for this disk (usual for virtual and cloud disks)."], "temp": None, "hours": None, "cycles": None, "wear": None},
    {"device": "sdc", "model": "x" * 300, "kind": "floppy", "size": -5, "status": "melting", "reasons": ["r" * 500, 7, "ok"] + ["more"] * 10, "temp": "hot", "hours": True, "cycles": 10 ** 12, "wear": 999},
    "not a disk",
]}})
r = a.get(P); d = r.json()["data"]
check(r.status_code == 200 and d["installed"] is True and d["checked"] == 1795740000, f"the reading and when: {d.get('checked')}")
devs = [x["device"] for x in d["disks"]]
check(devs == ["nvme0n1", "sda", "sdb", "sdc"], f"every disk, a non-disk left out: {devs}")
n = d["disks"][0]
check(n == {"device": "nvme0n1", "model": "Samsung SSD 980 1TB", "kind": "nvme", "size": 1000204886016, "status": "ok", "reasons": [], "temp": 41, "hours": 5321, "cycles": 812, "wear": 7}, f"fields copied one by one, the serial and firmware not sent: {n}")
check("S64DNX0SECRET" not in r.text, "no serial number reaches the phone")
odd = d["disks"][3]
check(len(odd["model"]) == 80 and odd["kind"] == "disk" and odd["size"] == 0 and odd["status"] == "unavailable" and odd["temp"] is None and odd["hours"] is None and odd["cycles"] is None and odd["wear"] is None, f"odd values are cleaned, not passed on: {odd}")
check(len(odd["reasons"]) == 6 and len(odd["reasons"][0]) == 200 and 7 not in odd["reasons"], "reasons: text only, at most 6, each at most 200 characters")
check(d["counts"] == {"ok": 1, "warning": 0, "failing": 1, "asleep": 0, "unavailable": 2}, f"counts: {d['counts']}")
save("disks_655", r)
for who, ph in (("read-only", ro), ("operator", b), ("viewer", v)):
    check(ph.get(P).status_code == 200, f"a {who} phone may look")
check(a.post(P).status_code in (404, 405), "looking only: no POST")
caps = a.get("/api/mobile/v1/capabilities").json()["data"]
check(caps["features"].get("disk_health") is True, "features.disk_health")

# the alert now opens the screen
M["alerts"] = [al("smart:sda", "critical", "disk-health", "Disk sda is failing", detail="The disk reports that it is failing its own health check. Back up its data now.")]
go()
ev = [x for x in a.get(N + "?limit=100").json()["data"]["items"] if x["type"] == "disk_health"]
check(ev and (ev[0].get("deep_link") or {}).get("screen") == "disks" and ev[0]["target"] == {"kind": "host", "name": "sda"} and ev[0]["severity"] == "critical", f"the alert opens Disk health: {ev[:1]}")
print("\n".join(fails) if fails else "disks v1 ok")
sys.exit(1 if fails else 0)
