"""7.9.90: when the main disk would be full at last week's rate, on the Free space pages (web and phone): filling (a date),
steady, shrinking, or too early to tell; a straight line through the week's readings. Writes the app's fixtures."""
import os, sys, tempfile, time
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

import diskforecast as F
GB = 1024 ** 3
NOW = 1_800_000_000
TOTAL = 100 * GB
week = lambda f: [(NOW - 7 * 86400 + i * 2016, f(i)) for i in range(301)]          # 300 points over 7 days

f = F.forecast(NOW, week(lambda i: 50 + i * 7 / 300), TOTAL)                          # 50% to 57% in a week: 1% a day
check(f["state"] == "filling" and 42 <= f["days_left"] <= 44 and abs(f["per_day"] - GB) < 0.02 * GB, f"1 GB a day with 43 GB left: {f['days_left']} days, {f['per_day']}")
check(f["full_at"] == NOW + int(f["days_left"] * 86400) or abs(f["full_at"] - (NOW + f["days_left"] * 86400)) < 86400, "and when")
check("full in about 43 days" in f["text"] and "1.0 GB a day" in f["text"] and "the last week" in f["text"], f["text"])
check(len(f["points"]) == 301 and f["percent"] == 57.0, "the week's readings, for the chart")
f = F.forecast(NOW, week(lambda i: 90 + i * 8 / 300), TOTAL)
check(f["state"] == "filling" and f["days_left"] < 3 and "hours" in f["text"] or "days" in f["text"], f"nearly full: {f['text']}")
f = F.forecast(NOW, week(lambda i: 40 + (i % 5) * 0.1), TOTAL)
check(f["state"] == "steady" and f["days_left"] is None and "Not filling up" in f["text"], f"steady: {f['text']}")
f = F.forecast(NOW, week(lambda i: 40 + i * 0.05 / 300), TOTAL)
check(f["state"] == "steady", "slower than a year: not filling up")
f = F.forecast(NOW, week(lambda i: 70 - i * 10 / 300), TOTAL)
check(f["state"] == "shrinking" and "emptying" in f["text"] and f["per_day"] < 0, f"emptying: {f['text']}")
f = F.forecast(NOW, [(NOW - 3600 * 6 + i * 600, 50 + i) for i in range(36)], TOTAL)
check(f["state"] == "early" and "12 hours" in f["text"] and f["per_day"] is None, "under 12 hours: too early")
check(F.forecast(NOW, [], TOTAL)["state"] == "early" and F.forecast(NOW, [], TOTAL)["percent"] is None, "no readings at all")
f = F.forecast(NOW, [(NOW - 86400 + i * 600, None if i % 7 == 0 else 30 + i * 0.05) for i in range(145)], TOTAL)
check(f["state"] == "filling" and "the last 1 days" not in f["text"] and "the last 24 hours" in f["text"], f"a day of readings, gaps skipped: {f['text']}")
check(F.words(0.5) == "12 hours" and F.words(43) == "43 days" and F.words(200) == "7 months", "words")

# the routes
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "viv": {"hash": ph.hash("Viv!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, mobile, metrics, psutil, fixturesave
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
from app import app
FIX = os.environ.get("FIXDIR")
now = int(time.time())
SERIES = {"f": lambda i: 50 + i * 7 / 300}
metrics.series_between = lambda a, b: (2016, [{"t": now - 7 * 86400 + i * 2016, "disk": SERIES["f"](i)} for i in range(301)])
def browser(u, p):
    w = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert w.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return w
def phone(u, p):
    w = browser(u, p)
    j = w.post("/api/mobile/pair/start", json={"password": p, "code": "123456", "name": "P", "read_only": True}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); c.headers.update({"Authorization": "Bearer " + t}); return c
wv, pv = browser("viv", "Viv!pass1234"), phone("viv", "Viv!pass1234")
r = wv.get("/api/freespace/forecast")
check(r.status_code == 200 and r.json()["state"] == "filling" and r.json()["total"] == psutil.disk_usage("/").total, f"the web page's answer, for a viewer too: {r.status_code}")
r = pv.get("/api/mobile/v1/freespace/forecast")
dd = r.json()["data"]
check(r.status_code == 200 and dd["state"] == "filling" and dd["days_left"] and len(dd["points"]) == 301, "a look-only phone gets it")
if FIX:
    fixturesave.save(FIX, "freespace_forecast_790", r)
SERIES["f"] = lambda i: 40 + (i % 5) * 0.1
r = pv.get("/api/mobile/v1/freespace/forecast")
check(r.json()["data"]["state"] == "steady", "steady")
if FIX:
    fixturesave.save(FIX, "freespace_forecast_steady_790", r)
check(TestClient(app, base_url="https://testserver").get("/api/freespace/forecast").status_code == 401, "not without signing in")
check(pv.get("/api/mobile/v1/capabilities").json()["data"]["features"].get("freespace_forecast") is True, "the phone is told")
# 7.9.91: in the summary, for Home and the home-screen widget, worked out at most every 10 minutes
SERIES["f"] = lambda i: 50 + i * 7 / 300
F._brief.update(t=0, v=None)
r = pv.get("/api/mobile/summary")
df = r.json().get("disk_forecast")
check(r.status_code == 200 and df and df["state"] == "filling" and 42 <= df["days_left"] <= 44 and df["full_at"] > now, f"the summary carries it: {df}")
if FIX:
    fixturesave.save(FIX, "summary_forecast_791", r)
SERIES["f"] = lambda i: 40
check(pv.get("/api/mobile/summary").json()["disk_forecast"]["state"] == "filling", "kept for 10 minutes, not worked out on every summary")
F._brief["t"] -= 601
check(pv.get("/api/mobile/summary").json()["disk_forecast"]["state"] == "steady", "then worked out again")
orig = F.forecast
F.forecast = lambda now=None: 1 / 0
F._brief["t"] -= 601
r = pv.get("/api/mobile/summary")
check(r.status_code == 200 and r.json()["disk_forecast"] is None and r.json().get("hostname"), "a failure leaves it out, never the summary")
F.forecast = orig
js = Path("static/page/freespace.js").read_text()
check("/api/freespace/forecast" in js and 'id="trendchart"' in Path("static/freespace.html").read_text(), "the web page shows it")
check("diskforecast" in Path("packaging/build.sh").read_text().split("MODULES=(")[1].split(")")[0], "the module is in the package")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
