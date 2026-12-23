"""7.9.96: the weekly report's parts: chosen on the web and the phone (all seven to start with, also for older settings),
the new Updates and Sign-ins parts (account names and counts only, no addresses), a preview of an unsaved choice, and
unknown parts refused. Writes the app's fixture."""
import json, os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), "tests"))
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
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "ama": {"hash": ph.hash("Ama!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, mobile, weeklyreport as W, diskforecast, servicemem, alerts, backupcheck, reboot, updates, signin_hooks as H, audit as A, fixturesave
paneladmin.check_totp = auth.check_totp
GB = 1024 ** 3
diskforecast.forecast = lambda now=None: {"percent": 57.0, "total": 100 * GB, "text": "Not filling up: about the same as over the last week."}
servicemem.current = lambda now=None: []
alerts.scan = lambda: ({}, [], [])
backupcheck.brief = lambda: {"last": {"ok": True, "t": 1800000000}}
reboot.info = lambda now=None: {"required": False}
UP = {"v": ([{"name": "openssl", "security": True}, {"name": "libssl3", "security": True}, {"name": "vim", "security": False}], 3600, "")}
updates.upgradable = lambda: UP["v"]
H._background = lambda subject, text: None
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
from app import app
FIX = os.environ.get("FIXDIR")
FF = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0"
CH = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
def login(u, p, ip, ua=FF):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); c.headers.update({"User-Agent": ua})
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c

# the new parts
text = W.compose()[1]
check(W.get()["parts"] == list(W.PARTS) and all(n in text for n in W.PARTS.values()), "all seven parts to start with")
check("3 waiting, 2 of them security fixes." in text and "Security: libssl3, openssl." in text, "Updates: how many, and the security ones")
UP["v"] = ([], 5 * 86400, "")
check("Everything is up to date." in W.compose()[1], "nothing waiting")
UP["v"] = ([{"name": "a", "security": False}], 5 * 86400, "")
check("refreshed 5 days ago" in W.compose()[1], "an old package list is mentioned")
login("ama", "Ama!pass1234", "192.0.2.50"); login("ama", "Ama!pass1234", "198.51.100.20", CH); boss = login("boss", "Boss!pass123", "203.0.113.7")
t = W.compose()[1]
check("ama: 2, 1 from a new address or browser, or with a recovery code" in t and "boss: 1" in t, f"Sign-ins: per account, the unusual ones counted: {t.split('Sign-ins')[1][:160]}")
check("198.51.100.20" not in t and "192.0.2.50" not in t, "no addresses in the report (it may go to a chat)")
H.history["ama"] = [{**r, "t": r["t"] - 8 * 86400} for r in H.history.get("ama")]
check("ama:" not in W.compose()[1].split("Sign-ins")[1], "only the last 7 days")

# older settings, and choosing parts
W.store["cfg"] = {"enabled": True, "day": 1, "hour": 7}
check(W.get()["parts"] == list(W.PARTS), "settings from before 7.9.96 have every part")
r = boss.put("/api/weeklyreport", json={"enabled": True, "day": 1, "hour": 7, "parts": ["signins", "disk"]})
check(r.status_code == 200 and r.json()["parts"] == ["disk", "signins"] and r.json()["part_names"]["signins"] == "Sign-ins", f"parts chosen, kept in their order: {r.json().get('parts')}")
t = W.compose()[1]
check("Disk\n" in t and "Sign-ins\n" in t and "Services by memory" not in t and "Updates\n" not in t, "the report has only those")
check(boss.put("/api/weeklyreport", json={"enabled": False, "day": 1, "hour": 7}).json()["parts"] == ["disk", "signins"], "a change without parts keeps them")
check(boss.put("/api/weeklyreport", json={"enabled": True, "day": 1, "hour": 7, "parts": ["disk", "passwords"]}).status_code == 422, "an unknown part is refused")
p = boss.get("/api/weeklyreport/preview", params={"parts": "updates"}).json()["text"]
check("Updates\n" in p and "Disk\n" not in p, "the preview shows a choice before it is saved")
p = boss.get("/api/weeklyreport/preview", params={"parts": ""}).json()["text"]
check("No parts are chosen" in p, "none chosen: says so")
check(W.get()["parts"] == ["disk", "signins"], "(the preview changes nothing)")
row = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "weekly_report_settings"]
check(row[0]["parts"] == "disk,signins", f"the audit row has the parts: {row[0]}")

# the phone
w = login("boss", "Boss!pass123", "203.0.113.7")
j = w.post("/api/mobile/pair/start", json={"password": "Boss!pass123", "code": "123456", "name": "P", "read_only": False}).json()
tok = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
pb = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); pb.headers.update({"Authorization": "Bearer " + tok})
U = "/api/mobile/v1/weeklyreport"
r = pb.put(U, json={"enabled": True, "day": 0, "hour": 8, "parts": ["disk", "alerts", "updates"]}, headers={"Idempotency-Key": "wr-parts-00001"})
dd = r.json()["data"]
check(r.status_code == 200 and dd["parts"] == ["disk", "alerts", "updates"] and len(dd["part_names"]) == 7 and "Updates\n" in dd["text"], "the phone chooses parts")
if FIX:
    fixturesave.save(FIX, "weekly_report_parts_796", r)
check(pb.put(U, json={"enabled": True, "day": 0, "hour": 8, "parts": ["x"]}, headers={"Idempotency-Key": "wr-parts-00002"}).status_code == 422, "the phone: unknown part refused")
check(pb.get("/api/mobile/v1/capabilities").json()["data"]["features"].get("weekly_report_parts") is True, "the phone is told")
check('id="wrparts"' in Path("static/alerts.html").read_text() and "wrChosen" in Path("static/page/alerts.js").read_text(), "the web page has the choice")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
