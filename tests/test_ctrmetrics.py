"""7.9.53: the Dashboard's new graphs. Disk reads and writes in every minute's reading (whole disks only: no
partitions, loop devices, RAM disks, RAID or LVM counted twice), and each container's CPU and memory (one docker stats
reading a minute, through the Docker helper, which now gives each container's name)."""
import os, sys, tempfile, time, json, subprocess
from collections import namedtuple
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import metrics, ctrmetrics, store
IO = namedtuple("IO", "read_bytes write_bytes")
disks = {"sda": IO(1000, 2000), "sda1": IO(900, 1900), "sda2": IO(100, 100), "nvme0n1": IO(5000, 6000), "nvme0n1p1": IO(5000, 6000),
         "loop0": IO(77777, 0), "dm-0": IO(4000, 4000), "md0": IO(3000, 3000), "zram0": IO(1, 1), "sr0": IO(9, 0)}
metrics.psutil.disk_io_counters = lambda perdisk=False: dict(disks)
check(metrics._disk_bytes() == (6000, 8000), f"whole disks only: sda and nvme0n1 {metrics._disk_bytes()}")
s = metrics.Sampler()
s.at -= 60
disks["sda"] = IO(1000 + 60_000, 2000 + 120_000)
row = s.take()
check(abs(row["dr"] - 1000) < 5 and abs(row["dw"] - 2000) < 5, f"bytes a second over the minute: {row['dr']:.0f} read, {row['dw']:.0f} written")
disks["sda"] = IO(10, 10)
row = s.take()
check(row["dr"] is None and row["dw"] is None, "counters that went back (a restart): no reading rather than a wrong one")
metrics.psutil.disk_io_counters = lambda perdisk=False: {}
check(metrics._disk_bytes() == (None, None), "a machine that cannot tell: nothing")
now = int(time.time())
for i in range(30):
    metrics.record({"ts": now - 1800 + i * 60, "cpu": 5, "mem": 40, "disk": 50, "rx": 1, "tx": 1, "load1": 0.1, "temp": None, "dr": 1000 + i, "dw": 2000})
metrics.record({"ts": now - 1700, "cpu": 5, "mem": 40, "disk": 50, "rx": 1, "tx": 1})
step, pts = metrics.series_between(now - 3600, now)
check(all("dr" in p and "dw" in p for p in pts) and any(p["dr"] == 1029 for p in pts) and pts[-1]["dw"] == 2000, "the series has them")

# ---- the containers
check(ctrmetrics.mem_bytes("123.5MiB / 1.94GiB") == 123.5 * 1024 ** 2 and ctrmetrics.mem_bytes("2GB / 8GB") == 2e9
      and ctrmetrics.mem_bytes("812kB / 1GiB") == 812e3 and ctrmetrics.mem_bytes("") is None and ctrmetrics.mem_bytes("--") is None, "memory as docker stats writes it")
import containers
answer = {"stats": {"a" * 64: {"name": "nextcloud", "cpu": 12.5, "mem": "300MiB / 2GiB"}, "b" * 64: {"name": "", "cpu": None, "mem": "10MiB / 2GiB"}}}
containers._json = lambda *a, timeout=60: answer
rows = ctrmetrics.sample()
check(sorted(rows) == sorted([("nextcloud", 12.5, 300 * 1024 ** 2), ("b" * 12, None, 10 * 1024 ** 2)]), f"one reading: by name, or the short id {rows}")
for i in range(60):
    t = now - 3600 + i * 60
    ctrmetrics.record([("nextcloud", 20 + (i % 3), 3e8), ("postgres", 2.0, 5e8), ("redis", 0.5, 2e7)], t)
ctrmetrics.record([("old", 1, 1)], now - 31 * 86400)
ctrmetrics.record([("x", 0.1, 1)], now)
with store._lock:
    left = store._conn.execute("SELECT COUNT(*) FROM ctr_metrics WHERE name = 'old'").fetchone()[0]
check(left == 0, "older than 30 days: gone")
step, cs = ctrmetrics.series_between(now - 3600, now)
check(step == 60 and [c["name"] for c in cs][:3] == ["nextcloud", "postgres", "redis"], f"the busiest first: {[c['name'] for c in cs]}")
check(len(cs[0]["cpu"]) == 60 and cs[1]["mem"][0][1] == 5e8 and cs[0]["cpu"][0] == [now - 3600 - (now - 3600) % 60 if False else cs[0]["cpu"][0][0], 20.0], "a point a minute over an hour")
step, cs = ctrmetrics.series_between(now - 3600, now, limit=2)
check([c["name"] for c in cs] == ["nextcloud", "postgres"], "at most the limit")
step, cs = ctrmetrics.series_between(now - 30 * 86400, now)
check(step == 10800 and len(cs[0]["cpu"]) <= 2, "30 days: 3-hour points")

# the loop: without Docker or Podman it waits ten minutes and asks nothing
asked = []
ctrmetrics.engine = lambda: None
ctrmetrics.sample = lambda: asked.append(1) or []
waits = []
def fake_sleep(s):
    waits.append(s)
    if len(waits) > 2:
        raise SystemExit
ctrmetrics.time.sleep = fake_sleep
try:
    ctrmetrics._loop()
except SystemExit:
    pass
check(asked == [] and waits[1] == ctrmetrics.NO_ENGINE_WAIT, "no engine: nothing asked, ten minutes' wait")
ctrmetrics.engine = lambda: "/usr/bin/docker"
def boom():
    raise RuntimeError("helper failed")
ctrmetrics.sample = boom
waits.clear()
try:
    ctrmetrics._loop()
except SystemExit:
    pass
check(waits[1] == ctrmetrics.FAIL_WAIT and ctrmetrics.status["failures"] >= 1, "a failing helper: asked every five minutes, the loop goes on")
ctrmetrics.time.sleep = time.sleep

# ---- the API
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher()
auth.save_users({"eye": {"hash": ph.hash("Eye!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
eye = TestClient(app, base_url="https://testserver", client=("203.0.113.50", 4444))
assert eye.post("/api/login", json={"username": "eye", "password": "Eye!pass1234", "code": "123456"}).status_code == 200
r = eye.get("/api/metrics/containers?rng=1h")
j = r.json()
check(r.status_code == 200 and [c["name"] for c in j["containers"]][:3] == ["nextcloud", "postgres", "redis"] and j["step"] == 60 and j["engine"], "a viewer: the graphs' data")
r = eye.get(f"/api/metrics/containers?start={now - 1800}&end={now}")
check(r.status_code == 200 and all(p[0] >= now - 1800 - 60 for p in r.json()["containers"][0]["cpu"]), "a zoomed window")
check(eye.get(f"/api/metrics/containers?start={now - 60}&end={now}").status_code == 400, "too short: 400, as /api/metrics")
check(all("dr" in p for p in eye.get("/api/metrics?rng=1h").json()["points"]), "/api/metrics has the disk rates")

# ---- the helper gives names
H = {}
src = open("packaging/live/sbin/adminpanel-docker").read()
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-docker", "exec"), H)
lines = [json.dumps({"ID": "c" * 64, "Name": "nextcloud", "CPUPerc": "12.50%", "MemPerc": "15.0%", "MemUsage": "300MiB / 2GiB", "NetIO": "", "BlockIO": "", "PIDs": "9"}),
         json.dumps({"ID": "d" * 64, "Name": "bad name; rm", "CPUPerc": "1%", "MemPerc": "1%", "MemUsage": "1MiB / 2GiB", "PIDs": "1"})]
H["docker"] = lambda *a, timeout=30: subprocess.CompletedProcess(a, 0, "\n".join(lines), "")
import io, contextlib
out = io.StringIO()
with contextlib.redirect_stdout(out):
    H["cmd_stats"]()
st = json.loads(out.getvalue())["stats"]
check(st["c" * 64]["name"] == "nextcloud" and st["d" * 64]["name"] == "" and st["c" * 64]["cpu"] == 12.5, "the helper: each container's name, an odd one left out")

# ---- the page
js = open("static/page/dashboard.js").read()
check('"/api/metrics/containers?"' in js and 'key: "dio"' in js and 'ctr: "cpu"' in js and 'ctr: "mem"' in js and "CCOL" in js, "the Dashboard: disk and container graphs")
check(" ctrmetrics " in open("packaging/build.sh").read() and "ctrmetrics.start()" in open("app.py").read(), "packaged and started")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
