"""7.9.26: updates for containers on a schedule (7.9.24). Recreate and automatic updates used to start a waiting job
for a moment (made with "run", then stopped), cut a running job off, or skip it every day as "not running". Now:
a container doing its scheduled run is left alone (nothing downloaded or changed); one waiting is made again with
"docker create", not started and not watched, and its timer stays; a Podman service on a schedule only gets the new
image, for its next run. Any stopped container is made again with "create" too. Checked here with stand-ins."""
import io, contextlib, json, os, sys, tempfile, time, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

class Refused(Exception):
    def __init__(self, msg, code): super().__init__(msg); self.code = code

src = open("packaging/live/sbin/adminpanel-docker").read()
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-docker", "exec"), H)
H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg, code))
H["make_missing"] = lambda: None
H["SLEEP"] = lambda s: None
H["TIMER_DIR"] = tempfile.mkdtemp()
H["svc_for"] = lambda cid: None
H["known"] = lambda cid: None
OLD, NEW, CID, NID = "sha256:" + "1" * 64, "sha256:" + "2" * 64, "a" * 64, "b" * 64
IMG = {"Id": OLD, "Config": {"Env": ["PATH=/usr/bin"], "Cmd": ["/app"], "User": "", "Labels": {}, "Entrypoint": None, "WorkingDir": ""}}
def ctr(running):
    return {"Id": CID, "Name": "/job", "Image": OLD, "State": {"Running": running},
            "Config": {"Image": "alpine:3.20", "Env": ["PATH=/usr/bin"], "Cmd": ["sh", "-c", "echo hi"], "User": "", "Labels": {},
                       "Entrypoint": None, "WorkingDir": "", "Tty": False, "OpenStdin": False},
            "HostConfig": {"PortBindings": {}, "RestartPolicy": {"Name": "no", "MaximumRetryCount": 0}, "NetworkMode": "bridge", "Memory": 0,
                           "NanoCpus": 0, "ShmSize": 67108864, "Privileged": False, "CapAdd": None, "LogConfig": {"Type": "json-file", "Config": {}},
                           "Runtime": "runc", "PidMode": "", "IpcMode": "private"},
            "Mounts": [], "NetworkSettings": {"Networks": {"bridge": {}}}}
calls, pulls, now = [], [], {"c": ctr(False)}
def fake(*a, timeout=30):
    calls.append(a)
    ok = lambda out="": types.SimpleNamespace(returncode=0, stdout=out, stderr="")
    if a[:3] == ("ps", "-a", "-q"):
        return ok(CID + "\n")
    if a[0] == "inspect" and "{{.Name}}" in a:
        return ok("/job\n")
    if a[0] == "inspect" and "{{.State.Running}}" in a:
        return ok("true\n" if now["c"]["State"]["Running"] else "false\n")
    if a[0] == "inspect" and "--format" in a:
        return ok(json.dumps({"Running": True, "Restarting": False, "ExitCode": 0}) + "|0\n")
    if a[0] == "inspect":
        return ok(json.dumps([now["c"]]))
    if a[:2] == ("image", "inspect") and a[2] == "--format":
        return ok((NEW if pulls else OLD) + "\n")       # a newer image once it is downloaded
    if a[:2] == ("image", "inspect"):
        return ok(json.dumps([IMG]))
    if a[:2] == ("network", "ls"):
        return ok("bridge\n")
    if a[0] in ("run", "create"):
        return ok(NID + "\n")
    return ok()
H["docker"] = fake
H["stream_pull"] = lambda ref: (pulls.append(ref), 0)[1]
sysd = []
H["systemctl"] = lambda *a, timeout=120: (sysd.append(a), types.SimpleNamespace(returncode=0, stdout="", stderr=""))[1]
def run(fn, *a):
    calls.clear(); pulls.clear(); sysd.clear(); o = io.StringIO()
    try:
        with contextlib.redirect_stdout(o):
            H[fn](*a)
        return o.getvalue(), 0
    except Refused as e:
        return o.getvalue() + str(e), e.code
timer = os.path.join(H["TIMER_DIR"], "ap-job.timer")
def scheduled(on):
    if on:
        open(timer, "w").write(H["TIMER_HEAD"] + " (7.9.24): the schedule of the container job.\n[Timer]\nOnCalendar=daily\n")
    elif os.path.exists(timer):
        os.unlink(timer)

# ---- Docker: a job waiting for its next run
scheduled(True); now["c"] = ctr(False)
out, code = run("cmd_recreate", CID, "boss")
mk = [c for c in calls if c[0] in ("run", "create")]
check(code == 0 and len(mk) == 1 and mk[0][0] == "create" and "-d" not in mk[0], f"waiting: made again with docker create, not run: {code} {mk} {out[-300:]}")
check(("start", NID) not in calls and ("stop", NID) not in calls and not [c for c in calls if c[0] == "start"], "and never started (no run outside its schedule)")
check(("rename", CID, "job") not in calls and ("rm", CID) in calls, "the old one removed, not put back")
check(os.path.exists(timer) and not sysd, "its timer stays, untouched")
check("Its schedule stays as it was; the next run uses the new image." in out, "says so")
check(mk[0][-3:] == ("sh", "-c", "echo hi"), "with the same command")

# ---- Docker: a job in the middle of its run
now["c"] = ctr(True)
out, code = run("cmd_recreate", CID, "boss")
check(code == 3 and "doing its scheduled run now" in out and not pulls and not [c for c in calls if c[0] in ("stop", "rename", "run", "create", "rm")],
      f"running its job: refused, nothing downloaded or changed: {code} {out[-200:]}")
out, code = run("cmd_recreate", CID, "system", 60)
check(code == 3 and not pulls, "the same for an automatic update")

# ---- Docker: automatic update of a waiting job: not watched
now["c"] = ctr(False)
out, code = run("cmd_recreate", CID, "system", 60)
check(code == 0 and "nothing to watch: its schedule starts the new one" in out and "Watching" not in out
      and not [c for c in calls if c[0] == "inspect" and "{{json .State}}|{{.RestartCount}}" in c], f"automatic: made, not watched: {out[-300:]}")

# ---- Docker: any stopped container is made again without being started
scheduled(False); now["c"] = ctr(False)
out, code = run("cmd_recreate", CID, "boss", 60)
mk = [c for c in calls if c[0] in ("run", "create")]
check(code == 0 and mk and mk[0][0] == "create" and not [c for c in calls if c[0] in ("start", "stop")] and "nothing to watch." in out
      and "schedule" not in out, f"a stopped container without a schedule: create too: {out[-200:]}")
# ---- a running one without a schedule: as before
now["c"] = ctr(True)
out, code = run("cmd_recreate", CID, "boss", 60)
mk = [c for c in calls if c[0] in ("run", "create")]
check(code == 0 and mk and mk[0][:2] == ("run", "-d") and "Watching the new container for 60 seconds" in out and "stayed up" in out,
      f"a running container: run -d and watched, as before: {out[-200:]}")

# ---- the helper's autoupdate command: a scheduled container between runs is let through
def main(*argv):
    sys.argv = ["adminpanel-docker", *argv]
    return run("main")
scheduled(False); now["c"] = ctr(False)
out, code = main("autoupdate", CID, "system", "60")
check(code == 3 and "Only a running container, or one on a schedule" in out, f"stopped, no schedule: refused as before: {out[-200:]}")
scheduled(True)
out, code = main("autoupdate", CID, "system", "60")
check(code == 0 and [c for c in calls if c[0] == "create"], f"stopped, on a schedule: updated: {out[-200:]}")

# ---- Podman: a service on a schedule
unit = "ap-job.service"
SPEC = {"spec": {"image": "docker.io/library/alpine:3.20", "name": "job"}}
pid = H["pseudo_id"](unit)
H["svc_for"] = lambda cid: (unit, "job", SPEC, cid == CID)
scheduled(True); now["c"] = ctr(True)
out, code = run("cmd_recreate", CID, "boss")
check(code == 3 and "doing its scheduled run now" in out and not pulls and not sysd, f"Podman, running its job: refused, nothing done: {out[-200:]}")
out, code = run("cmd_recreate", pid, "system", 60)
check(code == 0 and pulls and not [s for s in sysd if s[0] in ("restart", "start")] and "Its next scheduled run uses it." in out,
      f"Podman, waiting: the image downloaded for the next run, the service not started: {out[-200:]}")
check(H["sched_name"](pid) == "job", "the schedule found by a stopped service's own id")

# ---- the panel: which containers an automatic update takes
import autoupdate as AU
cfg = dict(AU.DEFAULTS, enabled=True, containers=["waiting", "busy", "busy2", "off", "web"])
S = {"calendar": "*-*-* 03:00:00", "running": False}
listing = [{"name": "waiting", "id": "1" * 64, "state": "exited", "schedule": S},
           {"name": "busy", "id": "2" * 64, "state": "exited", "schedule": dict(S, running=True)},
           {"name": "busy2", "id": "5" * 64, "state": "running", "schedule": S},
           {"name": "off", "id": "3" * 64, "state": "exited", "schedule": None},
           {"name": "web", "id": "4" * 64, "state": "running", "schedule": None}]
results = {"containers": {n: {"status": "update", "remote": "sha256:" + "9" * 64} for n in cfg["containers"]}}
todo, skipped = AU.plan(cfg, results, listing, AU.state())
sk = dict(skipped)
check(sorted(t[1] for t in todo) == ["waiting", "web"], f"updated: the waiting job and the running container: {todo}")
check("scheduled run" in sk.get("busy", "") and "scheduled run" in sk.get("busy2", "") and "not running" in sk.get("off", ""), f"skipped, with why: {skipped}")
check("containers on a schedule while they wait" in open("autoupdate.py").read(), "described")

# ---- the pages
js = open("static/page/container.js").read()
check("if (c.schedule) {" in js and "c.schedule.running" in js and "its schedule stays" in js, "Recreate on the details page says what happens to a job")
check("(on a schedule: updated between its runs)" in open("static/page/containers.js").read(), "the automatic-update form marks jobs")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
