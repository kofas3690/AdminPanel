"""7.9.45: the phone's Dashboard. /api/mobile/v1/metrics/history takes 30d and a window (start, end) for the zoom, and
gives network down and up (rx, tx); /api/mobile/v1/metrics/monitors gives the monitors' response times over the same
time; features.metrics_dashboard says so."""
import os, sys, tempfile, time, json
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import store, uptime, mobilemetrics, mobileapi
now = int(time.time())
rows = [(now - i * 60, 10.0 + i % 5, 50.0, 60.0, 1500.0 + i % 3, 300.4, 0.5, 44.0, None) for i in range(20 * 1440, 0, -1)]
with store._lock:
    store._conn.executemany("INSERT INTO metrics (ts, cpu, mem, disk, rx, tx, load1, temp, err) VALUES (?,?,?,?,?,?,?,?,?)", rows); store._conn.commit()
base = dict(interval=60, timeout=2, retries=1, keyword="", ignore_tls=False, cert_days=0, paused=False)
uptime.monitors["bbbbbbbbbbb1"] = dict(base, name="Web", kind="http", target="http://x/")
uptime.monitors["bbbbbbbbbbb2"] = dict(base, name="Svc", kind="service", target="ssh")
with store._lock:
    store._conn.executemany("INSERT INTO uptime_beats VALUES (?,?,?,?,?)", [("bbbbbbbbbbb1", now - i * 60, 0 if i == 30 else 1, None if i == 30 else 120.0, "") for i in range(1, 300)]); store._conn.commit()

check(mobileapi.FEATURES.get("metrics_dashboard") is True, "features.metrics_dashboard")
check("30d" in mobilemetrics.RANGES and mobilemetrics.RANGES["30d"] == 30 * 86400, "a 30-day range")
h = mobilemetrics.history(30 * 86400, now=now)
check(h["step_seconds"] == 10800 and len(h["points"]) <= 241 and h["summary"]["rx"]["avg"] > 1500 and isinstance(h["points"][-1]["tx"], int), "30 days: 3-hour points, network in whole bytes a second")
check(h["available"]["rx"] and h["current"]["tx"] == 300 and h["thresholds"]["rx"] is None, "network: available, current, no thresholds")
w = mobilemetrics.history(3600, now=now - 7200, start=now - 10800)
check(w["from"] == now - 10800 and w["to"] == now - 7200 and w["step_seconds"] == 60 and all(now - 10800 - 60 < p["t"] <= now - 7200 for p in w["points"]), "a window: its own ends, one-minute points")

import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
from app import app
web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert web.post("/api/login", json={"username": "eye", "password": "Eye!pass1234", "code": "123456"}).status_code == 200
j = web.post("/api/mobile/pair/start", json={"password": "Eye!pass1234", "code": "123456", "name": "Pixel", "read_only": True}).json()
t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel 8"}).json()["token"]
ph_ = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); ph_.headers.update({"Authorization": "Bearer " + t})
import fixturesave
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)

r = ph_.get("/api/mobile/v1/metrics/history?range=30d"); fixturesave.save(FIX, "metrics_30d_7945", r)
b = r.json()["data"]
check(r.status_code == 200 and b["range"] == "30d" and b["step_seconds"] == 10800 and "rx" in b["points"][-1], "a look-only viewer's phone: 30 days, with network")
r = ph_.get(f"/api/mobile/v1/metrics/history?start={now - 5400}&end={now - 1800}"); fixturesave.save(FIX, "metrics_window_7945", r)
b = r.json()["data"]
check(r.status_code == 200 and b["range"] == "window" and b["from"] == now - 5400 and b["to"] == now - 1800 and b["step_seconds"] == 60, "a window")
check(ph_.get(f"/api/mobile/v1/metrics/history?start={now - 60}&end={now}").status_code == 400, "a window under 10 minutes: 400")
check(ph_.get(f"/api/mobile/v1/metrics/history?start={now - 3600}").status_code == 400, "start without end: 400")
check(ph_.get("/api/mobile/v1/metrics/history?range=90d").status_code == 422, "an unknown range: 422, as before")
r = ph_.get("/api/mobile/v1/metrics/history?range=24h"); b = r.json()["data"]
check(r.status_code == 200 and b["range"] == "24h" and set(b["available"]) >= {"cpu", "mem", "disk", "load", "temp", "rx", "tx"}, "the old ranges still work")
r = ph_.get("/api/mobile/v1/metrics/monitors?range=6h"); fixturesave.save(FIX, "metrics_monitors_7945", r)
b = r.json()["data"]
check(r.status_code == 200 and [m["name"] for m in b["monitors"]] == ["Web"] and b["monitors"][0]["status"] in ("waiting", "up"), "monitors: only those with a response time")
pts = b["monitors"][0]["points"]
check(all(isinstance(p, list) and len(p) == 3 for p in pts) and any(p[1] < 1 for p in pts) and pts[-1][2] == 120.0 and b["step_seconds"] == 90, "each point [t, ok, ms]; the failure is in them")
r = ph_.get(f"/api/mobile/v1/metrics/monitors?start={now - 1800}&end={now}")
check(r.status_code == 200 and r.json()["data"]["from"] == now - 1800 and len(r.json()["data"]["monitors"][0]["points"]) <= 31, "monitors over a window")
check(ph_.get(f"/api/mobile/v1/metrics/monitors?start={now - 60}&end={now}").status_code == 400, "and its rules")
check(json.loads(open(os.path.join(FIX, "metrics_window_7945.json")).read())["body"]["data"]["range"] == "window", "fixtures for the app")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
