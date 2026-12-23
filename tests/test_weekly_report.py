"""7.9.93: the weekly report: one message a week on the alert channels with the disk forecast, services by memory (and
those growing), open alerts, the last backup and a waiting restart. Off by default; administrators switch it on and
choose the day and hour; at most once in 6 days; Send now; a part that cannot be read says so and the rest still goes."""
import json, os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from pathlib import Path
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
import weeklyreport as W, diskforecast, servicemem, alerts, backupcheck, reboot, signin_hooks, signinnotice, audit as A
GB, MB = 1024 ** 3, 1024 ** 2
diskforecast.forecast = lambda now=None: {"percent": 57.0, "total": 100 * GB, "text": "At the rate of the last week (about 1.0 GB a day), the disk would be full in about 43 days."}
servicemem.current = lambda now=None: [{"unit": "polkit.service", "bytes": int(2.2 * GB), "share": 0.28, "growing": True},
                                       {"unit": "nginx.service", "bytes": 300 * MB, "share": 0.04, "growing": False}]
alerts.scan = lambda: ({}, [{"severity": "critical", "title": "polkit.service uses 2.2 GB of memory (28%)"},
                            {"severity": "warning", "title": "Muted one", "muted": True}], [])
backupcheck.brief = lambda: {"last": {"ok": True, "t": 1800000000}}
reboot.info = lambda now=None: {"required": True, "packages": ["linux-image-6.8.0-51"]}

subject, text = W.compose()
check(subject.endswith("AdminPanel weekly report") and "Weekly report for" in text, subject)
check("57% full, of 100.0 GB." in text and "full in about 43 days" in text, "the disk forecast")
check("polkit.service: 2.2 GB (28%), keeps growing" in text and "nginx.service: 300 MB (4%)" in text and "Growing like a leak: polkit.service" in text,
      "services by memory, and those growing")
check("1 open (1 critical)." in text and "- polkit.service uses" in text and "Muted one" not in text, "open alerts, without muted ones")
check("succeeded." in text and "A restart is waiting (for linux-image-6.8.0-51)." in text, "backup and restart")
servicemem.current = lambda now=None: 1 / 0
check("Services by memory\n  Could not be read this time." in W.compose()[1] and "57% full" in W.compose()[1], "a part that fails says so; the rest still goes")
servicemem.current = lambda now=None: []

# when it is due: the chosen day and hour, at most once in 6 days, never when off
mon8 = time.mktime((2027, 1, 4, 8, 15, 0, 0, 0, -1))       # a Monday, 08:15 local
cfg = {"enabled": True, "day": 0, "hour": 8}
check(W.due(cfg, mon8, None) and not W.due(cfg, mon8 + 3600, None) and not W.due(cfg, mon8 + 86400, None), "Monday at 8, not at 9, not Tuesday")
check(not W.due(cfg, mon8, mon8 - 3600) and W.due(cfg, mon8, mon8 - 7 * 86400 + 600), "not twice in 6 days")
check(not W.due({**cfg, "enabled": False}, mon8, None) and W.get()["enabled"] is False, "off until switched on")

# the routes
import paneladmin
paneladmin.check_totp = auth.check_totp
from app import app
def login(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, ops = login("boss", "Boss!pass123"), login("ops", "Ops!pass1234")
v = ops.get("/api/weeklyreport").json()
check(v["enabled"] is False and v["day"] == 0 and v["hour"] == 8 and len(v["days"]) == 7 and v["last"] is None, f"an operator sees the settings: {v}")
check("Weekly report for" in ops.get("/api/weeklyreport/preview").json()["text"], "and the preview")
check(ops.put("/api/weeklyreport", json={"enabled": True, "day": 2, "hour": 9}).status_code == 403, "but only administrators change it")
r = boss.put("/api/weeklyreport", json={"enabled": True, "day": 2, "hour": 9})
check(r.status_code == 200 and r.json()["enabled"] and r.json()["day"] == 2 and r.json()["hour"] == 9, "an administrator switches it on")
check(boss.put("/api/weeklyreport", json={"enabled": True, "day": 7, "hour": 9}).status_code == 422 and boss.put("/api/weeklyreport", json={"day": 1, "hour": 24}).status_code == 422,
      "a day 0-6 and an hour 0-23")
signinnotice.channels = lambda: []
check(boss.post("/api/weeklyreport/send").status_code == 400, "Send now with no channel: says so")
SENT = []
signinnotice.channels = lambda: ["email"]
signin_hooks.send_all = lambda s, t: (SENT.append((s, t)), ["email"])[1]
r = boss.post("/api/weeklyreport/send")
check(r.status_code == 200 and r.json()["sent_to"] == ["email"] and len(SENT) == 1 and "Weekly report for" in SENT[0][1], "Send now sends it")
check(W.store.get("last") and abs(W.store.get("last") - time.time()) < 10 and boss.get("/api/weeklyreport").json()["last"], "and remembers when")
row = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event", "").startswith("weekly_report")]
check([x["event"] for x in row] == ["weekly_report_settings", "weekly_report_sent"] and row[1]["sent_to"] == "email", f"audited: {row}")
check(ops.post("/api/weeklyreport/send").status_code == 403, "Send now is for administrators too")
check('id="wren"' in Path("static/alerts.html").read_text() and "/api/weeklyreport" in Path("static/page/alerts.js").read_text(), "the Alerts page has it")
check("weeklyreport" in Path("packaging/build.sh").read_text().split("MODULES=(")[1].split(")")[0], "the module is in the package")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
