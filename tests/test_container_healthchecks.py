"""7.9.18: health checks of a container's own, alerts for container services, and Recreate with Podman.
- The Run form can give a container a health check (a shell command, how often, after how many failures it is
  unhealthy): Docker's and Podman's --health-cmd and friends. Recreate, automatic updates and services carry it over.
- Container alerts count systemd's restarts of a service (7.9.17: each restart is a new container, whose own count is 0),
  and report a service that systemd gave up on, which has no container left.
- Recreate refused every Podman container: Podman puts a process limit, /dev/shm size, runtime "oci", working folder,
  stop signal and timeout, variables and the network mode "bridge" on each one by itself. Those are now told apart from
  real settings. Checked here with real Podman 4.9.3 inspect output (tests/fixtures/podman/inspect.txt)."""
import contextlib, io, json, os, sys, tempfile, types
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.environ["ADMINPANEL_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(ROOT))
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

SRC = (ROOT / "packaging/live/sbin/adminpanel-docker").read_text()
def helper(engine):
    src = SRC.replace("DOCKER, ENGINE = _engine()", f'DOCKER, ENGINE = "/usr/bin/{engine}", "{engine}"', 1)
    g = {"__name__": "h"}
    exec(compile(src[:src.rindex("\nmain()")], "h", "exec"), g)
    g["selinux_enforcing"] = lambda: False
    g["docker"] = lambda *a, timeout=30: types.SimpleNamespace(returncode=0, stdout="net1\npodman\n", stderr="")
    return g
def run(fn, *a):
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            r = fn(*a)
        except SystemExit as e:
            code, r = e.code, None
    return code, r, err.getvalue()

# the health check's arguments
g = helper("docker")
code, a, _ = run(g["health_args"], {"cmd": "curl -fsS http://localhost/ || exit 1", "interval": 60, "retries": 5, "start": 20})
check(a == ["--health-cmd", "curl -fsS http://localhost/ || exit 1", "--health-interval", "60s", "--health-timeout", "10s",
            "--health-retries", "5", "--health-start-period", "20s"], f"a health check: Docker's flags, in seconds: {a}")
check(run(g["health_args"], None)[1] == [] and run(g["health_args"], {})[1] == [], "none: no flags")
for h, why in (({"cmd": ""}, "one line"), ({"cmd": "a\nb"}, "one line"), ({"cmd": "x" * 1001}, "one line"),
               ({"cmd": "true", "interval": 2}, "interval"), ({"cmd": "true", "retries": 0}, "retries"), ({"cmd": "true", "every": 5}, "A health check is"),
               ({"cmd": "true", "interval": True}, "interval")):
    code, _, err = run(g["health_args"], h)
    check(code == 3 and why in err, f"refused: {h} ({why})")
spec = {"image": "nginx:1.27", "name": "web", "by": "boss", "health": {"cmd": "true", "interval": 15}}
code, a, err = run(g["build_run"], spec)
check(code == 0 and "--health-cmd" in a and a[a.index("--health-interval") + 1] == "15s", f"build_run passes it on: {err}")

# carried over by Recreate (Docker's inspect keeps it in nanoseconds)
hc = {"Test": ["CMD-SHELL", "pg_isready -U postgres"], "Interval": 30_000_000_000, "Timeout": 5_000_000_000, "Retries": 4, "StartPeriod": 0}
check(g["health_spec"](hc) == {"cmd": "pg_isready -U postgres", "interval": 30, "timeout": 5, "retries": 4, "start": 0}, "a shell health check becomes a description again")
check(g["health_spec"]({"Test": ["CMD", "pg_isready"]}) is None and g["health_spec"]({"Test": ["NONE"]}) is None, "the exec form and NONE cannot")
check(g["health_spec"]({"Test": ["CMD-SHELL", "true"], "Interval": 1_500_000_000}) is None, "nor an interval that is not whole seconds")
check(g["health_view"](hc) == {"test": "pg_isready -U postgres", "interval": 30, "retries": 4} and g["health_view"](None) is None, "the details page's words")

# Recreate with Podman: a container from the Run form, as Podman 4.9.3 inspects it
gp = helper("podman")
c = json.loads((ROOT / "tests/fixtures/podman/inspect.txt").read_text())[0]
img = {"Config": {"Cmd": ["/bin/sleep", "3600"], "Labels": {"org.opencontainers.image.title": "testbox"}}}
spec, labels, probs = gp["spec_from"](c, img)
check(probs == [], f"a Podman container can be recreated (Podman's own defaults are not settings): {probs}")
check(spec["network"] == "net1" and spec["env"] == [] and spec["restart"] == "no", f"its network, and none of Podman's own variables: {spec['network']} {spec['env']}")
c2 = json.loads(json.dumps(c))
c2["Config"]["Healthcheck"] = {"Test": ["CMD-SHELL", "test -e /tmp/ok"], "Interval": 45_000_000_000, "Retries": 3}
c2["HostConfig"]["PidsLimit"] = 100
spec2, _, probs2 = gp["spec_from"](c2, img)
check(spec2.get("health", {}).get("cmd") == "test -e /tmp/ok" and spec2["health"]["interval"] == 45, "its health check is carried over")
check(probs2 == ["a process limit"], f"a process limit set by hand still counts: {probs2}")
gd = helper("docker")
_, _, probs3 = gd["spec_from"](c, img)
check("the runtime oci" in probs3, "with Docker, the same values are still settings of its own")

# services: their state for the alerts
gp["svc_all"] = lambda: {"ap-web.service": ("web", {"spec": {}}), "ap-db.service": ("db", {"spec": {}})}
gp["systemctl"] = lambda *a, timeout=120: types.SimpleNamespace(returncode=0, stderr="", stdout={
    "ap-web.service": "ActiveState=active\nSubState=running\nResult=success\nNRestarts=4\nExecMainStatus=0\n",
    "ap-db.service": "ActiveState=failed\nSubState=failed\nResult=exit-code\nNRestarts=5\nExecMainStatus=1\n"}[a[-1]])
sv = gp["svc_health"]()
check(sv[0] == {"unit": "ap-web.service", "name": "web", "active": "active", "sub": "running", "result": "success", "restarts": 4, "exit_code": 0}
      and sv[1]["active"] == "failed" and sv[1]["exit_code"] == 1, f"each service's state and restart count: {sv}")

# the alerts
import containerhealth as ch
ch._ncpu = lambda: 1
def row(name, **kw):
    r = {"id": "a" * 64, "name": name, "image": "x", "status": "running", "restarting": False, "started": "", "finished": "0001-01-01T00:00:00Z",
         "exit_code": 0, "oom_killed": False, "health": "", "failing_streak": 0, "health_output": "", "restarts": 0, "restart_policy": "",
         "memory_limit": 0, "project": ""}
    r.update(kw)
    return r
world = {}
ch._run = lambda *a, timeout=90: world["h"] if a[0] == "health" else {"stats": {}}
cfg = dict(ch.DEFAULTS)
def svc(name, active="active", sub="running", n=0, code=0):
    return {"unit": f"ap-{name}.service", "name": name, "active": active, "sub": sub, "result": "success", "restarts": n, "exit_code": code}
t = 1_000_000
world["h"] = {"running": True, "containers": [row("web")], "services": [svc("web", n=1)]}
ch.sample(now=t, cfg=cfg)
for i, n in enumerate((2, 3, 4)):
    world["h"] = {"running": True, "containers": [row("web")], "services": [svc("web", n=n)]}
    ch.sample(now=t + 60 * (i + 1), cfg=cfg)
f = ch.findings(now=t + 240, cfg=cfg)
check([x["id"] for x in f] == ["ctr-restarting:web"] and "3 times" in f[0]["detail"], f"systemd restarting a service is a restart loop: {f}")
world["h"] = {"running": True, "containers": [], "services": [svc("web", "activating", "auto-restart", 5, 1)]}
ch.sample(now=t + 300, cfg=cfg)
f = ch.findings(now=t + 300, cfg=cfg)
check([x["id"] for x in f] == ["ctr-restarting:web"] and "journalctl -u ap-web.service" in f[0]["detail"], f"between two containers it is still reported: {f}")
world["h"] = {"running": True, "containers": [], "services": [svc("web", "failed", "failed", 5, 1)]}
ch.sample(now=t + 3600 * 2, cfg=cfg)
f = ch.findings(now=t + 3600 * 2, cfg=cfg)
check([x["id"] for x in f] == ["ctr-svcfailed:web"] and f[0]["severity"] == "critical" and "code 1" in f[0]["detail"], f"a service systemd gave up on: {f}")
check(ch.findings(now=t + 3600 * 2, cfg=dict(cfg, muted=["web"]))[0]["muted"] is True, "muting works for it too")
world["h"] = {"running": True, "containers": [row("web")], "services": [svc("web", n=5)]}
ch.sample(now=t + 3600 * 3, cfg=cfg)
check(ch.findings(now=t + 3600 * 3, cfg=cfg) == [], "back up and quiet: nothing")
world["h"] = {"running": True, "containers": [row("plain", restarts=0)]}
ch.sample(now=t + 3600 * 4, cfg=cfg)
check(ch.findings(now=t + 3600 * 4, cfg=cfg) == [] and "web" not in ch._mem["restarts"], "a removed service is forgotten; an older helper (no services) still works")
me = (ROOT / "mobileevents.py").read_text()
check('"ctr-svcfailed": "container_exited"' in me, "the phone hears of a failed service as a stopped container")

# the panel and the page
cp = (ROOT / "containers.py").read_text()
check("class Health(BaseModel)" in cp and "health: Optional[Health] = None" in cp and 'if not spec["health"]:' in cp, "the panel accepts a health check")
html = (ROOT / "static/containers.html").read_text()
js = (ROOT / "static/page/containers.js").read_text()
check('id="nhkind"' in html and "function healthHttp" in js and "spec.health = {" in js, "the Run form has a health check")
check('["Health check", c.healthcheck' in (ROOT / "static/page/container.js").read_text(), "the details page shows it")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
