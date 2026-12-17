"""7.9.43: the Dashboard (System, Dashboard), in the manner of Grafana: CPU, memory, disk, load, temperature, network and
the Uptime monitors' response times on one time range, a crosshair across them all, drag to zoom. The readings are kept
30 days (7 before); /api/metrics takes a window (start, end) for the zoom and gives the load and temperature too;
/api/uptime/series gives every monitor with a response time in one answer. The phone's ranges stay as they were."""
import json, os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import metrics, uptime, store, mobilemetrics, mobileuptime
from fastapi import HTTPException
now = int(time.time())
check(metrics.KEEP == 30 * 86400 and metrics.RANGES["30d"] == 30 * 86400, "kept 30 days; a 30-day range")
check(set(mobilemetrics.RANGES) == {"1h", "6h", "24h", "7d", "30d"} and mobileuptime.PHONE_RANGES == ("1h", "24h", "7d", "30d"), "the phone's ranges (30d since 7.9.45)")

# readings: one a minute for 40 days, with a gap; the oldest go when a new one is recorded
rows = [(now - i * 60, 10.0 + (i % 7), 50.0, 70.0, 1000.0, 200.0, 0.5, 45.0, None) for i in range(40 * 1440, 0, -1) if not 300 <= i < 360]
with store._lock:
    store._conn.executemany("INSERT INTO metrics (ts, cpu, mem, disk, rx, tx, load1, temp, err) VALUES (?,?,?,?,?,?,?,?,?)", rows); store._conn.commit()
metrics.record({"ts": now, "cpu": 99.0, "mem": 1, "disk": 1, "rx": 1, "tx": 1, "load1": 1, "temp": 1})
with store._lock:
    oldest = store._conn.execute("SELECT MIN(ts) FROM metrics").fetchone()[0]
check(oldest >= now - 30 * 86400, "older than 30 days: gone")
step, pts = metrics.series_between(now - 3600, now)
check(step == 60 and {"load1", "temp"} <= set(pts[0]) and pts[0]["load1"] == 0.5 and pts[0]["temp"] == 45.0, "load and temperature in the series")
step, pts = metrics.series_between(now - 30 * 86400, now)
check(step == 30 * 86400 // 240 // 60 * 60 and 200 <= len(pts) <= 242, f"30 days: about 240 points ({len(pts)}, step {step})")
step, pts = metrics.series_between(now - 7200, now)
check(not [p for p in pts if now - 360 * 60 <= p["t"] < now - 300 * 60], "a gap stays a gap")

# the window
check(metrics.window("24h", now=now) == (now - 86400, now), "a named range")
check(metrics.window(None, now - 7200, now - 3600, now=now) == (now - 7200, now - 3600), "a zoomed window")
check(metrics.window(None, now - 7200, now + 9999, now=now)[1] == now + 60, "the end is not in the future")
for bad in (("2y", None, None), (None, now - 100, now), (None, now - 3600, None), (None, now - 40 * 86400, now - 39 * 86400), (None, now, now - 3600)):
    try:
        metrics.window(*bad, now=now); check(False, f"refused: {bad}")
    except HTTPException as e:
        check(e.status_code == 400, f"refused: {bad[0] or ''} {bad[1] and bad[1] - now} {bad[2] and bad[2] - now}: {e.detail}")

# monitors: response times of websites, ports and ping; not containers or services
base = dict(interval=60, timeout=2, retries=1, keyword="", ignore_tls=False, cert_days=0, paused=False)
uptime.monitors["aaaaaaaaaaa1"] = dict(base, name="Web", kind="http", target="http://x/")
uptime.monitors["aaaaaaaaaaa2"] = dict(base, name="DB", kind="tcp", target="x:5432", paused=True)
uptime.monitors["aaaaaaaaaaa3"] = dict(base, name="Jellyfin", kind="container", target="jellyfin")
with store._lock:
    store._conn.executemany("INSERT INTO uptime_beats VALUES (?,?,?,?,?)", [("aaaaaaaaaaa1", now - i * 60, 0 if i == 5 else 1, None if i == 5 else 100.0 + i, "") for i in range(1, 120)]
                            + [("aaaaaaaaaaa3", now - i * 60, 1, None, "") for i in range(1, 60)]); store._conn.commit()
h = uptime.history_between("aaaaaaaaaaa1", now - 3600, now)
check(h["step"] == 60 and sum(p["n"] for p in h["points"]) == 60 and [p["ok"] for p in h["points"]].count(0) == 1, "a monitor's window (both ends counted)")

# the API
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher()
auth.save_users({"eye": {"hash": ph.hash("Eye!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
eye = TestClient(app, base_url="https://testserver", client=("203.0.113.9", 4444))
assert eye.post("/api/login", json={"username": "eye", "password": "Eye!pass1234", "code": "123456"}).status_code == 200
r = eye.get("/api/metrics?rng=30d"); j = r.json()
check(r.status_code == 200 and j["keep"] == 30 * 86400 and j["end"] - j["start"] == 30 * 86400 and len(j["points"]) > 200, "a viewer: 30 days")
r = eye.get(f"/api/metrics?start={now - 5400}&end={now - 1800}"); j = r.json()
check(r.status_code == 200 and j["step"] == 60 and all(now - 5400 - 60 <= p["t"] <= now - 1800 for p in j["points"]), "a zoomed window")
check(eye.get(f"/api/metrics?start={now - 60}&end={now}").status_code == 400 and eye.get("/api/metrics?rng=2y").status_code == 400, "too short, or an unknown range: 400")
check(eye.get("/api/metrics?rng=1h").json()["points"][-1].keys() >= {"cpu", "load1", "temp"}, "the Overview's call still works, with more in it")
r = eye.get("/api/uptime/series?rng=6h"); j = r.json()
check(r.status_code == 200 and [m["name"] for m in j["monitors"]] == ["DB", "Web"] and j["monitors"][0]["status"] == "paused", f"monitors with a response time: {[m['name'] for m in j.get('monitors', [])]}")
web = j["monitors"][1]
check(sum(p["n"] for p in web["points"]) == 119 and any(p["ok"] < 1 for p in web["points"]), "its points, the failure in them (a bucket may hold a good check too)")
r = eye.get(f"/api/uptime/series?start={now - 1800}&end={now}")
check(r.status_code == 200 and sum(p["n"] for p in r.json()["monitors"][1]["points"]) <= 30, "the zoom for monitors too")
check(eye.get("/api/uptime/aaaaaaaaaaa1/history?rng=6h").status_code == 200 and eye.get(f"/api/uptime/aaaaaaaaaaa1/history?start={now - 3600}&end={now}").status_code == 200, "one monitor: 6h, and a window")

# the page
src = {f: open(f).read() for f in ("static/dashboard.html", "static/page/dashboard.js", "static/shell.js")}
check('["Dashboard", "/dashboard.html"' in src["static/shell.js"], "in the menu, under Overview")
js = src["static/page/dashboard.js"]
check('"/api/metrics?"' in js and '"/api/uptime/series?"' in js and "zoom = [a, b]" in js and "each point averages" in js and "TH[k]" in js,
      "the page: both calls, drag to zoom, the averaging said, the alert levels")
check('class="dbar"' in src["static/dashboard.html"] and 'class="bar"' not in src["static/dashboard.html"], "its toolbar does not take the progress bar's class")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
