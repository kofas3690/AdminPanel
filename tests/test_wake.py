"""Instant phone alerts through UnifiedPush (6.48.0): which addresses are accepted, when a phone is woken and with what."""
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

# ---- instant alerts through UnifiedPush (6.48.0)
import mobilewake as W, chatalerts, mobilemaint
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
SENT = []
RES = {"next": "ok"}
def fake_send(url, seq):
    SENT.append((url, seq)); return RES["next"]
W._send = fake_send
W.MIN_GAP = 0
D = N + "/devices"
EP = "https://ntfy.sh/upAbCdEfGh123456?up=1"

# addresses: only the ntfy app's server, https, a UnifiedPush topic
for bad, why in [("http://ntfy.sh/upAbCdEfGh123456?up=1", "https"), ("https://evil.example/upAbCdEfGh123456?up=1", "accepted only"),
                 ("https://ntfy.sh/up/../../x", "UnifiedPush"), ("https://ntfy.sh/upAbCdEfGh123456?up=1&x=2", "UnifiedPush"),
                 ("https://user:pw@ntfy.sh/upAbCdEfGh123456", "accepted only"), ("https://ntfy.sh:8443/upAbCdEfGh123456", "port"),
                 ("https://127.0.0.1/upAbCdEfGh123456", "accepted only"), ("https://ntfy.sh/short", "UnifiedPush"), (None, "not a push"),
                 ("https://ntfy.sh/upAbCdEf gh123456", "not a push")]:
    r = a.post(D, json={"provider": "unifiedpush", "platform": "android", "app_version": "0.38.0", "endpoint": bad})
    check(r.status_code == 400 and why in r.json()["error"]["message"], f"refused {bad}: {r.status_code} {r.text[:200]}")
check(a.post(D, json={"provider": "poll", "endpoint": EP}).status_code == 400, "an address with poll is refused")
check(boss.post(D, json={"provider": "unifiedpush", "endpoint": EP}).status_code == 400, "a browser cannot register an address")
check(W.check_endpoint("https://ntfy.sh/upAbCdEfGh123456") == "https://ntfy.sh/upAbCdEfGh123456", "no ?up=1 is fine too")

# a private push server set on the Alerts page: its own address (even http) is accepted, ntfy.sh still is
chatalerts.store["cfg"] = {**chatalerts.get(), "ntfy": {"enabled": True, "server": "http://push.lan:8080", "topic": "adminpanel-xxxxxxxxxxxxxxxx"}}
check(W.check_endpoint("http://push.lan:8080/upAbCdEfGh123456?up=1").startswith("http://push.lan:8080/"), "the private server's http address")
check(W.check_endpoint(EP) == EP, "ntfy.sh is still accepted")
try:
    W.check_endpoint("http://push.lan/upAbCdEfGh123456"); check(False, "another port on the private server")
except ValueError:
    pass
chatalerts.store["cfg"] = {**chatalerts.get(), "ntfy": {"enabled": False, "server": "https://ntfy.sh", "topic": ""}}

# registering: only events from now on wake it
go(); M["alerts"] = [NGINX]; go(); M["alerts"] = []; go()
r = a.post(D, json={"provider": "unifiedpush", "platform": "android", "app_version": "0.38.0", "endpoint": EP})
j = r.json()["data"]
check(r.status_code == 200 and j["provider"] == "unifiedpush" and j["push_server"] == "ntfy.sh" and "unifiedpush" in j["providers_available"], f"registered: {j}")
check(EP not in r.text, "the full address is not sent back")
save("notifications_device_unifiedpush", r)
check(W.any_registered(), "the panel knows a phone wants wake-ups")
check(W.deliver_once() == 0 and SENT == [], "nothing new: no wake-up")

# a new problem wakes it, with only the event number
M["alerts"] = [DISKW]; go()
latest = E.q("SELECT MAX(seq) FROM events")[0][0]
check(W._poke.is_set(), "a new event pokes the sender")
check(W.deliver_once() == 1 and SENT == [(EP, latest)], f"woken once with the newest number: {SENT}")
check(W.deliver_once() == 0 and len(SENT) == 1, "not woken twice for the same event")

# the app registers the same address again on every start: an event in between is not lost
M["alerts"] = [DISKW, al("disk:/home", "warning", "disk", "/home is 89% full")]; go()
a.post(D, json={"provider": "unifiedpush", "platform": "android", "app_version": "0.38.0", "endpoint": EP})
check(W.deliver_once() == 1 and len(SENT) == 2, "same address again keeps its place")
M["alerts"] = [DISKW]; go()

# its own level: Critical only
a.put(N + "/preferences", json={"min_severity": "critical"})
M["alerts"] = [DISKW, al("disk:/srv", "warning", "disk", "/srv is 90% full")]; go()
check(W.deliver_once() == 0 and len(SENT) == 2, "a warning does not wake a phone that wants critical only")
M["alerts"] = [DISKW, BKP]; go()
check(W.deliver_once() == 1 and len(SENT) == 3, "a critical one does")
a.put(N + "/preferences", json={"min_severity": "info"})

# a held alert (maintenance) wakes nothing
real = mobilemaint.muting; mobilemaint.muting = lambda now=None: True
M["alerts"] = [DISKW, BKP, al("disk:/var", "warning", "disk", "/var is 91% full")]; go()
mobilemaint.muting = real
check(W.deliver_once() == 0 and len(SENT) == 3, "held alerts do not wake the phone")

# a failed wake-up is tried again; a gone address falls back to the 15-minute check
RES["next"] = "retry"; M["alerts"] = [NGINX]; go()
check(W.deliver_once() == 0 and len(SENT) == 4, "a failed wake-up")
RES["next"] = "ok"
check(W.deliver_once() == 1 and len(SENT) == 5, "tried again and sent")
RES["next"] = "gone"; M["alerts"] = [NGINX, DISKW]; go()
W.deliver_once()
j = a.get(D + "/me").json()["data"]
check(j["provider"] == "poll" and j["push_server"] is None and not W.any_registered(), f"gone address dropped: {j}")
RES["next"] = "ok"

# a read-only phone and a viewer's phone can use it too (it only changes their own delivery)
for ph, who_ in ((ro, "read-only"), (v, "viewer")):
    r = ph.post(D, json={"provider": "unifiedpush", "platform": "android", "app_version": "0.38.0", "endpoint": "https://ntfy.sh/upZyXwVu98765432?up=1"})
    check(r.status_code == 200, f"{who_} phone registers: {r.status_code}")

# unpairing forgets the address
pid = E.q("SELECT owner FROM event_dev WHERE endpoint IS NOT NULL")[0][0]
E.forget(pid)
check(not E.q("SELECT 1 FROM event_dev WHERE owner=?", (pid,)), "forgotten with the phone")

# the contract says so
caps = a.get("/api/mobile/v1/capabilities").json()["data"]
check(caps["features"].get("instant_alerts") is True, "features.instant_alerts")

# the real sender: no redirects, the token only for the Alerts page's server
import urllib.request
seen = {}
class FakeResp:
    status = 201
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def read(self, n): return b"{}"
class FakeOpener:
    def __init__(self, handlers): seen["handlers"] = handlers
    def open(self, req, timeout): seen["req"] = req; return FakeResp()
real_build = urllib.request.build_opener
urllib.request.build_opener = lambda *h: FakeOpener(h)
import importlib; W2 = importlib.reload(W)
chatalerts._token = lambda name: "tk_secret_token_1234"
check(W2._send(EP, 7) == "ok" and json.loads(seen["req"].data) == {"v": 1, "seq": 7}, "the wake-up holds only the number")
check(W2._NoRedirect in seen["handlers"], "redirects are not followed")
chatalerts.store["cfg"] = {**chatalerts.get(), "ntfy": {"enabled": True, "server": "https://push.example.org", "topic": "adminpanel-xxxxxxxxxxxxxxxx"}}
W2._send(EP, 8)
check(seen["req"].get_header("Authorization") is None, "the ntfy token is not sent to ntfy.sh when the Alerts page uses another server")
W2._send("https://push.example.org/upAbCdEfGh123456?up=1", 9)
check(seen["req"].get_header("Authorization") == "Bearer tk_secret_token_1234", "the token goes to the Alerts page's own server")
urllib.request.build_opener = real_build

print("\n".join(fails) if fails else "wake ok")
sys.exit(1 if fails else 0)
