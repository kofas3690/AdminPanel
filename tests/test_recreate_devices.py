"""7.9.39: Recreate (and Update all, automatic updates, Make it a service) carry a container's devices and extra groups
over: --device /dev/dri:/dev/dri and --group-add render, as Jellyfin and Plex use for hardware transcoding. Before, such a
container could not be updated from the panel at all. Only from a container that has them already: a new container
(run, the Run form) still cannot ask for a device or a group. A device must be under /dev; anything odd is still refused
by name, with nothing changed. GPUs (--gpus) are still refused."""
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
def helper(engine="docker"):
    src = SRC.replace("DOCKER, ENGINE = _engine()", f'DOCKER, ENGINE = "/usr/bin/{engine}", "{engine}"', 1)
    g = {"__name__": "h"}
    exec(compile(src[:src.rindex("\nmain()")], "h", "exec"), g)
    g["selinux_enforcing"] = lambda: False
    g["docker"] = lambda *a, timeout=30: types.SimpleNamespace(returncode=0, stdout="bridge\n", stderr="")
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

g = helper()
DRI = {"PathOnHost": "/dev/dri", "PathInContainer": "/dev/dri", "CgroupPermissions": "rwm"}
check(g["devices_of"]([DRI]) == [{"host": "/dev/dri", "container": "/dev/dri", "perms": "rwm"}], "Docker's /dev/dri")
check(g["devices_of"]([{"PathOnHost": "/dev/dri/renderD128", "PathInContainer": "", "CgroupPermissions": ""}])
      == [{"host": "/dev/dri/renderD128", "container": "/dev/dri/renderD128", "perms": ""}], "Podman's: no path in the container means the same one; no permissions said")
check(g["devices_of"](None) == [] and g["devices_of"]([]) == [], "none: nothing")
for bad in ([{"PathOnHost": "/etc/shadow"}], [{"PathOnHost": "/dev/../etc/shadow"}], [{"PathOnHost": "/dev/sda", "CgroupPermissions": "rwx"}],
            [{"PathOnHost": "/dev/sda", "CgroupPermissions": "rrw"}], [{"PathOnHost": "/dev/sda", "PathInContainer": "relative"}],
            [{"PathOnHost": "/dev/sda b"}], [{"PathOnHost": "/dev//sda"}], ["/dev/sda"], [DRI] * 21):
    check(g["devices_of"](bad) is None, f"cannot be carried over: {str(bad)[:70]}")
check(g["groups_of"](["render", "video", "44"]) == ["render", "video", "44"] and g["groups_of"](None) == [], "groups: names and numbers")
for bad in (["a b"], ["-x"], ["x" * 33], ["$(id)"], ["g"] * 11):
    check(g["groups_of"](bad) is None, f"group refused: {bad[:2]}")

# build_run: passes them on, and checks them again
spec = {"image": "lscr.io/linuxserver/jellyfin:latest", "name": "jellyfin", "by": "boss",
        "devices": [{"host": "/dev/dri", "container": "/dev/dri", "perms": "rwm"}, {"host": "/dev/dri/renderD128", "container": "/dev/dri/renderD128", "perms": ""}],
        "group_add": ["render"]}
code, a, err = run(g["build_run"], spec)
check(code == 0 and "/dev/dri:/dev/dri:rwm" in a and "/dev/dri/renderD128:/dev/dri/renderD128" in a and a[a.index("--group-add") + 1] == "render", f"--device and --group-add: {err}")
for d in ([{"host": "/etc/passwd", "container": "/x", "perms": ""}], [{"host": "/dev/sda", "container": "/dev/sda"}, "x"], "/dev/sda",
          [{"host": "/dev/sda", "container": "/dev/sda", "perms": "", "extra": 1}]):
    code, _, err = run(g["build_run"], dict(spec, devices=d, group_add=[]))
    check(code == 3 and "A device is a path under /dev" in err, f"refused in build_run: {str(d)[:60]}")
code, _, err = run(g["build_run"], dict(spec, devices=[], group_add=["a b"]))
check(code == 3 and "An extra group" in err, "an odd group: refused in build_run")

# a new container cannot ask for them
for k, v in (("devices", [{"host": "/dev/dri", "container": "/dev/dri", "perms": ""}]), ("group_add", ["render"])):
    g2 = helper()
    sys_stdin = sys.stdin
    sys.stdin = io.StringIO(json.dumps({"image": "alpine", "by": "boss", k: v}))
    try:
        code, _, err = run(g2["cmd_run"])
    finally:
        sys.stdin = sys_stdin
    check(code == 3 and "A new container cannot be given devices" in err, f"run (the Run form) refuses {k}: {err.strip()[:80]}")

# Recreate: Jellyfin with /dev/dri and the render group, as docker inspect shows it
c = {"Name": "/jellyfin", "Image": "sha256:" + "1" * 64, "Config": {"Image": "lscr.io/linuxserver/jellyfin:latest", "Env": ["PUID=1000"], "Cmd": None, "Labels": {}},
     "HostConfig": {"RestartPolicy": {"Name": "unless-stopped"}, "NetworkMode": "bridge", "PortBindings": {"8096/tcp": [{"HostIp": "", "HostPort": "8096"}]},
                    "Binds": [], "Devices": [DRI], "GroupAdd": ["render"], "LogConfig": {"Type": "json-file", "Config": {}}},
     "NetworkSettings": {"Networks": {"bridge": {}}}, "Mounts": []}
img = {"Config": {"Env": [], "Cmd": ["/init"], "Labels": {}}}
spec, labels, probs = g["spec_from"](c, img)
check(probs == [] and spec.get("devices") == [{"host": "/dev/dri", "container": "/dev/dri", "perms": "rwm"}] and spec.get("group_add") == ["render"],
      f"Jellyfin can be recreated, its device and group kept: {probs}")
spec["by"] = "boss"                                  # as Recreate sets it after the check
code, a, err = run(g["build_run"], spec, labels)
check(code == 0 and "--device" in a and "--group-add" in a, "and its new container gets them")
c["HostConfig"]["Devices"] = [{"PathOnHost": "/etc/shadow", "PathInContainer": "/x"}]
check(g["spec_from"](c, img)[2] == ["a device the panel cannot carry over"], "an odd device is still refused, by name")
c["HostConfig"]["Devices"], c["HostConfig"]["DeviceRequests"] = [DRI], [{"Driver": "nvidia", "Count": -1}]
check(g["spec_from"](c, img)[2] == ["GPUs (--gpus)"], "GPUs are still refused")

# a service (Podman): the unit file carries them
gp = helper("podman")
gp["services_ok"] = lambda: True
code, text, err = run(gp["quadlet_text"], dict(spec, restart="always"))
check(code == 0 and '"--device" "/dev/dri:/dev/dri:rwm"' in text and '"--group-add" "render"' in text, f"Make it a service: in PodmanArgs: {err}")

# Podman: the real 4.9.3 inspect output, unchanged
cp = json.loads((ROOT / "tests/fixtures/podman/inspect.txt").read_text())[0]
_, _, probs = gp["spec_from"](cp, {"Config": {"Cmd": ["/bin/sleep", "3600"], "Labels": {"org.opencontainers.image.title": "testbox"}}})
check(probs == [], f"a Podman container: as before: {probs}")
check('("Devices", "devices")' not in SRC and '("GroupAdd", "extra groups")' not in SRC, "no longer on the list of what Recreate refuses")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
