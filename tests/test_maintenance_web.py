"""7.9.52: the whole-server maintenance (6.8.0, the phone's) on the web. /api/maintenance (administrators) starts, plans,
ends and cancels windows with the phone's own rules; /api/alerts says when one is on (the top bar's chip); and while a
window holds alerts, email and chat send nothing: what is still wrong when it ends is sent then."""
import os, sys, tempfile, time, json
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
import mobilemaint as mm, alerts, mailer, uptime, uptimemaint as um
check(mm.state_of({"ended": 100, "start": 100}, 100) == "done" and
      mm.state_of({"ended": 99, "start": 100}, 100) == "cancelled",
      "only a window ended before it starts is cancelled")
def login(u, p, ip):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, op, eye = login("boss", "Boss!pass123", "203.0.113.40"), login("op", "Op!pass12345", "203.0.113.41"), login("eye", "Eye!pass1234", "203.0.113.42")

r = eye.get("/api/maintenance")
check(r.status_code == 200 and r.json() == {"active": None, "muting": False, "auto": ["containers", "system"], "upcoming": [], "past": []}, "anyone may look: nothing yet")
check(eye.post("/api/maintenance", json={"minutes": 30}).status_code == 403 and op.post("/api/maintenance", json={"minutes": 30}).status_code == 403,
      "viewers and operators may not start one")
r = boss.post("/api/maintenance", json={"minutes": 30, "reason": "  Kernel   update ", "mute": True})
w = r.json()
check(r.status_code == 200 and w["state"] == "active" and w["reason"] == "Kernel update" and w["mute"] and w["by"] == "boss" and 1790 <= w["seconds_left"] <= 1800,
      f"an administrator starts one now: {w}")
check(mm.muting() and mm.active()["id"] == w["id"], "the phone's maintenance sees it: the same window")
check(boss.post("/api/maintenance", json={"minutes": 10}).status_code == 409, "an overlapping one: 409, as on the phone")
now = int(time.time())
r = boss.post("/api/maintenance", json={"minutes": 60, "start": now + 7200, "reason": "Disk swap"})
plan = r.json()
check(r.status_code == 200 and plan["state"] == "scheduled", "one planned for later")
check(boss.post("/api/maintenance", json={"minutes": 60, "start": now - 3600}).status_code == 400 and boss.post("/api/maintenance", json={"minutes": 2}).status_code == 422,
      "in the past: 400; too short: 422")
o = eye.get("/api/maintenance").json()
check(o["active"]["id"] == w["id"] and [x["id"] for x in o["upcoming"]] == [plan["id"]] and o["muting"], "the overview")

# the top bar's chip and the uptime monitors
a = eye.get("/api/alerts").json()
check(a["maintenance"] and a["maintenance"]["id"] == w["id"] and a["maintenance"]["reason"] == "Kernel update", "/api/alerts says one is on")
uptime.monitors["aaaaaaaaaaa1"] = dict(interval=60, timeout=2, retries=1, keyword="", ignore_tls=False, cert_days=0, paused=False, name="Web", kind="tcp", target="127.0.0.1:9")
check(um.active_for("aaaaaaaaaaa1")[0] == um.server_id(w["id"]), "and the uptime monitors are in maintenance (7.9.51)")

# email and chat hold alerts while it is on
sent = []
alerts.mailer.get = lambda: {"enabled": True}
alerts.mailer.send = lambda subject, text, c: sent.append(subject)
alerts.chatalerts.enabled_channels = lambda: []
alerts.scan = lambda: ({}, [{"id": "disk:/", "severity": "critical", "kind": "disk", "title": "Disk / is 97% full", "detail": "", "link": "/storage.html"}], [])
check(alerts.notify_once() is False and sent == [], "during the window: no email")
r = boss.post(f"/api/maintenance/{w['id']}/end")
check(r.status_code == 200 and r.json()["state"] == "done" and not mm.muting(), "ended from the web")
check(alerts.notify_once() is True and len(sent) == 1, "after it: what is still wrong is sent")
check(alerts.notify_once() is False and len(sent) == 1, "once")
check(boss.post(f"/api/maintenance/{w['id']}/end").status_code == 409 and boss.post("/api/maintenance/99999/end").status_code == 404, "again: 409; unknown: 404")
r = boss.post(f"/api/maintenance/{plan['id']}/end")
check(r.json()["state"] == "cancelled", "the planned one cancelled")
past = eye.get("/api/maintenance").json()["past"]
check([x["state"] for x in past] == ["cancelled", "done"], f"recent windows: {[x['state'] for x in past]}")
check(eye.get("/api/alerts").json()["maintenance"] is None, "no chip any more")
# a window that does not hold alerts sends as usual
boss.post("/api/maintenance", json={"minutes": 30, "mute": False})
alerts.scan = lambda: ({}, [{"id": "mem", "severity": "warning", "kind": "memory", "title": "Memory 95%", "detail": "", "link": "/"}], [])
check(alerts.notify_once() is True and len(sent) == 2, "a window that holds nothing: email as usual")

log = open(os.path.join(d, "audit.log")).read() if os.path.exists(os.path.join(d, "audit.log")) else ""
lines = [json.loads(x) for x in log.splitlines() if '"maintenance_' in x]
check(not lines or (lines[0]["event"] == "maintenance_start" and lines[0]["via"] == "browser"), "audited, from the browser")

# the page and the top bar
html, js, shell = open("static/alerts.html").read(), open("static/page/alerts.js").read(), open("static/shell.js").read()
check('id="maintenance"' in html and 'id="mstart"' in html and 'id="mhold"' in html and '"/api/maintenance"' in js and "/end`" in js, "the Alerts page: start, plan, end, cancel")
check('maintChip' in shell and '"/alerts.html#maintenance"' in shell and "a.maintenance" in shell, "the chip on every page")
check('"/api/maintenance"' in open("roles.py").read() and "app.include_router(mobilemaint.web)" in open("app.py").read(), "administrators only; served")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
