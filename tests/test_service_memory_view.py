"""7.9.88: each service's memory on the Services pages: GET /api/units/memory (the list, biggest first) and
/api/units/memory/history (one service's last 24 hours, for a small chart), for the web and the phone (viewers too).
Writes the app's fixtures."""
import os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
CG = tempfile.mkdtemp(); os.environ["ADMINPANEL_CGROUP"] = CG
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
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "viv": {"hash": ph.hash("Viv!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, mobile, psutil, servicemem as S, fixturesave
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
from app import app
FIX = os.environ.get("FIXDIR")
GB, MB = 1024 ** 3, 1024 ** 2
TOTAL = psutil.virtual_memory().total

def browser(u, p):
    w = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert w.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return w
def phone(u, p):
    w = browser(u, p)
    j = w.post("/api/mobile/pair/start", json={"password": p, "code": "123456", "name": "P", "read_only": True}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); c.headers.update({"Authorization": "Bearer " + t}); return c

now = int(time.time())
start = now - 24 * 3600 + 120
for i in range(48):                          # a leak: 100 MB rising 20 MB each half hour; a steady service; a gap
    t = start + i * 1800
    r = {"leaky.service": 100 * MB + i * 20 * MB, "steady.service": 300 * MB + (i % 3) * MB}
    if not 20 <= i < 24:
        r["gappy.service"] = 64 * MB
    S.record(t, r)
S.record(now - 30, {"leaky.service": 100 * MB + 48 * 20 * MB, "steady.service": 300 * MB, "gappy.service": 64 * MB, "small.service": 3 * MB})

wb, pv = browser("boss", "Boss!pass123"), phone("viv", "Viv!pass1234")
r = wb.get("/api/units/memory")
j = r.json()
names = [s["unit"] for s in j["services"]]
check(r.status_code == 200 and j["total"] == TOTAL and j["every"] == 600 and names == ["leaky.service", "steady.service", "gappy.service"],
      f"the services, biggest first; small ones are not listed: {names}")
lk = j["services"][0]
check(lk["bytes"] == 1060 * MB and lk["growing"] is True and abs(lk["share"] - round(1060 * MB / TOTAL, 3)) < 1e-9, f"size, share and growing: {lk}")
check(j["services"][1]["growing"] is False, "a steady service is not growing")
r = pv.get("/api/units/memory")
check(r.status_code == 200 and len(r.json()["services"]) == 3, "a viewer's look-only phone sees it too")
if FIX:
    fixturesave.save(FIX, "service_memory_788", r)

r = pv.get("/api/units/memory/history", params={"name": "leaky.service"})
h = r.json()
check(r.status_code == 200 and h["unit"] == "leaky.service" and h["growing"] and h["first"] is not None and h["last"] == 1060 * MB
      and h["every"] == 600 and all(p[0] >= now - 86400 for p in h["points"]) and h["points"][-1][1] == 1060 * MB, f"one service's last 24 hours: {len(h['points'])} points")
if FIX:
    fixturesave.save(FIX, "service_memory_history_788", r)
g = wb.get("/api/units/memory/history", params={"name": "gappy.service"}).json()
check(not g["growing"] and g["first"] is None and len(g["points"]) < len(h["points"]), "a service that stopped for a while has a gap, not invented readings")
check(wb.get("/api/units/memory/history", params={"name": "nothing.service"}).json()["points"] == [], "a service without readings: no points")
check(wb.get("/api/units/memory/history", params={"name": "../etc/passwd"}).status_code == 400, "only service names")
check(TestClient(app, base_url="https://testserver").get("/api/units/memory").status_code == 401, "not without signing in")

caps = pv.get("/api/mobile/v1/capabilities").json()["data"]
check(caps["features"].get("service_memory") is True, "the phone is told the panel has it")
js = Path("static/page/units.js").read_text(); html = Path("static/units.html").read_text()
check("/api/units/memory" in js and "memSort" in js and 'id="dmemchart"' in html and "loadMemory()" in js, "the web's Services page shows it, with a chart on a service")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
