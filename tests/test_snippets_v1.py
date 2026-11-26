"""Terminal snippets on the phone (6.54.0): look and copy only, for an administrator on a full phone."""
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

# ---- Terminal snippets on the phone (6.54.0): look and copy only, an administrator on a full phone, their own
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
P = "/api/mobile/v1/snippets"
r = a.get(P)
check(r.status_code == 200 and r.json()["data"] == {"snippets": [], "max": 30}, f"empty: {r.text[:200]}")
boss.post("/api/terminal/snippets", json={"name": "Disk use", "cmd": "df -h /"})
boss.post("/api/terminal/snippets", json={"name": "Nginx log", "cmd": "sudo tail -n 50 /var/log/nginx/error.log"})
r = a.get(P); d = r.json()["data"]
check([(x["name"], x["cmd"]) for x in d["snippets"]] == [("Disk use", "df -h /"), ("Nginx log", "sudo tail -n 50 /var/log/nginx/error.log")], f"the admin's phone sees their snippets: {d}")
check(set(d["snippets"][0]) == {"id", "name", "cmd"}, "only id, name and command")
save("snippets", r)
for who, ph in (("read-only", ro), ("operator", b), ("viewer", v)):
    r = ph.get(P)
    check(r.status_code == 403, f"a {who} phone cannot see snippets: {r.status_code}")
caps = a.get("/api/mobile/v1/capabilities").json()["data"]
check(caps["capabilities"]["snippets"] is True and caps["features"]["snippets"] is True, "capability and feature")
check(ro.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["snippets"] is False, "not on a read-only phone")
for m in ("post", "put", "delete"):
    r = getattr(a, m)(P if m == "post" else P + "/x", **({"json": {"name": "a", "cmd": "b"}} if m != "delete" else {}))
    check(r.status_code in (404, 405), f"the phone cannot change snippets ({m}): {r.status_code}")
check(a.get("/api/terminal/snippets").status_code in (401, 403), "and cannot use the web panel's snippet calls")
print("\n".join(fails) if fails else "snippets v1 ok")
sys.exit(1 if fails else 0)
