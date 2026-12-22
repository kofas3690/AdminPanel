"""7.9.68: the Overview page's meters. The health score follows the phone app's rules (so both show the same number),
the capacity meter lists the real filesystems (/ first, each once, at most four), the temperature comes from the hottest
sensor or is None, and the page draws everything without HTML from the server."""
import os, sys, tempfile, types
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
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "eye": {"hash": ph.hash("Eye!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import meters, fsusage, metrics, alerts, backupcheck, reboot
from app import app

# --- the score: the phone app's rules (lib/health.dart), case by case
s = meters.score
check(s(0, 0, 50, 40, 10, False, "ok")["score"] == 100, "nothing wrong: 100")
r = s(0, 2, 50, 40, 10, True, "ok")
check(r["score"] == 100 - 16 - 3 and r["word"] == "Fair", f"2 warnings and a restart: 81, Fair: {r}")
check([x["why"] for x in r["reasons"]] == ["2 warnings", "A restart is needed"], "the reasons, biggest first")
check(s(3, 0, None, None, None, False, None)["score"] == 40, "critical alerts take 25 each, at most 60")
check(s(9, 9, 99, 99, 99, True, "failed", alerts_known=False)["score"] == 0, "never below 0")
check(s(0, 0, 90, 92, 96, False, "none")["score"] == 100 - 10 - 5 - 5 - 5, "disk 85+, memory 90+, CPU 95+, no backup yet")
check(s(0, 0, 96, 96, 0, False, "failed")["score"] == 100 - 20 - 10 - 15, "disk 95+, memory 95+, a failed backup")
check(s(0, 0, 50, 50, 50, False, "running")["score"] == 100 and s(0, 0, 50, 50, 50, False, None)["score"] == 100, "a running backup, or none set up, costs nothing")
check(s(0, 0, 50, 50, 50, False, "ok", alerts_known=False)["score"] == 95, "alerts that cannot be read: -5")
# --- the health reading, from the real modules (with their helpers answering)
# 7.9.71: with fixed readings of this machine too. The real ones counted: a small test server under the release check's
# load had memory at 95% or more, which outranked the one warning this checks for ("FAIL one warning lowers it").
meters.psutil = types.SimpleNamespace(virtual_memory=lambda: types.SimpleNamespace(percent=40.0), disk_usage=lambda p: types.SimpleNamespace(percent=50.0),
                                      cpu_percent=lambda interval=None: 10.0, sensors_temperatures=lambda: {})
alerts.scan = lambda: ({}, [{"severity": "warning", "title": "x"}], [])
backupcheck.brief = lambda: {"schedule": "daily", "last": {"ok": True, "t": 1}}
reboot.info = lambda: {"required": False}
meters._cache.update(t=0, v=None)
h = meters.health()
check(h["reasons"][0]["why"] == "1 warning", f"one warning lowers it: {h}")
alerts.scan = lambda: ({}, [], [])
check(meters.health() is h, "kept for a few seconds (the alert scan is not cheap)")
meters._cache.update(t=0, v=None)
alerts.scan = lambda: (_ for _ in ()).throw(RuntimeError("boom"))
check(any(x["why"] == "Alerts could not be read" for x in meters.health()["reasons"]), "a scan that fails is said, not hidden")

# --- the filesystems
fsusage.mounts = lambda: [{"device": "/dev/sdb1", "mount": "/data", "fstype": "ext4"}, {"device": "/dev/sda1", "mount": "/", "fstype": "ext4"},
                          {"device": "/dev/sdb1", "mount": "/srv/bind", "fstype": "ext4"}, {"device": "/dev/sdc1", "mount": "/stuck", "fstype": "ext4"},
                          {"device": "/dev/sdd1", "mount": "/a", "fstype": "xfs"}, {"device": "/dev/sde1", "mount": "/b", "fstype": "xfs"},
                          {"device": "/dev/sdf1", "mount": "/c", "fstype": "xfs"}]
sizes = {"/data": 900, "/": 100, "/srv/bind": 900, "/a": 50, "/b": 40, "/c": 30}
fsusage.stat = lambda m: ("stuck", None) if m == "/stuck" else ("ok", {"total": sizes[m], "used": sizes[m] // 2, "free": sizes[m] // 2, "percent": 50.0})
shown, more = meters.disks()
check([x["mount"] for x in shown] == ["/", "/data", "/a", "/b"] and more == 1, f"/ first, then the biggest; a bind mount once; a stuck one left out; four and how many more: {[x['mount'] for x in shown]} +{more}")

# --- the temperature
T = types.SimpleNamespace
meters.psutil = types.SimpleNamespace(sensors_temperatures=lambda: {"coretemp": [T(label="Core 0", current=48.0, high=84.0, critical=100.0), T(label="Core 1", current=55.5, high=84.0, critical=100.0)],
                                                                    "acpi": [T(label="", current=200.0, high=None, critical=None)]},
                                      virtual_memory=__import__("psutil").virtual_memory, disk_usage=__import__("psutil").disk_usage, cpu_percent=__import__("psutil").cpu_percent)
t = meters.temperature()
check(t == {"c": 55.5, "high": 84.0, "critical": 100.0, "label": "Core 1"}, f"the hottest believable sensor, with its limits: {t}")
meters.psutil.sensors_temperatures = lambda: {}
check(meters.temperature() is None, "no sensors (a virtual machine): None")

# --- the route: any signed-in role may read it; signed out may not
metrics._disk_bytes = lambda: (1000, 2000)
def login(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
r = login("eye", "Eye!pass1234").get("/api/meters")
j = r.json()
check(r.status_code == 200 and set(j) == {"time", "health", "disks", "more_disks", "temp", "io"} and j["io"] == {"read": 1000, "write": 2000}, f"a viewer reads it: {sorted(j)}")
check(TestClient(app, base_url="https://testserver").get("/api/meters").status_code == 401, "signed out: refused")

# --- the page
js = open("static/page/meters.js").read()
html = open("static/index.html").read()
check("innerHTML" not in js and "insertAdjacentHTML" not in js, "the page writes text only (no HTML from the server)")
check('id="meters" hidden' in html and '<script src="/page/meters.js"></script>' in html, "the meters are on the Overview page")
i, c, h = html.index('id="meters"'), html.index('class="cards"'), html.index('id="hist"')
check(c < i < h and 'id="cpuspark"' in html and 'id="hist"' in html, "under the cards and above the graphs, which stay")
check("document.hidden" in js and "setInterval(tick, 5000)" in js, "every 5 seconds, and not while the page is hidden")
check("meters" in open("packaging/build.sh").read().split("MODULES=(")[1].split(")")[0].split(), "the module is packaged")
if fails:
    raise SystemExit(f"{len(fails)} failed")
print("ALL OK")
