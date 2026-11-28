"""Is a newer AdminPanel out? (6.51.0): apt and GitHub asked, the newest wins, the right command, one alert per version, the GitHub switch, roles, and the phone call."""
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

# ---- is a newer AdminPanel out? (6.51.0)
import json as J, subprocess as SP, urllib.request as UR
import updatecheck as U, mobileevents as EV
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
U.own_version = lambda: "6.50.0"
POL = {"out": "adminpanel:\n  Installed: 6.50.0\n  Candidate: 6.50.0\n  Version table:\n *** 6.50.0 500\n        100 /var/lib/dpkg/status\n"}
real_run = SP.run
def fake_run(args, **kw):
    if args[:3] == ["apt-cache", "policy", "adminpanel"]:
        return SP.CompletedProcess(args, 0, POL["out"], "")
    return real_run(args, **kw)
U.subprocess.run = fake_run
GH = {"status": 200, "body": {"tag_name": "v6.50.0", "html_url": "https://github.com/kofas3690/AdminPanel/releases/tag/v6.50.0", "published_at": "2026-11-26T20:00:00Z"}, "calls": 0, "url": None, "redir": None}
class Resp:
    def __init__(s, b): s.b = b; s.status = 200
    def __enter__(s): return s
    def __exit__(s, *a): pass
    def read(s, n): return s.b[:n]
class Opener:
    def __init__(s, handlers): GH["redir"] = U._NoRedirect in handlers
    def open(s, req, timeout):
        GH["calls"] += 1; GH["url"] = req.full_url; GH.setdefault("urls", set()).add(req.full_url)
        if GH["status"] == "down": raise OSError("no route")
        if GH["status"] != 200: raise U.urllib.error.HTTPError(req.full_url, GH["status"], "x", {}, None)
        return Resp(GH["body"] if isinstance(GH["body"], bytes) else J.dumps(GH["body"]).encode())
UR.build_opener = lambda *h: Opener(h)
U.MIN_GAP = 0
S = "/api/selfupdate"

# nothing newer
r = boss.post(S + "/check"); d = r.json()
check(r.status_code == 200 and d["newer"] is False and d["current"] == "6.50.0" and d["github_version"] == "6.50.0", f"up to date: {d}")
check(GH["urls"] == {"https://api.github.com/repos/kofas3690/AdminPanel/releases/latest", "https://api.github.com/repos/kofas3690/AdminPanel/releases?per_page=10"} and GH["redir"],
      f"only the two fixed addresses (6.59.0: the list of releases too), no redirects: {GH.get('urls')}")
check(not EV.q("SELECT 1 FROM events WHERE type='panel_update'"), "no alert when up to date")

# GitHub has a newer one, apt does not know it (no repository): download command
GH["body"] = {**GH["body"], "tag_name": "v6.51.0", "html_url": "https://github.com/kofas3690/AdminPanel/releases/tag/v6.51.0"}
d = boss.post(S + "/check").json()
check(d["newer"] and d["latest"] == "6.51.0" and d["source"] == "github" and d["url"].endswith("/tag/v6.51.0"), f"newer on GitHub: {d}")
check("releases/download/v6.51.0/adminpanel_6.51.0_all.deb" in d["how"] and "sudo apt install ./adminpanel_6.51.0_all.deb" in d["how"] and not d["apt_repository"], "how: download and install")
ev = EV.q("SELECT severity, title, screen FROM events WHERE type='panel_update'")
check(ev == [("info", "AdminPanel 6.51.0 is available", "updates")], f"one info alert for the phone: {ev}")
boss.post(S + "/check")
check(len(EV.q("SELECT 1 FROM events WHERE type='panel_update'")) == 1, "announced once, not every check")
check(eye.get(S).json()["latest"] == "6.51.0", "a viewer sees it")

# apt with the repository knows a newer one: apt upgrade, and the newest of the two wins
POL["out"] = ("adminpanel:\n  Installed: 6.50.0\n  Candidate: 6.52.0\n  Version table:\n     6.52.0 500\n        500 https://kofas3690.github.io/apt stable/main all Packages\n"
              " *** 6.50.0 100\n        100 /var/lib/dpkg/status\n")
d = boss.post(S + "/check").json()
check(d["latest"] == "6.52.0" and d["source"] == "apt" and d["how"].startswith("sudo apt update && sudo apt upgrade") and d["apt_repository"], f"apt: {d}")
check(len(EV.q("SELECT 1 FROM events WHERE type='panel_update'")) == 2, "a newer version again: a new alert")
POL["out"] = POL["out"].replace("Candidate: 6.52.0", "Candidate: 6.50.0").replace("     6.52.0 500", "     6.50.0 500")
d = boss.post(S + "/check").json()
check(d["latest"] == "6.51.0" and d["source"] == "github" and d["how"].startswith("sudo apt update && sudo apt upgrade"), f"repository added but lists old: apt update && upgrade: {d}")

# what GitHub says is checked
for bad in ("6.53.0; rm -rf /", "latest", "v6.53", "v6.53.0-rc1", 7):
    GH["body"] = {"tag_name": bad, "html_url": "https://github.com/kofas3690/AdminPanel/releases/tag/x"}
    d = boss.post(S + "/check").json()
    check(d["github_version"] == "" and "no version number" in d["github_error"], f"odd tag ignored: {bad!r}")
GH["body"] = {"tag_name": "v6.53.0", "html_url": "https://evil.example/phish"}
d = boss.post(S + "/check").json()
check(d["latest"] == "6.53.0" and d["url"] == "https://github.com/kofas3690/AdminPanel/releases", f"a foreign link is replaced by the releases page: {d['url']}")
GH["body"] = b"x" * (U.MAX_BYTES + 10)
check("too large" in boss.post(S + "/check").json()["github_error"], "a huge answer is refused")
GH["status"] = 404
check("no release yet" in boss.post(S + "/check").json()["github_error"], "no release: says so")
GH["status"] = "down"
d = boss.post(S + "/check").json()
check("Could not reach GitHub" in d["github_error"] and d["newer"] is False, f"offline: says so, and nothing newer: {d}")
GH["status"] = 200

# the switch: GitHub not asked; apt still read
calls = GH["calls"]
r = boss.put(S + "/settings", json={"enabled": False})
d = boss.post(S + "/check").json()
check(r.status_code == 200 and GH["calls"] == calls and d["github_off"] and not d["enabled"], "switched off: GitHub is not asked")
boss.put(S + "/settings", json={"enabled": True})

# roles and limits
check(ops.post(S + "/check").status_code == 403 and eye.post(S + "/check").status_code == 403, "only administrators press Check now")
check(ops.put(S + "/settings", json={"enabled": False}).status_code == 403, "only administrators switch GitHub off")
check(TestClient(app, base_url="https://testserver").get(S).status_code == 401, "signed out: 401")
U.MIN_GAP = 30; U._last_manual[0] = 0; boss.post(S + "/check")
check(boss.post(S + "/check").status_code == 429, "Check now at most every 30 seconds")

# the phone
r = a.get("/api/mobile/v1/panel-update"); d = r.json()["data"]
check(r.status_code == 200 and set(d) == {"current", "latest", "newer", "source", "url", "how", "checked", "host", "can_update", "needs_approval", "run"}, f"phone call: {d}")
check(v.get("/api/mobile/v1/panel-update").status_code == 200, "a viewer's phone may look")
check(a.post(S + "/check").status_code in (401, 403), "a phone cannot press Check now")
save("panel_update", r)
check(a.get("/api/mobile/v1/capabilities").json()["data"]["features"].get("panel_update") is True, "features.panel_update")

# the pages
js = open("static/page/selfupdate.js").read(); up = open("static/updates.html").read(); ix = open("static/index.html").read()
check('id="panelupd"' in ix and "selfupdate.js" in ix and 'id="panel"' in up and 'id="selfcheck"' in up and 'id="selfgh"' in up, "the pages have their parts")
check("innerHTML" not in js and "textContent" in js, "the page puts text in as text")

print("\n".join(fails) if fails else "selfupdate ok")
sys.exit(1 if fails else 0)
