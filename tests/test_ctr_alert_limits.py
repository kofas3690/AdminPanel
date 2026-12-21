"""7.9.61: a container's own CPU and memory alert limits, set on the Dashboard's container graphs, or none at all. The
alert uses them, says so, and opens the Dashboard focused on the container; GET /api/containers/health/limits gives
the graphs what they need to draw them; PUT and DELETE are for administrators; /api/metrics/containers?focus= always
includes the focused container."""
import os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import containerhealth as ch
ch._ncpu = lambda: 4
A_, B_ = "a" * 64, "b" * 64
def row(name, cid, **kw):
    r = {"id": cid, "name": name, "image": "x", "status": "running", "restarting": False, "started": "", "finished": "0001-01-01T00:00:00Z",
         "exit_code": 0, "oom_killed": False, "health": "", "failing_streak": 0, "health_output": "", "restarts": 0, "restart_policy": "unless-stopped",
         "memory_limit": 0, "project": ""}
    r.update(kw); return r
world = {"cs": [row("web", A_), row("db", B_, memory_limit=512 * 1048576)],
         "stats": {A_: {"cpu": 200.0, "mem_pct": 40.0}, B_: {"cpu": 40.0, "mem_pct": 70.0}}}   # web: 50% of 4 cores; db: 10%
def fake(*a, timeout=90):
    if a == ("health",):
        return {"installed": True, "running": True, "containers": world["cs"]}
    if a == ("stats",):
        return {"stats": world["stats"]}
    raise AssertionError(a)
ch._run = fake
def ids(now):
    return sorted(f["id"] for f in ch.findings(now=now))

T = 1_800_000_000
ch.store["cfg"] = {**ch.DEFAULTS}                                     # 90% CPU for 10 minutes, 90% memory for 5
for i in range(12):
    ch.sample(now=T + 60 * i)
check(ids(T + 660) == [], "the defaults: nothing (web at 50% of the CPU, db at 70% of its memory)")

ch.store["limits"] = {"web": {"cpu": 40, "mem": None, "off": False}, "db": {"cpu": None, "mem": 60, "off": False}}
for i in range(12, 24):
    ch.sample(now=T + 60 * i)
f = {x["id"]: x for x in ch.findings(now=T + 60 * 23)}
check(sorted(f) == ["ctr-cpu:web", "ctr-mem:db"], f"their own limits count: {sorted(f)}")
check("its own limit of 40%" in f["ctr-cpu:web"]["detail"] and "its own limit of 60%" in f["ctr-mem:db"]["detail"], "and the alert says so")
check(f["ctr-cpu:web"]["link"] == "/dashboard.html?rng=6h&focus=web#ccpu", f"it opens the Dashboard at its graphs: {f['ctr-cpu:web']['link']}")
check(f["ctr-mem:db"]["kind"] == "container-health" and f["ctr-mem:db"]["container"] == "db", "still a container alert (the phone's types are unchanged)")

ch.store["limits"] = {"web": {"cpu": None, "mem": None, "off": True}, "db": {"cpu": None, "mem": 60, "off": False}}
check(ids(T + 60 * 23) == ["ctr-mem:db"], "no use alerts for web: its alert goes at once")
ch.sample(now=T + 60 * 24)
check("cpu" not in ch._mem["over"].get("web", {}), "and it is not timed any more")
lf = ch.limits_for("web")
check(lf == {"cpu": None, "mem": None, "own": True, "off": True}, f"limits_for off: {lf}")
lf = ch.limits_for("db")
check(lf["cpu"] == 90 and lf["mem"] == 60 and lf["own"] and not lf["own_cpu"] and lf["own_mem"], f"limits_for: a default and its own: {lf}")
check(ch.limits_for("other") == {"cpu": 90, "mem": 90, "own": False, "off": False}, "a container with none of its own: the defaults")

# the routes
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
ch.start_watcher = lambda: None
from app import app
web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert web.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
op = TestClient(app, base_url="https://testserver", client=("203.0.113.8", 4444))
assert op.post("/api/login", json={"username": "op", "password": "Op!pass12345", "code": "123456"}).status_code == 200
ch.store["limits"] = {}

r = op.get("/api/containers/health/limits")
v = r.json()
check(r.status_code == 200 and v["ncpu"] == 4 and v["enabled"] and v["defaults"] == {"cpu": 90, "cpu_minutes": 10, "mem": 90, "mem_minutes": 5}, f"anyone signed in reads them: {v}")
by = {c["name"]: c for c in v["containers"]}
check(by["db"]["mem_base"] == 512 * 1048576 and by["web"]["mem_base"] > 0 and not by["web"]["own"] and by["web"]["running"], "the memory its % is of: its limit, or the server's")
check(op.put("/api/containers/health/limits/web", json={"cpu": 50}).status_code == 403, "an operator cannot change them")
r = web.put("/api/containers/health/limits/web", json={"cpu": 50})
check(r.status_code == 200 and r.json()["cpu"] == 50 and r.json()["mem"] == 90 and r.json()["own"], f"an administrator sets one: {r.json()}")
check(ch.own_limits() == {"web": {"cpu": 50, "mem": None, "off": False}}, "kept, with the other at the default")
check(web.put("/api/containers/health/limits/web", json={"cpu": 5}).status_code == 422 and web.put("/api/containers/health/limits/web", json={"mem": 101}).status_code == 422, "10 to 100 %")
check(web.put("/api/containers/health/limits/..bad", json={"cpu": 50}).status_code in (400, 404), "not a container name")
r = web.put("/api/containers/health/limits/web", json={"off": True, "cpu": 70})
check(r.json()["off"] and ch.own_limits()["web"] == {"cpu": None, "mem": None, "off": True}, "off: no limits kept with it")
r = web.put("/api/containers/health/limits/web", json={})
check("web" not in ch.own_limits() and not r.json()["own"], "nothing of its own: back to the defaults")
web.put("/api/containers/health/limits/gone", json={"mem": 30})
by = {c["name"]: c for c in web.get("/api/containers/health/limits").json()["containers"]}
check(by["gone"]["own"] and by["gone"]["mem"] == 30 and not by["gone"]["running"], "limits of a container that is not there now are listed")
r = web.delete("/api/containers/health/limits/gone")
check(r.status_code == 200 and "gone" not in ch.own_limits(), "Use the defaults removes them")
check(op.delete("/api/containers/health/limits/web").status_code == 403, "and an operator cannot")
aud = "".join(open(os.path.join(d, f), errors="replace").read() for f in os.listdir(d) if f.startswith("audit"))
check(aud.count("container_alert_limits") >= 4, "every change is in the audit log")

# the graphs: the focused container is always among them
import ctrmetrics
now = int(time.time())
rows = [(f"busy{i}", 50.0 + i, 1e8) for i in range(12)] + [("quiet", 0.5, 1e6)]
for k in range(3):
    ctrmetrics.record(rows, now - 300 + 60 * k)
r = web.get("/api/metrics/containers?rng=1h").json()
names = [c["name"] for c in r["containers"]]
check(len(names) == 12 and "quiet" not in names, "the 12 busiest")
r = web.get("/api/metrics/containers?rng=1h&focus=quiet").json()
names = [c["name"] for c in r["containers"]]
check(len(names) == 12 and names[-1] == "quiet" and "busy0" not in names, f"with focus: it takes the place of the least busy: {names}")
r = web.get("/api/metrics/containers?rng=1h&focus=nothere").json()
check(len(r["containers"]) == 12 and "nothere" not in [c["name"] for c in r["containers"]], "a focus with no readings changes nothing")

js = open("static/page/dashboard.js").read()
check("/api/containers/health/limits" in js and "focusLimit" in js and "setFocus" in js and 'searchParams.set("focus"' in js, "the Dashboard focuses, draws and sets them")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
