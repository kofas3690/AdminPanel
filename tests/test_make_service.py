"""7.9.19: "Make it a service" turns an existing Podman container into the systemd service ap-NAME.service (7.9.17) with
the same settings, using Recreate's checks (7.9.18). The container is set aside first and put back as it was if the
service does not start. Checked here with stand-ins; the same code ran against real Podman 4.9.3 with the units that
Quadlet itself generated (settings, health check, volume, network, a variable with $ and %, and the put-back)."""
import contextlib, io, json, os, sys, tempfile, types
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

SRC = (ROOT / "packaging/live/sbin/adminpanel-docker").read_text()
src = SRC.replace("DOCKER, ENGINE = _engine()", 'DOCKER, ENGINE = "/usr/bin/podman", "podman"', 1)
g = {"__name__": "h"}
exec(compile(src[:src.rindex("\nmain()")], "h", "exec"), g)
QD = tempfile.mkdtemp()
g["QUADLET_DIR"] = QD
g["selinux_enforcing"] = lambda: False
CID = "c" * 64
C = json.loads((ROOT / "tests/fixtures/podman/inspect.txt").read_text())[0]
C["Id"] = CID
IMG = {"Id": C["Image"], "Config": {"Cmd": ["/bin/sleep", "3600"], "Labels": {}}}
dcalls, sc = [], []
world = {"running": True, "start_ok": True, "labels": {}}
def R(rc=0, out="", err=""):
    return types.SimpleNamespace(returncode=rc, stdout=out, stderr=err)
def fake_docker(*a, timeout=30):
    dcalls.append(a)
    if a[0] == "ps":
        return R(0, CID + "\n" if "-q" in a and "--filter" not in a else (("d" * 64 + "\n") if world.get("made") else ""))
    if a[:2] == ("network", "ls"):
        return R(0, "net1\npodman\n")
    if a[0] == "inspect" and "--format" in a:
        return R(0, json.dumps(world["labels"]))
    if a[0] == "inspect":
        c = json.loads(json.dumps(C)); c["State"]["Running"] = world["running"]; c["Config"]["Labels"].update(world["labels"])
        return R(0, json.dumps([c]))
    if a[:2] == ("image", "inspect"):
        return R(0, json.dumps([IMG])) if "--format" not in a else R(0, C["Image"])
    return R(0)
def fake_systemctl(*a, timeout=120):
    sc.append(a)
    if a[0] == "start":
        world["made"] = world["start_ok"]
        return R(0) if world["start_ok"] else R(1, "", "Job failed")
    return R(0)
g.update(docker=fake_docker, systemctl=fake_systemctl, services_ok=lambda: True, svc_reason=lambda u, r: "the image's entry point failed")
def call(*a):
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            g["cmd_make_service"](*a)
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()
def steps():
    return [x[:2] if x[0] in ("stop", "rename", "start", "rm") else None for x in dcalls if x[0] in ("stop", "rename", "start", "rm")]

name = C["Name"].lstrip("/")
unit, f = f"ap-{name}.service", Path(QD, f"ap-{name}.container")
# refusals first: nothing is touched
g["services_ok"] = lambda: False
code, _, err = call(CID, "kofi")
check(code == 3 and "Podman 4.5" in err, "without Quadlet: refused")
g["services_ok"] = lambda: True
code, _, err = call(CID, "")
check(code == 3 and "who asked" in err, "who asked is required")
world["labels"] = {"com.docker.compose.project": "shop"}
code, _, err = call(CID, "kofi")
check(code == 3 and "Compose project shop" in err, "a Compose container: refused (Compose runs it)")
world["labels"] = {}
C2 = json.loads(json.dumps(C)); C2["HostConfig"]["PidsLimit"] = 50
saved = C; C = C2
code, _, err = call(CID, "kofi")
check(code == 3 and "a process limit" in err and "Nothing was changed" in err, "what Recreate cannot carry, it cannot either")
C = saved
check(not [x for x in dcalls if x[0] in ("stop", "rename", "rm")] and not f.exists(), "nothing was touched by a refusal")

# it works
dcalls.clear(); sc.clear(); world.update(running=True, start_ok=True, made=False)
code, out, err = call(CID, "kofi")
check(code == 0 and f.exists() and ('"id": "' + "d" * 64) in out, f"made: {err[-200:]}")
check([x[0] for x in dcalls if x[0] in ("stop", "rename", "rm")] == ["stop", "rename", "rm"] and dcalls[[x[0] for x in dcalls].index("rm")] == ("rm", CID),
      "the container is stopped and set aside, and removed once the service runs (its volumes stay)")
check(sc == [("daemon-reload",), ("start", unit)], "systemd reads the file and starts the service")
t = f.read_text()
check("Restart=always" in t and "WantedBy=" in t and "Its restart policy was Never" in out, "restart Never: as a service it is started at boot and restarted, and it says so")
check('"--network" "net1"' in t and "adminpanel.created-by=kofi" in t, "its settings, and who made it (here: who asked, as the container had no maker)")
code, _, err = call(CID, "kofi")
check(code == 3 and "service file" in err, "a second time: there is a file already")
f.unlink()

# the service does not start: put back
dcalls.clear(); sc.clear(); world.update(running=True, start_ok=False, made=False)
code, out, err = call(CID, "kofi")
ren = [x for x in dcalls if x[0] == "rename"]
check(code == 1 and "did not start: the image's entry point failed" in err and "back as it was" in err, f"a service that does not start: {err[-200:]}")
check(not f.exists() and ("stop", unit) in sc and len(ren) == 2 and ren[1] == ("rename", CID, name) and ("start", CID) in dcalls and ("rm", CID) not in dcalls,
      "its file goes, the container gets its name back and is started again, and is never removed")

# a stopped container: a stopped service
dcalls.clear(); sc.clear(); world.update(running=False, start_ok=True, made=False)
code, out, err = call(CID, "kofi")
check(code == 0 and not [x for x in sc if x[0] == "start"] and not [x for x in dcalls if x[0] == "stop"] and g["pseudo_id"](unit) in out,
      "a stopped container becomes a stopped service (not started), listed by the service's id")
f.unlink()

# the panel, the page, sudo
check('"can_service": bool(not svc and services_ok()' in SRC, "the details say whether it can be made a service")
check('a[0] == "make-service"' in SRC, "the helper's command")
cp = (ROOT / "containers.py").read_text()
check('@router.post("/make-service")' in cp and '"make-service"), daemon=True' in cp and '"container_make_service"' in cp, "the panel runs it as a job, and audits it")
check('"/api/containers/make-service"' in (ROOT / "roles.py").read_text(), "administrators only")
check("adminpanel-docker make-service *," in (ROOT / "packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker").read_text(), "the sudo rule")
js = (ROOT / "static/page/container.js").read_text()
check('c.can_service) a.append(button("Make it a service", makeService' in js and 'job(b, "/api/containers/make-service"' in js, "the button on the details page")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
