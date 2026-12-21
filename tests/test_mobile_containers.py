"""7.9.54: the phone's graphs get the Dashboard's disks and containers: dr and dw in /metrics/history, and
/metrics/containers (the 8 busiest, each point [t, cpu, mem]); features.metrics_containers. Fixtures for app 0.69.0."""
import os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import store, metrics, ctrmetrics, mobileapi, mobilemetrics
now = int(time.time())
for i in range(120):
    metrics.record({"ts": now - 7200 + i * 60, "cpu": 10, "mem": 40, "disk": 50, "rx": 1, "tx": 1, "load1": 0.2, "temp": None, "dr": 1500.4 + i, "dw": 2500})
names = ["nextcloud", "postgres", "jellyfin", "redis", "nginx", "gitea", "vaultwarden", "uptime", "grafana", "loki"]
for i in range(120):
    ctrmetrics.record([(n, 30 - k * 3 + (i % 2), (k + 1) * 1e8) for k, n in enumerate(names)], now - 7200 + i * 60)
ctrmetrics.record([("nextcloud", None, 2e8)], now - 30)
check(mobileapi.FEATURES.get("metrics_containers") is True, "features.metrics_containers")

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
phn = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); phn.headers.update({"Authorization": "Bearer " + t})
import fixturesave
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)

r = phn.get("/api/mobile/v1/metrics/history?range=6h"); fixturesave.save(FIX, "metrics_disk_7954", r)
b = r.json()["data"]
check(r.status_code == 200 and b["available"]["dr"] and b["current"]["dw"] == 2500 and isinstance(b["points"][-1]["dr"], int) and b["thresholds"]["dr"] is None,
      "disk reads and writes in the history, whole bytes a second")
r = phn.get("/api/mobile/v1/metrics/containers?range=6h"); fixturesave.save(FIX, "metrics_containers_7954", r)
b = r.json()["data"]
check(r.status_code == 200 and [c["name"] for c in b["containers"]] == names[:8] and b["engine"] in (True, False), f"the 8 busiest, busiest first: {[c['name'] for c in b['containers']]}")
nc = b["containers"][0]["points"]
check(all(len(p) == 3 for p in nc) and nc[0][2] == 1e8 and nc[0][1] in (30, 31), "each point [t, cpu, mem]")
r = phn.get(f"/api/mobile/v1/metrics/containers?start={now - 1800}&end={now}")
check(r.status_code == 200 and r.json()["data"]["from"] == now - 1800 and r.json()["data"]["step_seconds"] == 60, "a zoomed window")
check(phn.get(f"/api/mobile/v1/metrics/containers?start={now - 60}&end={now}").status_code == 400 and phn.get("/api/mobile/v1/metrics/containers?range=2y").status_code == 422, "the window rules")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
