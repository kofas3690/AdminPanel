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
import fixturesave                 # 6.67.1: writes new fixtures only, never over a recorded one
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    fixturesave.save(FIX, name, r)
def mk(c, pw, ro=False, name="Pixel"):
    j = start(c, pw, name=name, ro=ro).json(); return phone_client(pair(j["code"]).json()["token"])
import mobileevents as E, alerts, reboot, store
# ---- fake machine state: the sweep reads alerts.scan(), reboot.info() and security_names()
M = {"alerts": [], "reboot": {"required": False, "days": None, "packages": []}, "sec": []}
alerts.scan = lambda: ({}, list(M["alerts"]), [])
reboot.info = lambda now=None: dict(M["reboot"])
import metrics, mobilemetrics, alerts, store, mobileapi, psutil
a = mk(boss, "Boss!pass123"); v = mk(eye, "Eye!pass1234"); ro = mk(boss, "Boss!pass123", ro=True, name="Look only"); b = mk(ops, "Ops!pass1234")
H = "/api/mobile/v1/metrics/history"
# ---- capabilities: the feature is on, nothing else changed
D = a.get("/api/mobile/v1/capabilities").json()["data"]
assert D["features"]["metrics_history"] is True and D["features"]["notifications"] is True and D["features"]["backups"] is True
# ---- the old graph endpoint still works with the new columns
assert boss.get("/api/metrics?rng=1h").status_code == 200
# ---- no data yet: honest empty answer
with store._lock: store._conn.execute("DELETE FROM metrics"); store._conn.commit()
metrics.status.update(last_ok=None, failures=0, last_error=None)
r = a.get(H + "?range=24h"); assert r.status_code == 200, r.text
d = r.json()["data"]; assert d["range"] == "24h" and d["points"] == [] and d["current"] is None
assert all(v is None for v in d["summary"].values()) and not any(d["available"].values())
assert d["coverage"]["samples"] == 0 and d["collector"]["stale"] is True and d["step_seconds"] == 360
assert d["thresholds"]["disk"] == {"warning": 85, "critical": 95} and d["thresholds"]["mem"] == {"warning": 90, "critical": None} and d["thresholds"]["cpu"] is None
save("metrics_history_empty", r)
# ---- 26 hours of one-minute samples with a 2-hour gap, an old-style row (no new columns) and some collector errors
now = int(time.time()); rows = []
for i in range(26 * 60):
    ts = now - i * 60
    if now - 5 * 3600 <= ts <= now - 3 * 3600: continue                       # the panel was stopped
    cpu = 20 + (i % 50); mem = 55.0; disk = 61.5; load = 0.5 + (i % 10) / 10
    rows.append((ts, cpu, mem, disk, 1000.0, 500.0, load, None, "disk" if i == 100 else None))
rows.append((now - 40 * 3600, 10, 10, 10, 0, 0, None, None, None))
with store._lock:
    store._conn.executemany("INSERT OR REPLACE INTO metrics (ts, cpu, mem, disk, rx, tx, load1, temp, err) VALUES (?,?,?,?,?,?,?,?,?)", rows); store._conn.commit()
metrics.status.update(last_ok=now, failures=2, last_error="OSError")
r = a.get(H + "?range=24h"); assert r.status_code == 200; d = r.json()["data"]
assert len(d["points"]) <= 241 and d["step_seconds"] == 360, (len(d["points"]), d["step_seconds"])
ts_ = [p["t"] for p in d["points"]]; assert ts_ == sorted(ts_) and len(set(ts_)) == len(ts_)
assert d["from"] == d["to"] - 86400
in24 = [x for x in rows if d["from"] <= x[0] <= d["to"]]
s = d["summary"]["cpu"]; assert s["min"] == min(x[1] for x in in24) and s["max"] == max(x[1] for x in in24) and s["samples"] == len(in24), s
assert abs(s["avg"] - sum(x[1] for x in in24) / len(in24)) < 0.06
assert d["summary"]["temp"] is None and d["available"]["temp"] is False and d["available"]["cpu"] is True
assert all(p["temp"] is None for p in d["points"]) and any("errors" in p and p["errors"] == ["disk"] for p in d["points"])
assert all(p["cpu_peak"] >= p["cpu"] - 0.1 for p in d["points"] if p["cpu"] is not None)
assert d["summary"]["load"]["max"] <= 1.4 and d["summary"]["load"]["min"] >= 0.5
assert 0.7 < d["coverage"]["ratio"] < 0.99 and d["coverage"]["expected"] == 1440, d["coverage"]
gaps = [(x, y) for x, y in zip(ts_, ts_[1:]) if y - x > 2 * d["step_seconds"]]; assert gaps, "the 2-hour stop must be visible as a gap, not filled"
assert d["collector"]["stale"] is False and d["collector"]["failures_since_start"] == 2 and d["collector"]["last_error"] == "OSError" and d["collector"]["samples_with_errors"] == 1
assert d["current"]["age_seconds"] < 120 and d["current"]["temp"] is None and d["host"]["uptime_seconds"] > 0 and d["retention_seconds"] == 30 * 86400   # 7.9.43: 30 days (the Dashboard)
# ---- every range is bounded
for rng, secs in {"1h": 3600, "6h": 21600, "24h": 86400, "7d": 604800}.items():
    q = a.get(H + "?range=" + rng); assert q.status_code == 200; qd = q.json()["data"]
    assert len(qd["points"]) <= 241 and qd["to"] - qd["from"] == secs, (rng, len(qd["points"]))
assert {r: a.get(H + "?range=" + r).json()["data"]["step_seconds"] for r in ("1h", "6h", "24h", "7d")} == {"1h": 60, "6h": 120, "24h": 360, "7d": 2520}
assert all(len(a.get(H + "?range=" + r).json()["data"]["points"]) <= 241 for r in ("1h", "6h", "24h", "7d"))
# ---- bad input: the v1 error envelope
for bad in ("5y", "", "24H", "1h;drop", "-1"):
    q = a.get(H, params={"range": bad}); assert q.status_code == 422 and q.json()["ok"] is False and q.json()["request_id"], (bad, q.status_code)
save("error_range_422", a.get(H + "?range=5y"))
assert TestClient(app, base_url="https://testserver").get(H).status_code in (401, 403)
# ---- every role and the read-only phone may read (it shows what the Overview already shows); nobody can write
for who_, c in (("viewer", v), ("readonly", ro), ("operator", b)):
    assert c.get(H + "?range=1h").status_code == 200, who_
    for m in ("post", "put", "delete"): assert getattr(c, m)(H).status_code in (403, 405), (who_, m)
# ---- thresholds follow the panel's own alert settings
alerts.store["cfg"] = {"disk_warn": 70, "disk_crit": 90, "mem_warn": 80, "muted": []}
t = a.get(H + "?range=1h").json()["data"]["thresholds"]; assert t["disk"] == {"warning": 70, "critical": 90} and t["mem"]["warning"] == 80
alerts.store["cfg"] = {}
# ---- a realistic 1-hour answer (with temperature present) for the app's tests
with store._lock: store._conn.execute("DELETE FROM metrics"); store._conn.commit()
rows = []
for i in range(60):
    ts = now - i * 60
    if 20 <= i < 26: continue
    rows.append((ts, 30 + (i * 7) % 40, 62.0 + (i % 5) * 0.4, 58.2, 2000.0, 900.0, 0.4 + (i % 7) / 10, 51.0 + (i % 9) if i < 30 else None, "temp" if i == 3 else None))
with store._lock:
    store._conn.executemany("INSERT OR REPLACE INTO metrics (ts, cpu, mem, disk, rx, tx, load1, temp, err) VALUES (?,?,?,?,?,?,?,?,?)", rows); store._conn.commit()
metrics.status.update(last_ok=now, failures=0, last_error=None)
r = a.get(H + "?range=1h"); d = r.json()["data"]; assert d["summary"]["temp"] is not None and d["available"]["temp"] is True; save("metrics_history_1h", r)
# ---- the real sampler: shape, ranges and honest failures
s = metrics.Sampler(); time.sleep(0.2); row = s.take()
assert set(row) == {"ts", "cpu", "mem", "disk", "rx", "tx", "load1", "temp", "err", "dr", "dw"} and 0 <= row["mem"] <= 100 and row["load1"] is not None and row["load1"] >= 0
assert row["temp"] is None or -30 <= row["temp"] <= 150
real_disk = psutil.disk_usage; psutil.disk_usage = lambda p: (_ for _ in ()).throw(OSError("boom"))
try: row2 = s.take()
finally: psutil.disk_usage = real_disk
assert row2["disk"] is None and row2["err"] == "disk", row2
real_t = psutil.sensors_temperatures
psutil.sensors_temperatures = lambda: {"coretemp": [type("T", (), {"current": 47.5})(), type("T", (), {"current": 999.0})()], "x": [type("T", (), {"current": None})()]}
try: assert metrics._temperature() == 47.5
finally: psutil.sensors_temperatures = real_t
psutil.sensors_temperatures = lambda: (_ for _ in ()).throw(RuntimeError("x"))
try: assert s.take()["err"] == "temp"
finally: psutil.sensors_temperatures = real_t
metrics.record(row); assert store._conn.execute("SELECT load1 FROM metrics WHERE ts=?", (row["ts"],)).fetchone()[0] == row["load1"]
# ---- the table of an older panel is upgraded in place, old rows read as "not recorded"
import subprocess, sqlite3, tempfile
dbf = tempfile.mkdtemp() + "/old.db"; c = sqlite3.connect(dbf)
c.execute("CREATE TABLE metrics (ts INTEGER PRIMARY KEY, cpu REAL, mem REAL, disk REAL, rx REAL, tx REAL)"); c.execute("INSERT INTO metrics VALUES (1700000000, 10, 20, 30, 1, 2)"); c.commit(); c.close()
out = subprocess.run([sys.executable, "-c", "import os,sys;sys.path.insert(0,os.getcwd());import metrics,store;print(store._conn.execute('SELECT ts,cpu,load1,temp,err FROM metrics').fetchall())"],
                     env={**os.environ, "PANEL_DB": dbf, "ADMINPANEL_DATA": os.path.dirname(dbf)}, capture_output=True, text=True, cwd=os.getcwd())
assert out.returncode == 0 and "(1700000000, 10.0, None, None, None)" in out.stdout, out.stdout + out.stderr
print("metrics v1 tests ok; fixtures in", FIX)
