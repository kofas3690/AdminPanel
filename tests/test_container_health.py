"""Container alerts (6.84.0): the Docker helper's `health` (one docker inspect, nothing secret), and what the watcher makes
of it over time: unhealthy, a restart loop, out of memory (kept an hour after a restart), stopped with an error (not
for docker stop), high CPU (of the whole server) and memory for some minutes; muted and off; the alerts page, the phone
events, the routes (settings for administrators) and the page."""
import json, os, sys, tempfile, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

# --- the helper
src = open("packaging/live/sbin/adminpanel-docker").read()
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-docker", "exec"), H)
A_, B_ = "a" * 64, "b" * 64
INSPECT = [{"Id": A_, "Name": "/web", "Config": {"Image": "nginx:1.27", "Env": ["PASSWORD=hunter2"], "Labels": {"com.docker.compose.project": "shop", "secret": "x"}},
            "State": {"Status": "running", "Restarting": False, "StartedAt": "2026-12-02T10:00:00.1Z", "FinishedAt": "0001-01-01T00:00:00Z", "ExitCode": 0,
                      "OOMKilled": False, "Health": {"Status": "unhealthy", "FailingStreak": 4, "Log": [{"Output": "old"}, {"Output": "\x1b[31mcurl: (7) Failed to connect\x1b[0m\n"}]}},
            "RestartCount": 2, "HostConfig": {"RestartPolicy": {"Name": "unless-stopped"}, "Memory": 0}},
           {"Id": "not-an-id", "Name": "/x"}]
calls = []
def fake_docker(*a, timeout=30):
    calls.append(a)
    if a[:2] == ("ps", "-aq"):
        return types.SimpleNamespace(returncode=0, stdout=A_ + "\nnonsense\n", stderr="")
    if a[0] == "inspect":
        return types.SimpleNamespace(returncode=0, stdout=json.dumps(INSPECT), stderr="")
    raise AssertionError(a)
H["docker"] = fake_docker
H["DOCKER"] = "/bin/sh"                          # exists
import io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    H["cmd_health"]()
h = json.loads(buf.getvalue())
check(calls[1] == ("inspect", A_), f"one inspect, only for real ids: {calls}")
w = h["containers"]
check(len(w) == 1 and w[0]["name"] == "web" and w[0]["health"] == "unhealthy" and w[0]["failing_streak"] == 4 and w[0]["restarts"] == 2, f"the helper: {w}")
check(w[0]["health_output"] == "curl: (7) Failed to connect" and w[0]["project"] == "shop", f"the last check's words, without colours: {w[0]['health_output']!r}")
check("hunter2" not in buf.getvalue() and "secret" not in buf.getvalue(), "no environment and no labels but the project")
H["DOCKER"] = "/no/such/docker"
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    H["cmd_health"]()
check(json.loads(buf.getvalue())["installed"] is False, "no Docker: an answer, not an error")
check('"health"' in src and 'if a == ["health"]' in src, "the command exists")
check("/usr/local/sbin/adminpanel-docker health," in open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker").read(), "sudo allows it, with no arguments")

# --- the watcher, over time
import containerhealth as ch
ch._ncpu = lambda: 2
def row(name, cid, **kw):
    r = {"id": cid, "name": name, "image": "x", "status": "running", "restarting": False, "started": "", "finished": "0001-01-01T00:00:00Z",
         "exit_code": 0, "oom_killed": False, "health": "", "failing_streak": 0, "health_output": "", "restarts": 0, "restart_policy": "unless-stopped",
         "memory_limit": 0, "project": ""}
    r.update(kw); return r
world = {"cs": [], "stats": {}}
def fake(*a, timeout=90):
    if a == ("health",):
        return {"installed": True, "running": True, "containers": world["cs"]}
    if a == ("stats",):
        world["stats_asked"] = world.get("stats_asked", 0) + 1
        return {"stats": world["stats"]}
    raise AssertionError(a)
ch._run = fake
def ids(now):
    return sorted(f["id"] for f in ch.findings(now=now))

T = 1_800_000_000
world["cs"] = [row("web", A_, health="unhealthy", failing_streak=4, health_output="line one\ncurl failed"), row("db", B_)]
ch.sample(now=T)
f = {x["id"]: x for x in ch.findings(now=T)}
check(list(f) == ["ctr-unhealthy:web"], f"unhealthy: {list(f)}")
check(f["ctr-unhealthy:web"]["severity"] == "critical" and "4 times" in f["ctr-unhealthy:web"]["detail"] and "curl failed" in f["ctr-unhealthy:web"]["detail"]
      and f["ctr-unhealthy:web"]["link"] == "/container.html?id=" + A_ and f["ctr-unhealthy:web"]["kind"] == "container-health", f"its words: {f}")

# a restart loop: 3 restarts in 15 minutes, counted from the last count before the window
world["cs"] = [row("web", A_), row("db", B_, restarts=5)]
ch.sample(now=T + 60)
for i, n in enumerate((6, 7, 8)):
    world["cs"] = [row("web", A_), row("db", B_, restarts=n)]
    ch.sample(now=T + 1200 + i * 60)
check("ctr-restarting:db" in ids(T + 1320), f"3 restarts in 15 minutes: {ids(T + 1320)}")
world["cs"] = [row("web", A_), row("db", B_, restarts=8)]
ch.sample(now=T + 1200 + 16 * 60)
check("ctr-restarting:db" not in ids(T + 1200 + 16 * 60), "quiet for 15 minutes: no longer a loop")
world["cs"] = [row("web", A_), row("db", B_, status="restarting", restarting=True, restarts=8, exit_code=1)]
ch.sample(now=T + 3000)
f = {x["id"]: x for x in ch.findings(now=T + 3000)}
check("ctr-restarting:db" in f and "code 1" in f["ctr-restarting:db"]["detail"], f"Docker says restarting: {f}")

# out of memory: shown while Docker says so, and for an hour after it started again
world["cs"] = [row("web", A_), row("db", B_, status="exited", oom_killed=True, exit_code=137, finished="2056-01-01T00:00:00Z")]
ch.sample(now=T + 4000)
check(ids(T + 4000) == ["ctr-oom:db"], f"out of memory (and not also 'stopped with an error'): {ids(T + 4000)}")
world["cs"] = [row("web", A_), row("db", B_)]
ch.sample(now=T + 4060)
check(ids(T + 4060) == ["ctr-oom:db"], "still told after it started again")
ch.sample(now=T + 4000 + 3700)
check(ids(T + 7700) == [], f"gone after an hour: {ids(T + 7700)}")

# stopped with an error, within a day; not for docker stop (137/143) or an old stop
from datetime import datetime, timezone
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.123456789Z")
world["cs"] = [row("web", A_, status="exited", exit_code=1, finished=iso(T + 7700)), row("db", B_, status="exited", exit_code=143, finished=iso(T + 7700))]
ch.sample(now=T + 7800)
f = {x["id"]: x for x in ch.findings(now=T + 7800)}
check(list(f) == ["ctr-exited:web"] and f["ctr-exited:web"]["severity"] == "warning" and "code 1" in f["ctr-exited:web"]["title"], f"stopped with an error: {f}")
check(ids(T + 7700 + 86400 + 60) == [], "a day later it is not news any more")
check(ch._when("0001-01-01T00:00:00Z") == 0 and ch._when("garbage") == 0 and ch._when(iso(T)) == T, "Docker's times")

# CPU (of the whole server: 2 CPUs) and memory, only after their minutes
world["cs"] = [row("web", A_), row("db", B_)]
world["stats"] = {A_: {"cpu": 192.0, "mem_pct": 10.0}, B_: {"cpu": 150.0, "mem_pct": 95.5}}
ch.sample(now=T + 9000)
check(ids(T + 9000) == [], "not at once")
check(ids(T + 9000 + 5 * 60) == ["ctr-mem:db"], f"memory after 5 minutes: {ids(T + 9300)}")
ch.sample(now=T + 9000 + 10 * 60)
f = {x["id"]: x for x in ch.findings(now=T + 9600)}
check(sorted(f) == ["ctr-cpu:web", "ctr-mem:db"], f"CPU after 10 minutes, 192% of 2 CPUs is 96%; 150% is 75%: {sorted(f)}")
check("96%" in f["ctr-cpu:web"]["title"] and "this server's memory" in f["ctr-mem:db"]["title"], f"{f['ctr-cpu:web']['title']} / {f['ctr-mem:db']['title']}")
world["stats"] = {A_: {"cpu": 20.0, "mem_pct": 10.0}, B_: {"cpu": 1.0, "mem_pct": 95.5}}
ch.sample(now=T + 9700)
check(ids(T + 9700) == ["ctr-mem:db"], "below the limit once: the CPU alert goes, and its minutes start again")
world["cs"] = [row("web", A_)]
ch.sample(now=T + 9800)
check(ids(T + 9800) == [] and "db" not in ch._mem["over"] and "db" not in ch._mem["restarts"], "a removed container is forgotten")

# settings: muted, off, no stats when off
world["cs"] = [row("web", A_, health="unhealthy")]
ch.store["cfg"] = {**ch.DEFAULTS, "muted": ["web"]}
ch.sample(now=T + 9900)
f = ch.findings(now=T + 9900)
check(len(f) == 1 and f[0]["muted"] is True, "muted: still found, marked muted")
import alerts
cfg, active, muted = alerts.scan()
check(not any(a["id"].startswith("ctr-") for a in active) and any(a["id"] == "ctr-unhealthy:web" for a in muted), "the Alerts page: under muted, nobody told")
ch.store["cfg"] = {**ch.DEFAULTS}
cfg, active, muted = alerts.scan()
check(any(a["id"] == "ctr-unhealthy:web" for a in active), "the Alerts page shows it")
ch.store["cfg"] = {**ch.DEFAULTS, "enabled": False}
check(ch.findings(now=T + 9900) == [], "off: nothing")
world["stats_asked"] = 0
ch.sample(now=T + 9960)
check(world["stats_asked"] == 1 and ch.findings(now=T + 9960) == [],
      "off: still one docker stats a minute, for the resource history (7.9.23), but no alerts")
ch.store["cfg"] = {**ch.DEFAULTS}
def broken(*a, timeout=90):
    raise RuntimeError("Cannot connect to the Docker daemon")
ch._run = broken
ch.sample(now=T + 10000)
check(ch._mem["ok"] is False and "Docker daemon" in ch._mem["error"], "Docker down: said, never raised")
ch._run = fake

# the phone
import mobileevents
for aid, t in (("ctr-unhealthy:web", "container_unhealthy"), ("ctr-restarting:web", "container_restarting"), ("ctr-oom:web", "container_oom"),
               ("ctr-exited:web", "container_exited"), ("ctr-cpu:web", "container_cpu_high"), ("ctr-mem:web", "container_memory_high")):
    check(mobileevents.classify({"id": aid, "kind": "container-health", "container": "web"}) == (t, "container", "web", "containers", None), f"phone: {aid} → {t}")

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
ch.sample(now=T + 10100)
j = op.get("/api/containers/health").json()
check(j["ok"] is True and j["settings"]["cpu"] == 90 and j["findings"][0]["id"] == "ctr-unhealthy:web", f"anyone signed in may look: {j}")
good = {"enabled": True, "cpu": 80, "cpu_minutes": 15, "mem": 95, "mem_minutes": 3, "muted": ["web", "web"]}
check(op.put("/api/containers/health/settings", json=good).status_code == 403, "operators may not change them")
r = web.put("/api/containers/health/settings", json=good)
check(r.status_code == 200 and r.json()["muted"] == ["web"] and ch.settings()["cpu"] == 80, f"saved: {r.text}")
check(web.put("/api/containers/health/settings", json={**good, "cpu": 5}).status_code == 422, "CPU at least 10%")
check(web.put("/api/containers/health/settings", json={**good, "muted": ["../etc"]}).status_code == 400, "a muted name must be a container name")
import glob
check(any("container_alert_settings" in open(p, errors="replace").read() for p in glob.glob(d + "/**", recursive=True) if os.path.isfile(p)), "the change is in the audit log")

# the page and the package
html = open("static/containers.html").read(); js = open("static/page/containers.js").read()
check('id="hbar"' in html and 'id="hform"' in html and 'id="hmuted"' in html, "the bar and the settings")
check('api("/api/containers/health")' in js and '"/api/containers/health/settings"' in js and "loadHealth(); setInterval(loadHealth, 60000)" in js, "the page uses them")
check("containerhealth" in open("packaging/build.sh").read() and "containerhealth.start_watcher()" in open("app.py").read(), "packaged and started")

print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
