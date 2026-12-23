"""7.9.87: a system service that holds a large share of the memory, or keeps growing (polkitd reached 6 GB in 11 days
on one server). Reads each service's own memory from cgroup v2 (a stand-in tree here), keeps 36 hours of readings,
raises "big" and "growing" alerts with the service named, mutes by service, and tells the phone (service_memory_high,
opening that service, and a calm event when it clears). Writes the app's fixture."""
import json, os, sys, tempfile
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
CG = tempfile.mkdtemp(); os.environ["ADMINPANEL_CGROUP"] = CG
sys.path.insert(0, os.getcwd())
from pathlib import Path
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import servicemem as S
GB, MB = 1024 ** 3, 1024 ** 2
TOTAL = 8 * GB
Path(CG, "cgroup.controllers").write_text("cpu memory pids\n")
def svc(path, anon):
    p = Path(CG, "system.slice", path); p.mkdir(parents=True, exist_ok=True)
    (p / "memory.stat").write_text(f"anon {anon}\nfile 999999999\nkernel 4096\n")
svc("polkit.service", 600 * MB)
svc("sshd.service", 5 * MB)
svc("system-getty.slice/getty@tty1.service", 2 * MB)
svc("app.slice/web.service", 40 * MB)
Path(CG, "system.slice", "docker-abc.scope").mkdir()
r = S.read()
check(r.get("polkit.service") == 600 * MB and r.get("sshd.service") == 5 * MB and r.get("getty@tty1.service") == 2 * MB and r.get("web.service") == 40 * MB,
      f"each service's own memory (anon, not the file cache), nested slices too: {r}")
check(not any(k.endswith(".scope") for k in r), "containers and sessions (scopes) are left out")
os.rename(Path(CG, "cgroup.controllers"), Path(CG, "x"))
check(isinstance(S.read(), dict), "without cgroup v2 it adds up the processes instead")
os.rename(Path(CG, "x"), Path(CG, "cgroup.controllers"))

T0 = 1_800_000_000
S.record(T0, {"polkit.service": 600 * MB, "sshd.service": 5 * MB})
check(set(S._hist["units"]) == {"polkit.service"}, "small services are not remembered")
a = S.alerts(now=T0 + 60, total=TOTAL)
check(a == [], f"600 MB of 8 GB: no alert {a}")
S.record(T0 + 600, {"polkit.service": int(2.2 * GB)})
a = S.alerts(now=T0 + 660, total=TOTAL)
check(len(a) == 1 and a[0]["id"] == "svcmem:polkit.service" and a[0]["severity"] == "warning" and a[0]["kind"] == "service-memory"
      and a[0]["unit"] == "polkit.service" and "2.2 GB" in a[0]["title"] and "(27%)" in a[0]["title"] and a[0]["link"] == "/units.html#unit=polkit.service",
      f"a quarter of the memory: a warning naming the service: {a}")
S.record(T0 + 1200, {"polkit.service": int(6.1 * GB)})
a = S.alerts(now=T0 + 1260, total=TOTAL)
check(a[0]["severity"] == "critical" and "6.1 GB" in a[0]["title"] and "(76%)" in a[0]["title"], f"half or more: critical: {a[0]['title']}")
check(S.alerts(muted=["polkit.service"], now=T0 + 1260, total=TOTAL)[0]["muted"], "muted by service name, as failed services are")
check(S.alerts(now=T0 + 1200 + 4 * S.EVERY, total=TOTAL) == [], "an old reading (stopped service, or no new readings) raises nothing")
check(S.alerts(now=T0 + 1260, total=64 * GB) == [], "the same size on a large server: no alert")

# growing: a steady leak over 24 hours, well under a quarter of the memory
S._hist["units"] = {}
pts = [[T0 + i * 1800, 100 * MB + i * 20 * MB] for i in range(49)]          # 100 MB to 1060 MB in 24 h
for t, b in pts:
    S.record(t, {"leaky.service": b})
now = pts[-1][0] + 60
g = [x for x in S.alerts(now=now, total=TOTAL) if x["unit"] == "leaky.service"]
check(len(g) == 1 and g[0]["id"] == "svcgrow:leaky.service" and g[0]["severity"] == "warning" and "120 MB to 1.0 GB in 24 hours" in g[0]["title"]
      and "in about" in g[0]["detail"], f"a steady rise: a warning with the rise and when it would fill the memory: {g}")
spiky = [[T0 + i * 1800, (900 if i % 2 else 100) * MB + i * MB] for i in range(49)]
check(S.growth(spiky, spiky[-1][0]) is None, "a busy service that goes up and down is not a leak")
check(S.growth([[T0 + i * 1800, 100 * MB + i * MB] for i in range(49)], T0 + 48 * 1800) is None, "a small rise is not worth a warning")
check(S.growth(pts[-12:], pts[-1][0]) is None, "fewer than 12 hours of readings: too early to tell")
check(S.growth([[T0 + i * 1800, 2 * GB + i * 10 * MB] for i in range(49)], T0 + 48 * 1800) is None, "rising but not doubling: no warning")

# kept on disk, forgotten when stopped or after 36 hours
S._hist.update(loaded=False, units={})
check(len(S.alerts(now=now, total=TOTAL)) == 1, "the readings are kept on disk (a restart of the panel keeps the history)")
S.record(now, {"other.service": 50 * MB})
check("leaky.service" not in S._hist["units"], "a service that stopped is forgotten (a restart of it starts afresh)")
S.record(now + 600, {"other.service": 50 * MB}); S.record(now + 37 * 3600, {"other.service": 50 * MB})
check(len(S._hist["units"]["other.service"]) == 1, "readings older than 36 hours are dropped")
check(S.size(1536 * MB) == "1.5 GB" and S.size(300 * MB) == "300 MB", "sizes read well")

# in the alert list, never breaking it
import alerts, psutil
S._hist["units"] = {"polkit.service": [[T0, int(6.1 * GB)]]}
alerts.disk_alerts = alerts.fill_alerts = alerts.memory_alerts = alerts.failed_alerts = alerts.smart_alerts = lambda cfg: []
orig = S.alerts
S.alerts = lambda muted=(), now=None, total=None: orig(muted, T0 + 60, TOTAL)
check(any(a["id"] == "svcmem:polkit.service" for a in alerts.scan()[1]), "alerts.scan has it")
S.alerts = lambda *a, **k: 1 / 0
check(isinstance(alerts.scan()[1], list), "a failing reading never hides the other alerts")
S.alerts = orig

# the phone: an event that opens the service, and a calm one when it clears
import mobileevents as E, reboot, fixturesave
E.security_names = lambda: []
reboot.info = lambda now=None: {"required": False, "days": None, "packages": []}
M = {"a": []}
alerts.scan = lambda: ({}, list(M["a"]), [])
def events():
    rows = E.q("SELECT type, severity, title, detail, tkind, tname, screen, params FROM events ORDER BY seq")
    return [dict(zip(("type", "severity", "title", "detail", "tkind", "tname", "screen", "params"), r)) for r in rows]
BIG = orig(["x"], T0 + 60, TOTAL)[0]
M["a"] = [BIG]; E.sweep(force=True)
ev = events()
check(len(ev) == 1 and ev[0]["type"] == "service_memory_high" and ev[0]["severity"] == "critical" and ev[0]["tkind"] == "service"
      and ev[0]["tname"] == "polkit.service" and ev[0]["screen"] == "service" and json.loads(ev[0]["params"]) == {"name": "polkit.service"},
      f"the phone is told, and the event opens the service: {ev}")
M["a"] = [{**BIG, "severity": "warning"}]; E.sweep(force=True)
check(not any(e["type"] == "service_memory_normal" for e in events()), "smaller but still big: not cleared")
M["a"] = []; E.sweep(force=True)
ev = events()
check(ev[-1]["type"] == "service_memory_normal" and ev[-1]["severity"] == "ok" and ev[-1]["title"] == "polkit.service is back to a normal size"
      and ev[-1]["screen"] == "service", f"a calm event when it clears (restarted): {ev[-1]}")
FIX = os.environ.get("FIXDIR")
if FIX:                             # the two events as the phone receives them (GET /api/mobile/v1/events), for the app's test
    class R:
        status_code, headers = 200, {}
        def __init__(self, b): self.b = b
        def json(self): return self.b
    rows = E.q("SELECT seq, ts, type, severity, title, detail, tkind, tname, screen, params, muted FROM events ORDER BY seq")
    fixturesave.save(FIX, "service_memory_events_787", R({"ok": True, "data": {"events": [E.view(r, False) for r in rows]}}))
js = Path("static/page/alerts.js").read_text()
check('a.kind === "service-memory"' in js, "the Alerts page offers Mute for it")
check("servicemem" in Path("packaging/build.sh").read_text().split("MODULES=(")[1].split(")")[0], "the module is in the package")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
