"""7.9.29: the runs of a container on a schedule. The helper reads the job's service journal (one systemd invocation is
one run): when each began and ended, how it ended (structured fields of a current systemd, or the words of an older one
such as RHEL 8's 239), and what one run wrote. A failed last run is one alert, "The job NAME failed its last run", in
place of "stopped with an error", "its service failed" and the failed systemd unit, until a run ends well; the phone hears
container_job_failed. The routes, the sudo rule and the Runs tab."""
import io, contextlib, hashlib, json, os, sys, tempfile, types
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
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-docker", "exec"), H)
H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg))
H["TIMER_DIR"] = tempfile.mkdtemp()
H["known"] = lambda cid: None
H["svc_for"] = lambda cid: None
CID = "a" * 64
H["docker"] = lambda *a, timeout=30: types.SimpleNamespace(returncode=0, stdout="/nightly\n" if "{{.Name}}" in a else "", stderr="")
open(os.path.join(H["TIMER_DIR"], "ap-nightly.timer"), "w").write(H["TIMER_HEAD"] + " (7.9.24): the schedule of the container nightly.\n[Timer]\nOnCalendar=*-*-* 03:00:00\n")
open(os.path.join(H["TIMER_DIR"], "ap-other.timer"), "w").write("# someone else's timer\n")

R1, R2, R3, R4, R5 = "1" * 32, "2" * 32, "3" * 32, "4" * 32, "5" * 32
U = "ap-nightly.service"
def mgr(t, inv, msg, **kw):                       # a line systemd itself wrote about the unit
    return {"__REALTIME_TIMESTAMP": str(t * 1_000_000), "_PID": "1", "UNIT": U, "INVOCATION_ID": inv, "MESSAGE": msg, **kw}
def out(t, inv, msg):                             # a line the run wrote
    return {"__REALTIME_TIMESTAMP": str(t * 1_000_000), "_SYSTEMD_UNIT": U, "_SYSTEMD_INVOCATION_ID": inv, "MESSAGE": msg}
T = 1_800_000_000
J = [
    # R1: ended well (a current systemd: structured fields)
    mgr(T, R1, "Starting ap-nightly.service - AdminPanel scheduled run of the container nightly...", JOB_TYPE="start"),
    out(T + 1, R1, "backing up /data"), out(T + 30, R1, "done, 4 files"),
    mgr(T + 31, R1, "ap-nightly.service: Deactivated successfully.", MESSAGE_ID="7ad2d189f7e94e70a38c781354912448"),
    mgr(T + 31, R1, "Finished ap-nightly.service - AdminPanel scheduled run of the container nightly.", JOB_TYPE="start", JOB_RESULT="done"),
    # R2: failed with exit code 2 (a current systemd)
    mgr(T + 86400, R2, "Starting ap-nightly.service - ...", JOB_TYPE="start"),
    out(T + 86401, R2, "\x1b[31merror: /data is not mounted\x1b[0m"),
    mgr(T + 86402, R2, "ap-nightly.service: Main process exited, code=exited, status=2/INVALIDARGUMENT", EXIT_CODE="exited", EXIT_STATUS="2"),
    mgr(T + 86402, R2, "ap-nightly.service: Failed with result 'exit-code'.", UNIT_RESULT="exit-code"),
    mgr(T + 86402, R2, "Failed to start ap-nightly.service - ...", JOB_TYPE="start", JOB_RESULT="failed"),
    # R3: an older systemd (RHEL 8): words only, killed by a signal
    mgr(T + 2 * 86400, R3, "Starting AdminPanel scheduled run of the container nightly..."),
    out(T + 2 * 86400 + 5, R3, "working"),
    mgr(T + 2 * 86400 + 600, R3, "ap-nightly.service: Main process exited, code=killed, status=9/KILL"),
    mgr(T + 2 * 86400 + 600, R3, "ap-nightly.service: Failed with result 'signal'."),
    mgr(T + 2 * 86400 + 600, R3, "Failed to start AdminPanel scheduled run of the container nightly."),
    # R4: the journal lost its end (rotated): not known
    out(T + 3 * 86400, R4, "half a run"),
    # R5: running now
    mgr(T + 4 * 86400, R5, "Starting ap-nightly.service - ...", JOB_TYPE="start"),
    out(T + 4 * 86400 + 2, R5, "still going"),
    {"__REALTIME_TIMESTAMP": str(T * 1_000_000), "MESSAGE": "no run at all"},
    {"__REALTIME_TIMESTAMP": "bad", "INVOCATION_ID": R1, "MESSAGE": "a bad time"},
    {"__REALTIME_TIMESTAMP": str((T + 40) * 1_000_000), "_SYSTEMD_INVOCATION_ID": R1, "MESSAGE": [104, 105, 0, 255]},
]
asked = []
def fake_run(args, **kw):
    asked.append(args)
    if args[0] == "journalctl":
        return types.SimpleNamespace(returncode=0, stdout="\n".join(json.dumps(e) for e in J) + "\nnot json\n", stderr="")
    raise AssertionError(args)
H["subprocess"] = types.SimpleNamespace(run=fake_run, DEVNULL=-3, PIPE=-1)
NOW = {"InvocationID": R5, "ActiveState": "activating"}
H["systemctl"] = lambda *a, timeout=60: types.SimpleNamespace(returncode=0, stdout="".join(f"{k}={v}\n" for k, v in NOW.items()), stderr="")

runs = H["job_runs"]("nightly", J)
by = {r["run"]: r for r in runs}
check([r["run"] for r in runs] == [R5, R4, R3, R2, R1], f"newest first: {[r['run'][:1] for r in runs]}")
check(by[R1]["status"] == "ok" and by[R1]["seconds"] == 40 and by[R1]["lines"] == 3 and by[R1]["exit_code"] is None and by[R1]["reason"] == "",
      f"ended well: {by[R1]}")
check(by[R2]["status"] == "failed" and by[R2]["exit_code"] == 2 and by[R2]["reason"] == "exit-code" and by[R2]["lines"] == 1, f"failed, code 2: {by[R2]}")
check(by[R3]["status"] == "failed" and by[R3]["signal"] == "KILL" and by[R3]["exit_code"] is None and by[R3]["reason"] == "signal" and by[R3]["seconds"] == 600,
      f"an older systemd, in words: killed: {by[R3]}")
check(by[R4]["status"] == "unknown", f"its end not in the journal: not known, never guessed: {by[R4]}")
check(by[R5]["status"] == "running", f"the run going on now: {by[R5]}")
NOW["ActiveState"] = "inactive"
check({r["run"]: r for r in H["job_runs"]("nightly", J)}[R5]["status"] == "unknown", "once it is not active, an unfinished run is not known")
NOW["ActiveState"] = "activating"
J2 = [mgr(T + i * 3600, f"{i:032x}", "Starting x", JOB_TYPE="start") for i in range(1, 80)]
check(len(H["job_runs"]("nightly", J2)) == 50, "the last 50 runs")

def helper(fn, *a):
    o = io.StringIO()
    try:
        with contextlib.redirect_stdout(o):
            H[fn](*a)
        return json.loads(o.getvalue()), ""
    except Refused as e:
        return None, str(e)
asked.clear()
x, err = helper("cmd_runs", CID)
check(x and x["name"] == "nightly" and x["unit"] == U and len(x["runs"]) == 5, f"runs: {err} {x and x['unit']}")
check(asked and asked[0][:3] == ["journalctl", "-u", U] and "-o" in asked[0] and "json" in asked[0] and "-31d" in asked[0], f"its own journal only: {asked[:1]}")
x, err = helper("cmd_runlog", CID, R2)
check(x and [l["text"] for l in x["lines"]] == ["Starting ap-nightly.service - ...", "error: /data is not mounted",
      "ap-nightly.service: Main process exited, code=exited, status=2/INVALIDARGUMENT", "ap-nightly.service: Failed with result 'exit-code'.",
      "Failed to start ap-nightly.service - ..."], f"one run's lines, colours taken out: {x and x['lines']}")
check(x["lines"][0]["systemd"] is True and x["lines"][1]["systemd"] is False and x["run"]["status"] == "failed" and x["cut"] == 0, "systemd's own lines marked; its summary")
x, _ = helper("cmd_runlog", CID, R1)
check(x and "hi" in [l["text"].split("\x00")[0] for l in x["lines"]] or any(l["text"].startswith("hi") for l in x["lines"]), "a message given as bytes is read as text")
x, err = helper("cmd_runlog", CID, "9" * 32)
check(x is None and "nothing of that run" in err, "a run the journal no longer has: said so")
x, err = helper("cmd_runlog", CID, "../etc")
check(x is None and "Not a run" in err, "not a run id: refused")
H["docker"] = lambda *a, timeout=30: types.SimpleNamespace(returncode=0, stdout="/web\n", stderr="")
x, err = helper("cmd_runs", CID)
check(x is None and "does not run on a schedule" in err, "a container without a schedule: refused")
H["docker"] = lambda *a, timeout=30: types.SimpleNamespace(returncode=0, stdout="/nightly\n" if "{{.Name}}" in a else "", stderr="")
H["sched_info"] = lambda n: {"calendar": "*-*-* 03:00:00", "next": "Mon", "last": "Sun", "on": True, "running": False, "last_ok": False, "exit_code": 2}
check(H["jobs_now"]() == {"nightly": {"calendar": "*-*-* 03:00:00", "next": "Mon", "last": "Sun", "on": True, "running": False, "last_ok": False,
                                      "exit_code": 2, "unit": U}}, "health: every job of the panel's (not someone else's timer)")
check('"jobs": jobs_now()' in src and 'a[0] == "runs"' in src and 'a[0] == "runlog"' in src, "health gives them; the verbs")
sud = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker").read()
check("adminpanel-docker runs *," in sud and "adminpanel-docker runlog *," in sud, "the sudo rule")

# ---- the alerts
import containerhealth as ch
ch._ncpu = lambda: 2
B_ = "b" * 64
def row(name, cid, **kw):
    r = {"id": cid, "name": name, "image": "x", "status": "running", "restarting": False, "started": "", "finished": "2026-12-13T03:00:02Z",
         "exit_code": 0, "oom_killed": False, "health": "", "failing_streak": 0, "health_output": "", "restarts": 0, "restart_policy": "no",
         "memory_limit": 0, "project": ""}
    r.update(kw); return r
JOB = {"calendar": "*-*-* 03:00:00", "next": "Mon 2026-12-14 03:00:00 UTC", "last": "Sun 2026-12-13 03:00:00 UTC", "on": True, "running": False,
       "last_ok": False, "exit_code": 2, "unit": U}
world = {"cs": [], "jobs": {}, "svcs": []}
ch._run = lambda *a, timeout=90: {"installed": True, "running": True, "containers": world["cs"], "services": world["svcs"], "jobs": world["jobs"]} \
    if a == ("health",) else {"stats": {}}
ch._when = lambda iso: 1_800_000_000
TT = 1_800_000_100
world["cs"] = [row("nightly", CID, status="exited", exit_code=2), row("web", B_, status="exited", exit_code=1)]
world["jobs"] = {"nightly": dict(JOB)}
ch.sample(now=TT)
f = {x["id"]: x for x in ch.findings(now=TT)}
check("ctr-job:nightly" in f and "ctr-exited:nightly" not in f and "ctr-exited:web" in f, f"a failed run: one job alert, not stopped-with-an-error: {list(f)}")
j = f.get("ctr-job:nightly", {})
check(j.get("severity") == "warning" and j.get("title") == "The job nightly failed its last run (code 2)" and j.get("link") == f"/container.html?id={CID}#runs"
      and "Runs tab" in j.get("detail", "") and "Mon 2026-12-14" in j.get("detail", "") and j.get("kind") == "container-health", f"its words, to its Runs tab: {j}")
check(ch.job_units() == {U}, "the job's unit, for the failed units")
world["jobs"]["nightly"]["running"] = True; ch.sample(now=TT)
check("ctr-job:nightly" not in {x["id"] for x in ch.findings(now=TT)}, "while it runs again: no alert yet")
world["jobs"]["nightly"].update(running=False, last_ok=True, exit_code=0); ch.sample(now=TT)
check(not [x for x in ch.findings(now=TT) if "nightly" in x["id"]], "a run that ended well: nothing")
world["jobs"]["nightly"].update(last_ok=None); ch.sample(now=TT)
check(not [x for x in ch.findings(now=TT) if "nightly" in x["id"]], "before its first run: nothing")
# a Podman job: a service with no container between runs, failed after its run
world["cs"] = []
world["svcs"] = [{"name": "nightly", "unit": U, "active": "failed", "sub": "failed", "restarts": 0, "exit_code": 2}]
world["jobs"]["nightly"].update(last_ok=False, exit_code=2); ch.sample(now=TT)
f = {x["id"]: x for x in ch.findings(now=TT)}
pid = hashlib.sha256(("adminpanel-service:" + U).encode()).hexdigest()
check(list(f) == ["ctr-job:nightly"] and f["ctr-job:nightly"]["link"] == f"/container.html?id={pid}#runs", f"Podman: the job alert, not its service failed: {list(f)}")
cfg = dict(ch.DEFAULTS, muted=["nightly"])
check(ch.findings(now=TT, cfg=cfg)[0]["muted"] is True, "muted like any container")

import alerts as AL, units
units.sc = lambda *a: types.SimpleNamespace(returncode=0, stdout=json.dumps([{"unit": U, "description": "x", "sub": "failed"}, {"unit": "nginx.service", "description": "web", "sub": "failed"}]))
fa = [x["unit"] for x in AL.failed_alerts({"muted": []})]
check(fa == ["nginx.service"], f"the failed units: not the job's: {fa}")
import mobileevents as ME
src_me = open("mobileevents.py").read()
check('"ctr-job": "container_job_failed"' in src_me, "the phone: container_job_failed")
t = ME._map({"id": "ctr-job:nightly", "kind": "container-health", "container": "nightly", "severity": "warning"}) if hasattr(ME, "_map") else None
if t is not None:
    check(t[0] == "container_job_failed" and t[3] == "containers", f"mapped: {t}")

# ---- the routes
import containers
seen = []
def fake(*a, timeout=100):
    seen.append(a)
    if a[0] == "runs":
        return types.SimpleNamespace(stdout=json.dumps({"name": "nightly", "unit": U, "runs": runs}))
    if a[0] == "runlog":
        return types.SimpleNamespace(stdout=json.dumps({"name": "nightly", "run": runs[0], "lines": [], "cut": 0}))
    raise AssertionError(a)
containers.run = fake
r = containers.runs(CID, user="eye")
check(r["unit"] == U and seen[-1] == ("runs", CID), "GET /api/containers/runs")
r = containers.runlog(CID, R2, user="eye")
check(seen[-1] == ("runlog", CID, R2), "GET /api/containers/runlog")
from fastapi import HTTPException
for fn, a in ((containers.runs, ("nope",)), (containers.runlog, (CID, "../x")), (containers.runlog, ("nope", R2))):
    try:
        fn(*a, user="eye"); check(False, f"refused: {a}")
    except HTTPException as e:
        check(e.status_code == 400, f"odd values: 400 {a}")
import roles
check(roles.decide("viewer", "GET", "/api/containers/runs") is None and roles.decide("viewer", "GET", "/api/containers/runlog") is None,
      "anyone who may look may read the runs (viewers too)")

# ---- the page
js, html = open("static/page/container.js").read(), open("static/container.html").read()
check('["runs", "Runs"]' in js and "JOB_TABS" in js and "async function drawRuns" in js and "/api/containers/runlog?id=" in js and '<section id="tab-runs"' in html,
      "the Runs tab, only for a container on a schedule")
check("[systemd] " in js and "Download" in js, "a run's lines, systemd's marked, and Download")
doc = open("docs/mobile-api-v1.md").read()
check("container_job_failed" in doc, "the contract names the event")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
