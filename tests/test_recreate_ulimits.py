"""7.9.37: Recreate (and Update all, automatic updates, Make it a service) carry a container's ulimits over. Found on
testserver1 from the phone: code-server, run with --ulimit nofile=..., could not be recreated: "because it has ulimits".
Docker names them nofile, Podman RLIMIT_NOFILE; -1 is unlimited. An odd one is still refused, with nothing changed."""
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

g = helper("docker")
check(g["ulimits_of"]([{"Name": "nofile", "Soft": 1024, "Hard": 524288}]) == {"nofile": [1024, 524288]}, "Docker's name")
check(g["ulimits_of"]([{"Name": "RLIMIT_NOFILE", "Soft": 1048576, "Hard": 1048576}, {"Name": "RLIMIT_NPROC", "Soft": -1, "Hard": -1}])
      == {"nofile": [1048576, 1048576], "nproc": [-1, -1]}, "Podman's names; -1 is unlimited")
check(g["ulimits_of"](None) == {} and g["ulimits_of"]([]) == {}, "none: nothing")
for bad in ([{"Name": "files", "Soft": 1, "Hard": 2}], [{"Name": "nofile", "Soft": 5, "Hard": 2}], [{"Name": "nofile", "Soft": "1", "Hard": 2}],
            [{"Name": "nofile", "Soft": True, "Hard": 2}], [{"Name": "nofile", "Soft": -1, "Hard": 10}], ["nofile=1:2"]):
    check(g["ulimits_of"](bad) is None, f"cannot be carried over: {bad}")

# build_run passes them on, and checks them again
code, a, err = run(g["build_run"], {"image": "lscr.io/linuxserver/code-server:latest", "name": "code-server", "by": "boss",
                                    "ulimits": {"nproc": [-1, -1], "nofile": [1024, 524288]}})
check(code == 0 and a[a.index("--ulimit") + 1] == "nofile=1024:524288" and "nproc=-1:-1" in a, f"--ulimit, sorted: {err}")
for ul in ({"files": [1, 2]}, {"nofile": [1, 2, 3]}, {"nofile": [9, 2]}, {"nofile": "1:2"}, ["nofile"], {"nofile": ["1", "2"]}):
    code, _, err = run(g["build_run"], {"image": "nginx:1.27", "name": "web", "by": "boss", "ulimits": ul})
    check(code == 3 and "Ulimits are" in err, f"refused: {ul}")
code, a, _ = run(g["build_run"], {"image": "nginx:1.27", "name": "web", "by": "boss", "ulimits": {}})
check(code == 0 and "--ulimit" not in a, "none: no flag")

# Recreate: a Docker container run with --ulimit, as docker inspect shows it
c = {"Name": "/code-server", "Image": "sha256:" + "1" * 64, "Config": {"Image": "lscr.io/linuxserver/code-server:latest", "Env": ["PUID=1000"], "Cmd": None, "Labels": {}},
     "HostConfig": {"RestartPolicy": {"Name": "unless-stopped"}, "NetworkMode": "bridge", "PortBindings": {"8443/tcp": [{"HostIp": "", "HostPort": "8443"}]},
                    "Binds": [], "Ulimits": [{"Name": "nofile", "Soft": 1024, "Hard": 524288}], "LogConfig": {"Type": "json-file", "Config": {}}},
     "NetworkSettings": {"Networks": {"bridge": {}}}, "Mounts": []}
img = {"Config": {"Env": [], "Cmd": ["/init"], "Labels": {}}}
spec, labels, probs = g["spec_from"](c, img)
check(probs == [] and spec.get("ulimits") == {"nofile": [1024, 524288]}, f"code-server can be recreated, its ulimits kept: {probs} {spec.get('ulimits')}")
c["HostConfig"]["Ulimits"] = [{"Name": "nofile", "Soft": 9, "Hard": 2}]
_, _, probs = g["spec_from"](c, img)
check(probs == ["a ulimit the panel cannot carry over"], f"an odd one is still refused, by name: {probs}")
c["HostConfig"]["Ulimits"] = None
spec, _, probs = g["spec_from"](c, img)
check(probs == [] and "ulimits" not in spec, "none: nothing added")

# Podman: the real 4.9.3 inspect output has none, and stays recreatable
gp = helper("podman")
cp = json.loads((ROOT / "tests/fixtures/podman/inspect.txt").read_text())[0]
spec, _, probs = gp["spec_from"](cp, {"Config": {"Cmd": ["/bin/sleep", "3600"], "Labels": {"org.opencontainers.image.title": "testbox"}}})
check(probs == [] and "ulimits" not in spec, f"a Podman container without ulimits: as before: {probs}")
check('("Ulimits", "ulimits")' not in SRC, "no longer on the list of what Recreate refuses")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
