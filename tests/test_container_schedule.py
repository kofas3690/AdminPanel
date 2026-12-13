"""7.9.24: containers that run on a schedule. The Run form's When can be a schedule (every hour, every day at, every week
on, or a systemd calendar time); the container is made but not started, and a systemd timer (ap-NAME.timer) starts it at
those times; it runs until it finishes. With Docker the timer starts a small unit that runs "docker start -a NAME" on a
container made with "docker create"; with Podman it starts the Quadlet service (7.9.17) with Restart=no. Checked here
with stand-ins; the Podman path also ran against real Podman 4.9.3 with Quadlet's own generated unit."""
import contextlib, io, json, os, sys, tempfile, types, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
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
    g["QUADLET_DIR"], g["TIMER_DIR"] = tempfile.mkdtemp(), tempfile.mkdtemp()
    return g
R = lambda rc=0, out="", err="": types.SimpleNamespace(returncode=rc, stdout=out, stderr=err)
def call(g, fn, *a, stdin=None):
    out, err = io.StringIO(), io.StringIO()
    if stdin is not None:
        sys.stdin = io.StringIO(stdin)
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            g[fn](*a)
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()
CAL = {"daily": "*-*-* 00:00:00", "*-*-* 03:00:00": "*-*-* 03:00:00", "Mon..Fri 18:00": "Mon..Fri *-*-* 18:00:00"}

# Docker
g = helper("docker")
dc, sc = [], []
CID = "e" * 64
def fd(*a, timeout=30):
    dc.append(a)
    if a[0] == "create":
        return R(0, CID + "\n")
    if a[:2] == ("image", "inspect"):
        return R(0)
    if a[0] == "ps":
        return R(0, CID + "\n" if "--filter" not in a else "")
    if a[:2] == ("network", "ls"):
        return R(0, "bridge\n")
    if a[0] == "inspect":
        return R(0, "false job1")
    return R(0)
g["docker"] = fd
g["systemctl"] = lambda *a, timeout=120: (sc.append(a), R(0, ""))[1]
g["have_systemd"] = lambda: True
if not shutil.which("systemd-analyze"):              # without systemd's own reader: a stand-in that knows a few
    _bad = g["bad"]
    g["calendar"] = lambda e: (CAL[e], "Mon 2026-12-14 03:00:00 UTC") if e in CAL else _bad("systemd does not understand the schedule")
spec = {"image": "alpine:3.20", "name": "job1", "by": "boss", "restart": "no", "schedule": "*-*-* 03:00:00", "command": ["sh", "-c", "echo hi"]}
code, out, err = call(g, "cmd_run", stdin=json.dumps(spec))
check(code == 0 and "Made, not started" in out and ('"id": "' + CID) in out, f"Docker: made on a schedule: {err[-200:]}")
cr = next(x for x in dc if x[0] == "create")
check("run" not in cr and "-d" not in cr and cr[-3:] == ("sh", "-c", "echo hi") and any(x.endswith("alpine:3.20") for x in cr), "made with docker create, not run")
u = Path(g["TIMER_DIR"], "ap-job1.service").read_text(); t = Path(g["TIMER_DIR"], "ap-job1.timer").read_text()
check("Type=oneshot" in u and "ExecStart=/usr/bin/docker start -a job1" in u, "its unit runs docker start -a (to the end, with its exit code)")
check("OnCalendar=*-*-* 03:00:00" in t and "Persistent=true" in t and "Unit=ap-job1.service" in t and "WantedBy=timers.target" in t, "the timer")
check(("enable", "--now", "ap-job1.timer") in sc, "switched on")
check(oct(os.stat(Path(g["TIMER_DIR"], "ap-job1.timer")).st_mode & 0o777) == "0o644", "readable unit files")
code, out, err = call(g, "cmd_run", stdin=json.dumps(spec))
check(code == 3 and "already" in err, "the same name twice: refused")
code, out, err = call(g, "cmd_run", stdin=json.dumps(dict(spec, name="job2", restart="unless-stopped")))
check(code == 3 and "Never" in err, "a restart policy: refused (a job runs until it finishes)")
code, out, err = call(g, "cmd_run", stdin=json.dumps(dict(spec, name="job3", schedule="every full moon")))
check(code == 3 and ("does not understand" in err or "calendar time" in err), "a time systemd does not understand: refused")
code, out, err = call(g, "cmd_run", stdin=json.dumps(dict(spec, name="job4", schedule="daily; reboot")))
check(code == 3, "odd characters: refused before systemd is asked")
sc.clear()
code, out, err = call(g, "cmd_remove", CID)
check(code == 0 and ("disable", "--now", "ap-job1.timer") in sc and not Path(g["TIMER_DIR"], "ap-job1.timer").exists()
      and not Path(g["TIMER_DIR"], "ap-job1.service").exists(), "Remove: the container, and its timer and unit")
Path(g["TIMER_DIR"], "ap-hand.timer").write_text("[Timer]\nOnCalendar=daily\n")
check(g["sched_info"]("hand") is None, "a timer the panel did not make: not its business")

# Podman: the Quadlet service, not restarted, not at boot
g = helper("podman")
g["docker"] = fd; g["services_ok"] = lambda: True
sc.clear(); g["systemctl"] = lambda *a, timeout=120: (sc.append(a), R(0, ""))[1]
code, out, err = call(g, "cmd_run", stdin=json.dumps(spec))
q = Path(g["QUADLET_DIR"], "ap-job1.container").read_text()
check(code == 0 and "Restart=no" in q and "[Install]" not in q and Path(g["TIMER_DIR"], "ap-job1.timer").exists()
      and not Path(g["TIMER_DIR"], "ap-job1.service").exists() and not [x for x in dc if x[0] == "create" and x is not cr],
      f"Podman: the Quadlet service without a start at boot, and the timer: {err[-200:]}")
check(g["pseudo_id"]("ap-job1.service") in out, "listed as the stopped service until it runs")

# the panel and the page
cp = (ROOT / "containers.py").read_text()
check('schedule: Optional[str] = Field(None, max_length=100' in cp and '@router.post("/schedule")' in cp and '"container_schedule"' in cp, "the panel: Run form value, and changing it (audited)")
check('"/api/containers/schedule"' in (ROOT / "roles.py").read_text() and "adminpanel-docker schedule *," in (ROOT / "packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker").read_text(), "administrators only; the sudo rule")
js = (ROOT / "static/page/containers.js").read_text()
check('id="nsched"' in (ROOT / "static/containers.html").read_text() and "function schedValue()" in js and "spec.schedule = sched; spec.restart = \"no\"" in js, "the Run form's When")
check('"Running its job" : "Scheduled"' in js and 'button("Change schedule", changeSchedule' in (ROOT / "static/page/container.js").read_text(), "the list's tag and the details page's Change schedule")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
