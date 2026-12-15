"""7.9.34: a time limit and retries for a container on a schedule. A drop-in of the job's service sets the limit
(TimeoutStartSec= for Docker's oneshot, RuntimeMaxSec= for Podman's) and runs `jobend NAME` after every run; after a
failure with tries left it books one more start with systemd-run, counting attempts in /run. The alert waits while a
retry is booked. Checked here with stand-ins (apcheck.py tests it on a real server)."""
import io, contextlib, json, os, sys, tempfile, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

class Refused(Exception):
    pass

src = open("packaging/live/sbin/adminpanel-docker").read()
def helper(engine):
    H = {"__name__": "helper"}
    exec(compile(src.rstrip()[: -len("main()")], "adminpanel-docker", "exec"), H)
    H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg))
    H["ENGINE"] = engine
    H["TIMER_DIR"] = tempfile.mkdtemp()
    H["JOB_STATE"] = tempfile.mkdtemp()
    H["calls"] = []
    H["systemctl"] = lambda *a, timeout=60: (H["calls"].append(("systemctl",) + a), types.SimpleNamespace(returncode=0, stdout="", stderr=""))[1]
    H["docker"] = lambda *a, timeout=60: (H["calls"].append(("docker",) + a), types.SimpleNamespace(returncode=0, stdout="", stderr=""))[1]
    ran = []
    H["subprocess"] = types.SimpleNamespace(run=lambda args, **k: (ran.append(args), types.SimpleNamespace(returncode=0, stdout="", stderr=""))[1],
                                            DEVNULL=-3, PIPE=-1, TimeoutExpired=Exception)
    H["ran"] = ran
    open(os.path.join(H["TIMER_DIR"], "ap-job.timer"), "w").write(H["TIMER_HEAD"] + " (7.9.24): the schedule of the container job.\n[Timer]\nOnCalendar=daily\n")
    return H
def out(H, fn, *a, env=None):
    o = io.StringIO()
    old = dict(os.environ)
    os.environ.update(env or {})
    try:
        with contextlib.redirect_stdout(o):
            H[fn](*a)
        return o.getvalue(), ""
    except Refused as e:
        return o.getvalue(), str(e)
    finally:
        os.environ.clear(); os.environ.update(old)

D, P = helper("docker"), helper("podman")
# ---- the limits are checked
for args, ok in (((0, 0, 0), (0, 0, 0)), ((30, 2, 5), (30, 2, 5)), (("15", "1", "10"), (15, 1, 10)), ((0, 0, 9), (0, 0, 0)), ((1440, 3, 120), (1440, 3, 120))):
    try:
        check(D["limits_ok"](*args) == ok, f"limits {args} -> {ok}")
    except Refused as e:
        check(False, f"limits {args}: {e}")
for args in ((-1, 0, 0), (1441, 0, 0), (0, 4, 5), (0, 1, 0), (0, 1, 121), ("x", 0, 0)):
    try:
        D["limits_ok"](*args); check(False, f"refused {args}")
    except Refused:
        check(True, f"refused {args}")

# ---- the drop-in
lim = D["job_limits_set"]("job", 30, 2, 5)
path = D["dropin_path"]("job")
text = open(path).read()
check(lim == {"timeout": 30, "retries": 2, "retry_wait": 5} and path.endswith("/ap-job.service.d/50-adminpanel-job.conf"), f"written: {lim} {path}")
check(text.startswith(D["TIMER_HEAD"]) and "TimeoutStartSec=30min\nTimeoutStopSec=20s\n" in text and "ExecStopPost=-/usr/local/sbin/adminpanel-docker jobend job\n" in text
      and "RuntimeMaxSec" not in text, f"Docker: the oneshot's start timeout, and jobend after each run: {text}")
check(D["job_limits"]("job") == {"timeout": 30, "retries": 2, "retry_wait": 5}, "read back")
check(("systemctl", "daemon-reload") in D["calls"], "systemd reloaded")
P["job_limits_set"]("job", 20, 0, 0)
pt = open(P["dropin_path"]("job")).read()
check("RuntimeMaxSec=20min\n" in pt and "TimeoutStartSec" not in pt and "jobend job" in pt, f"Podman: the running service's time limit: {pt}")
D["job_limits_set"]("job", 0, 1, 3)
check("TimeoutStartSec" not in open(path).read() and D["job_limits"]("job")["retries"] == 1, "retries only: no limit line")
D["job_limits_set"]("job", 0, 0, 0)
check(not os.path.exists(path) and not os.path.exists(os.path.dirname(path)), "none: the drop-in and its folder go")
check(D["job_limits"]("job") == {"timeout": 0, "retries": 0, "retry_wait": 0}, "none read back")
os.makedirs(os.path.dirname(path), exist_ok=True)
open(path, "w").write("[Service]\nTimeoutStartSec=1min\n")
check(D["job_limits"]("job")["timeout"] == 0, "a drop-in that is not the panel's is not read as its limits")
D["job_limits_set"]("job", 0, 0, 0)
check(os.path.exists(path), "and not removed")
os.unlink(path); os.rmdir(os.path.dirname(path))

# ---- after each run: jobend
D["job_limits_set"]("job", 30, 2, 5)
st = os.path.join(D["JOB_STATE"], "job")
D["calls"].clear()
o, _ = out(D, "cmd_jobend", "job", env={"SERVICE_RESULT": "exit-code", "EXIT_CODE": "exited", "EXIT_STATUS": "3"})
check(open(st).read() == "2" and "Attempt 1 of 3 failed; trying again in 5 minutes (attempt 2)." in o, f"1st failure: try 2 booked: {o}")
r = D["ran"][-1]
check(r[0] == "systemd-run" and "--unit=ap-job-retry" in r and "--on-active=5min" in r and "--timer-property=RemainAfterElapse=no" in r
      and r[-4:] == ["/usr/bin/systemctl", "start", "--no-block", "ap-job.service"], f"booked with systemd-run: {r}")
check(("docker", "stop", "-t", "10", "job") in D["calls"], "Docker: the container is stopped too")
check(("systemctl", "stop", "ap-job-retry.timer") in D["calls"], "an old booking is cleared first")
o, _ = out(D, "cmd_jobend", "job", env={"SERVICE_RESULT": "timeout"})
check(open(st).read() == "3" and "longer than its time limit of 30 minutes" in o and "Attempt 2 of 3 failed" in o, f"2nd: timed out, try 3 booked: {o}")
n = len(D["ran"])
o, _ = out(D, "cmd_jobend", "job", env={"SERVICE_RESULT": "exit-code"})
check(not os.path.exists(st) and "Attempt 3 of 3 failed; no more tries until its next time." in o and len(D["ran"]) == n, f"3rd: no more, nothing booked: {o}")
o, _ = out(D, "cmd_jobend", "job", env={"SERVICE_RESULT": "exit-code"})
check(open(st).read() == "2" and "Attempt 1 of 3" in o, "its next time starts again at 1")
o, _ = out(D, "cmd_jobend", "job", env={"SERVICE_RESULT": "success"})
check(not os.path.exists(st) and o == "", "a run that ends well: the count is gone, nothing said")
D["calls"].clear()
o, _ = out(D, "cmd_jobend", "job", env={"SERVICE_RESULT": "success"})
check(not [c for c in D["calls"] if c[0] == "docker"], "after a good run nothing is stopped")
D["job_limits_set"]("job", 10, 0, 0)
n = len(D["ran"])
o, _ = out(D, "cmd_jobend", "job", env={"SERVICE_RESULT": "timeout"})
check(len(D["ran"]) == n and "time limit of 10 minutes" in o and "Attempt" not in o, f"a limit and no retries: stopped, not tried again: {o}")
P["job_limits_set"]("job", 0, 1, 2)
P["calls"].clear()
o, _ = out(P, "cmd_jobend", "job", env={"SERVICE_RESULT": "exit-code"})
check("Attempt 1 of 2" in o and not [c for c in P["calls"] if c[0] == "docker"], "Podman: retried; its container is removed by Quadlet, not stopped here")
o, _ = out(D, "cmd_jobend", "nobody", env={"SERVICE_RESULT": "exit-code"})
check(o == "", "not a job of the panel's: nothing")
o, _ = out(D, "cmd_jobend", "../x", env={"SERVICE_RESULT": "exit-code"})
check(o == "", "not a name: nothing")

# ---- dropped with the schedule
D["job_limits_set"]("job", 30, 2, 5)
open(st, "w").write("2")
D["calls"].clear()
D["sched_drop"]("job")
check(not os.path.exists(D["dropin_path"]("job")) and not os.path.exists(st) and ("systemctl", "stop", "ap-job-retry.timer") in D["calls"],
      "ending the schedule removes the drop-in, the count and a booked retry")

# ---- made with a schedule, and the rest of Run
for bad_spec in ({"timeout": 2000}, {"retries": 5}, {"retries": 1, "retry_wait": 0}):
    o, err = out(D, "sched_run", dict({"image": "alpine", "name": "x", "restart": "no"}, **bad_spec), "daily")
    check(bool(err) and not [c for c in D["calls"] if c[:2] == ("docker", "create")], f"refused before anything is made: {bad_spec}: {err}")
check('spec.pop("timeout", 0), spec.pop("retries", 0), spec.pop("retry_wait", 0)' in src, "taken out of the description before it is built")
check('bad("A time limit and retries are for a container that runs on a schedule.")' in src, "without a schedule: refused")

# ---- what health and the list say
open(os.path.join(D["TIMER_DIR"], "ap-job.timer"), "w").write(D["TIMER_HEAD"] + " (7.9.24): the schedule of the container job.\n[Timer]\nOnCalendar=daily\n")
D["job_limits_set"]("job", 30, 2, 5)
kv = {"ap-job.timer": "NextElapseUSecRealtime=Mon\nLastTriggerUSec=n/a\nActiveState=active\n",
      "ap-job.service": "Result=timeout\nExecMainStatus=0\nActiveState=failed\nExecMainStartTimestamp=Sun 2026-12-13 22:00:00 GMT\n",
      "ap-job-retry.timer": "ActiveState=active\nNextElapseUSecRealtime=Sun 2026-12-13 22:35:05 GMT\n"}
D["systemctl"] = lambda *a, timeout=60: types.SimpleNamespace(returncode=0, stdout=kv.get(a[-1], ""), stderr="")
i = D["sched_info"]("job")
check(i["timed_out"] is True and i["timeout"] == 30 and i["retries"] == 2 and i["retry_wait"] == 5 and i["retry_at"] == "Sun 2026-12-13 22:35:05 GMT",
      f"the limits, timed out, and when it tries again: {i}")
kv["ap-job-retry.timer"] = "ActiveState=inactive\n"
check(D["sched_info"]("job")["retry_at"] == "", "no retry booked: none")

# ---- the alert waits while a retry is booked
import containerhealth as ch
ch._ncpu = lambda: 2
J = {"calendar": "daily", "next": "Mon", "last": "Sun", "on": True, "running": False, "last_ok": False, "exit_code": 0, "unit": "ap-job.service",
     "timed_out": True, "timeout": 30, "retries": 2, "retry_wait": 5, "retry_at": "Sun 22:35"}
world = {"jobs": {"job": dict(J)}}
ch._run = lambda *a, timeout=90: {"installed": True, "running": True, "containers": [], "services": [], "jobs": world["jobs"]} if a == ("health",) else {"stats": {}}
ch.sample(now=1_800_000_000)
check(not [f for f in ch.findings(now=1_800_000_000) if "job" in f["id"]], "a retry is booked: no alert yet")
world["jobs"]["job"]["retry_at"] = ""
ch.sample(now=1_800_000_000)
f = [x for x in ch.findings(now=1_800_000_000) if x["id"] == "ctr-job:job"]
check(f and f[0]["title"] == "The job job failed its last run (stopped after its time limit of 30 minutes)" and "after 3 tries" in f[0]["detail"],
      f"after the last try: the alert, saying why and how many tries: {f}")

# ---- the panel
import containers, roles
check(roles.decide("operator", "POST", "/api/containers/joblimits") is not None and roles.decide("admin", "POST", "/api/containers/joblimits") is None,
      "administrators only")
sent = []
containers.run = lambda *a, timeout=100: (sent.append(a), types.SimpleNamespace(stdout=json.dumps({"timeout": 30, "retries": 2, "retry_wait": 5}) if a[0] == "joblimits"
    else json.dumps({"containers": [{"id": "a" * 64, "name": "job"}]})))[1]
containers.listing = lambda user: {"containers": [{"id": "a" * 64, "name": "job"}]}
req = types.SimpleNamespace(client=types.SimpleNamespace(host="1.2.3.4"))
r = containers.joblimits(containers.JobLimits(id="a" * 64, timeout=30, retries=2, retry_wait=5), req, user="boss")
check(r == {"timeout": 30, "retries": 2, "retry_wait": 5} and sent[-1] == ("joblimits", "a" * 64, "30", "2", "5"), f"POST /api/containers/joblimits: {sent[-1]}")
from pydantic import ValidationError
for bad_body in ({"timeout": 2000}, {"retries": 4}, {"retry_wait": 0}):
    try:
        containers.JobLimits(id="a" * 64, **bad_body); check(False, f"refused {bad_body}")
    except ValidationError:
        check(True, f"the page's values are checked: {bad_body}")
csrc = open("containers.py").read()
check('for k in ("timeout", "retries", "retry_wait"):           # 7.9.34: only with a schedule' in csrc, "Run without a schedule sends none of them")
sud = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker").read()
check("adminpanel-docker joblimits *," in sud and "jobend" not in sud, "the sudo rule: joblimits (jobend is run by systemd, never through sudo)")
js, js2, html = open("static/page/container.js").read(), open("static/page/containers.js").read(), open("static/containers.html").read()
check("async function changeLimits" in js and '"Time limit and retries"' in js and "Timed out (stopped: it took too long)" in js and "trying again " in js, "the job's page")
check('id="ntimeout"' in html and 'id="nretries"' in html and 'id="nretrywait"' in html and "Object.assign(spec, { timeout: t, retries: rt, retry_wait: w })" in js2, "the Run form")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
