"""7.9.11: the Containers page works with Podman (what RHEL, AlmaLinux and Rocky Linux ship). The containers helper
picks Podman when there is no Docker, or when /usr/bin/docker is only podman-docker's wrapper, and translates the few
commands Podman answers differently. A stand-in podman plays back real Podman 4.9.3 output (tests/fixtures/podman)."""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests/fixtures/podman"
SRC = (ROOT / "packaging/live/sbin/adminpanel-docker").read_text()
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

def helper(docker_kind):
    """A copy of the helper whose /usr/bin/docker and /usr/bin/podman are files in a temp folder."""
    d = Path(tempfile.mkdtemp()); log = d / "log"
    pod = d / "podman"
    pod.write_text(f'''#!/usr/bin/env python3
import sys, os
a = sys.argv[1:]
url = a[:2] if a[:1] == ["--url"] else []
a = a[2:] if url else a
open("{log}", "a").write(("URL " if url else "") + repr(a) + " PATH=" + os.environ.get("PATH", "") + "\\n")
F = "{FIX}"
def out(f): sys.stdout.write(open(os.path.join(F, f)).read())
if a[:2] == ["version", "--format"]: print("4.9.3")
elif a[:1] == ["ps"] and ("-q" in a or "-aq" in a): print("8a3a3ffc290bf63c422e6c732ef1a9b05d305a621a28157d31b3b43001702fae"); print("46da6b2345a573af0be5ba575ca9aabd44098a880820e8113654e8c6c61fde6c")
elif a[:1] == ["ps"]: out("ps.txt" if a[-1].startswith('{{"ID"') else "ps_raw.txt")
elif a[:1] == ["info"]: out("info.txt")
elif a[:1] == ["stats"]: out("stats.txt" if a[-1].startswith('{{"ID"') else "ps_raw.txt")
elif a[:1] == ["inspect"] and len(a) == 2: out("inspect.txt")
elif a[:2] == ["update", "--help"]: print("  -m, --memory string\\n      --cpus float")
elif a[:1] in (["start"], ["stop"], ["restart"]): print(a[1])
else: sys.exit(0)
''')
    pod.chmod(0o755)
    if docker_kind == "wrapper":
        (d / "docker").write_text('#!/bin/sh\\n[ -e /etc/containers/nodocker ] || echo "Emulate Docker CLI using podman." >&2\\nexec /usr/bin/podman "$@"\\n')
    elif docker_kind == "real":
        (d / "docker").write_bytes(b"\\x7fELF fake docker program")
    sock = d / "podman.sock"; sock.write_text("")
    src = SRC.replace('DOCKER = "/usr/bin/docker"', f'DOCKER = "{d}/docker"', 1).replace('PODMAN = "/usr/bin/podman"', f'PODMAN = "{pod}"', 1)
    src = src.replace('PODMAN_SOCK = "/run/podman/podman.sock"', f'PODMAN_SOCK = "{sock}"', 1)
    h = d / "h"; h.write_text(src)
    def run(*args, stdin=""):
        r = subprocess.run([sys.executable, "-I", str(h), *args], capture_output=True, text=True, input=stdin, timeout=60)
        return r.returncode, r.stdout, r.stderr, (log.read_text() if log.exists() else "")
    return run

# the engine
for kind, want in (("none", "podman"), ("wrapper", "podman"), ("real", "docker")):
    run = helper(kind)
    rc, out, err, log = run("list")
    if want == "podman":
        check(rc == 0 and json.loads(out)["engine"] == "podman", f"/usr/bin/docker {kind}: Podman is used")
    else:
        check("engine" not in out or '"engine": "docker"' in out, f"/usr/bin/docker {kind}: Docker is used")

# the list: Podman's own JSON has Id and lists, so the fields are asked by name, and labels come as a map
run = helper("none")
rc, out, err, log = run("list")
d = json.loads(out)
names = [c["name"] for c in d["containers"]]
web1 = next(c for c in d["containers"] if c["name"] == "web1")
check(names == ["web1", "web2"], f"both containers listed: {names}")
check(web1["ports"] == "0.0.0.0:8088->80/tcp" and web1["project"] == "demo" and web1["networks"] == "podman" and web1["status"].startswith("Up"),
      f"ports, Compose project, network and status: {web1['ports']}, {web1['project']}, {web1['networks']}")
check("'{{json .}}'" not in log.split("'ps'")[1].split("\n")[0], "ps asks for the fields by name")
check("PATH=/usr/sbin:/usr/bin:/sbin:/bin" in log, "Podman gets /usr/sbin (netavark runs iptables or nft from there)")

# the overview, in Docker's words
rc, out, err, log = run("overview")
o = json.loads(out)
check(o["engine"] == "podman" and o["version"] == "Podman 4.9.3" and o["containers"] == {"total": 2, "running": 2, "paused": 0, "stopped": 0}
      and o["images"] == 1 and o["driver"] == "overlay" and o["cpus"] == 2 and o["memory"] == 8413356032, f"overview: {o['version']}, {o['containers']}")

# stats
rc, out, err, log = run("stats")
s = json.loads(out)["stats"]
check(len(s) == 2 and all(v["cpu"] is not None and v["pids"] == 1 for v in s.values()), "stats for both containers")

# start, stop, restart go straight through
cid = web1["id"]
for v in ("start", "stop", "restart"):
    rc, out, err, log = run(v, cid)
    check(rc == 0 and f"['{v}', '{cid}']" in log, f"{v}")

# 7.9.14: what changes a container goes to Podman's API service (--url), outside the panel's sandbox; reads do not
run = helper("none")
rc, out, err, log = run("restart", cid)
check(rc == 0 and f"URL ['restart', '{cid}']" in log, "restart goes to Podman's API service (--url)")
rc, out, err, log = helper("none")("list")
check(rc == 0 and "URL " not in log, "the list (reads only) runs directly")
for v in ("start", "stop"):
    rc, out, err, log = helper("none")(v, cid)
    check(rc == 0 and log.count("URL ") == 1, f"{v} through the API service")
ns3 = {"ENGINE": "podman", "DOCKER": "/usr/bin/podman", "PODMAN_SOCK": "/run/podman/podman.sock", "ENV": {}}
exec(SRC[SRC.index("PODMAN_READS = "):SRC.index("def docker(*args")], ns3)
ns3["podman_socket"] = lambda: None
ec = ns3["engine_cmd"]
for a in (["ps", "-a"], ["inspect", "x"], ["logs", "x"], ["stats"], ["info"], ["image", "inspect", "x"], ["update", "--help"]):
    check(ec(a) == ["/usr/bin/podman", *a], f"read: {' '.join(a)}")
for a in (["run", "-d", "x"], ["rm", "x"], ["update", "--memory", "1m", "x"], ["exec", "-it", "x", "sh"], ["pull", "x"]):
    check(ec(a) == ["/usr/bin/podman", "--url", "unix:///run/podman/podman.sock", *a], f"through the API service: {' '.join(a[:2])}")
ns3["ENGINE"] = "docker"
check(ec(["run", "-d", "x"]) == ["/usr/bin/podman", "run", "-d", "x"], "with Docker, nothing changes")
check("SYSTEMD_RUN" not in SRC and '"--pipe"' not in SRC, "no systemd-run (refused on RHEL 10 in 7.9.13)")
check('argv = engine_cmd(["exec"' in SRC and 'subprocess.Popen(engine_cmd(["pull", ref])' in SRC, "the console and pull use it too")
check('subprocess.run(["systemctl", "enable", "--now", "podman.socket"]' in SRC, "podman.socket is turned on when needed")

# the translations, one by one
ns = {}
exec(compile(SRC.split("\ndef labels_of")[0].split("\nDOCKER, ENGINE = _engine()")[0] + "\nENGINE='podman'\n" +
             "PS_FORMAT=" + re.search(r"PS_FORMAT = (\(.*?\))\n", SRC, re.S).group(1) + "\nSTATS_FORMAT=" + re.search(r"STATS_FORMAT = (\(.*?\))\n", SRC, re.S).group(1) + "\n" +
             SRC[SRC.index("def podman_args"):SRC.index("def podman_info")], "x", "exec"), ns)
pa = ns["podman_args"]
check(pa(["ps", "-a", "-q", "--no-trunc", "--filter", "name=^/web1$", "--filter", "status=created"])[5] == "name=^web1$", "a name filter without Docker's leading /")
check(pa(["inspect", "x"]) == ["inspect", "x"] and pa(["logs", "--tail", "5", "x"]) == ["logs", "--tail", "5", "x"], "everything else unchanged")
ns2 = {"ENGINE": "podman"}
exec(SRC[SRC.index("def labels_of"):SRC.index("def podman_restart_on")], ns2)
q, lab = ns2["qualified"], ns2["labels_of"]
for ref, want in (("nginx", "docker.io/library/nginx"), ("nginx:1.27", "docker.io/library/nginx:1.27"), ("linuxserver/plex", "docker.io/linuxserver/plex"),
                  ("ghcr.io/owner/app:1", "ghcr.io/owner/app:1"), ("localhost/testbox:1", "localhost/testbox:1"), ("registry:5000/app", "registry:5000/app"),
                  ("quay.io/podman/hello", "quay.io/podman/hello")):
    check(q(ref) == want, f"image {ref} -> {q(ref)}")
ns2["ENGINE"] = "docker"
check(q("nginx") == "nginx", "with Docker, short names stay as they are")
check(lab({"a": "1"}) == {"a": "1"} and lab("a=1,b=x=y") == {"a": "1", "b": "x=y"} and lab("") == {}, "labels as Docker's text or Podman's map")

# restart policy: Podman 4 cannot change it in place, and says so in words
rc, out, err, log = run("limits", "46da6b2345a573af0be5ba575ca9aabd44098a880820e8113654e8c6c61fde6c", "-", "-", "always")   # web2: not in a Compose project
check(rc == 1 and "Podman 5" in err and "'update', '--restart'" not in log, "Podman 4: the restart policy is not changed, with a reason")

# a restart policy turns on podman-restart.service (Podman has no daemon to bring containers back after a reboot)
check('"systemctl", "enable", "podman-restart.service"' in SRC and SRC.count("podman_restart_on()") == 3, "podman-restart.service after run and update")

# the pages and the package
theme = (ROOT / "static/theme.js").read_text()
check("This server has Podman, which the Containers, Images, Volumes, Networks and Stacks pages use" in theme and 'window.apInstallBtn("podman")' in theme, "theme.js: Podman said, and offered on the RHEL family")
check('o.engine === "podman" ? "Podman" : "Docker"' in (ROOT / "static/page/containers.js").read_text(), "the overview card says Podman")
check('"podman": podman' in (ROOT / "app.py").read_text(), "AP_PKG says whether Podman is there")
sc = (ROOT / "packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
check("runs the Containers, Images, Volumes, Networks and Stacks pages" in sc, "the self-check")
check(", podman," in (ROOT / "packaging/rpm/build-rpm.sh").read_text() and "docker.io | podman" in (ROOT / "packaging/build.sh").read_text(), "suggested by both packages")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
