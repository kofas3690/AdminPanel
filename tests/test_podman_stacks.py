"""7.9.14: Stacks and the Compose page work with Podman. Docker Compose's own program talks to Podman's
Docker-compatible socket (DOCKER_HOST), so Podman's service, not the panel, creates the containers. The safety check
also refuses Podman's socket and storage. Stand-ins play back real Docker Compose 5.7.1 and Podman 4.9.3 output."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests/fixtures/podman"
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

TEMPLATE = r'''#!/usr/bin/env python3
import os, sys
a = sys.argv[1:]
open(LOG, "a").write(NAME + " " + repr(a) + " DOCKER_HOST=" + os.environ.get("DOCKER_HOST", "-") + "\n")
def out(f): sys.stdout.write(open(os.path.join(FIX, f)).read())
if NAME == "compose":
    if a[:1] == ["version"]: out("compose_version.txt") if "--short" in a else print("Docker Compose version v5.7.1")
    elif a[:1] == ["ls"]: out("compose_ls.txt")
    elif "config" in a: out("compose_config.txt")
    elif "ps" in a: out("compose_ps.txt")
    else: print("done")
else:
    if a[:2] == ["version", "--format"]: print("4.9.3")
    elif a[:1] == ["ps"] and a[-1].startswith('{"ID"'): out("ps_compose.txt")
    elif a[:1] == ["ps"]: print("")
    else: sys.exit(0)
'''

def helper(name, with_compose=True):
    d = Path(tempfile.mkdtemp()); log = d / "log"; sock = d / "podman.sock"; sock.write_text("")
    for who in ("podman", "compose"):
        f = d / who
        f.write_text(TEMPLATE.replace("LOG,", repr(str(log)) + ",").replace("NAME ==", repr(who) + " ==").replace("NAME +", repr(who) + " +")
                     .replace("os.path.join(FIX,", "os.path.join(" + repr(str(FIX)) + ","))
        f.chmod(0o755)
    src = (ROOT / "packaging/live/sbin" / name).read_text()
    src = src.replace('DOCKER = "/usr/bin/docker"', f'DOCKER = "{d}/docker"', 1).replace('PODMAN = "/usr/bin/podman"', f'PODMAN = "{d}/podman"', 1)
    src = src.replace('PODMAN_SOCK = "/run/podman/podman.sock"', f'PODMAN_SOCK = "{sock}"', 1)
    i = src.index("COMPOSES = ("); j = src.index(")\n", i) + 2
    src = src[:i] + (("COMPOSES = (" + repr(str(d / "compose")) + ",)") if with_compose else "COMPOSES = ()") + "\n" + src[j:]
    h = d / "h"; h.write_text(src)
    def run(*args, stdin=""):
        r = subprocess.run([sys.executable, "-I", str(h), *args], capture_output=True, text=True, input=stdin, timeout=60)
        return r.returncode, r.stdout, r.stderr, (log.read_text() if log.exists() else ""), sock
    return run

# the Compose page
run = helper("adminpanel-compose")
rc, out, err, log, sock = run("list")
d = json.loads(out)
check(rc == 0 and d["compose"] and d["version"] == "5.7.1", f"Compose page: Docker Compose found ({err.strip()[:80]})")
p = d["projects"][0] if d["projects"] else {}
check(p.get("name") == "site3" and p["services"][0]["ports"] == "0.0.0.0:8097->80/tcp", f"Compose page: the project, with its published port from Publishers: {p.get('services')}")
check(f"DOCKER_HOST=unix://{sock}" in log and "compose ['ls'" in log, "Compose runs against Podman's socket, as Docker Compose's own program")
run = helper("adminpanel-compose", with_compose=False)
rc, out, err, log, sock = run("list")
check(rc == 0 and json.loads(out)["compose"] is False, "Compose page: without Docker Compose, it says so")

# Stacks
run = helper("adminpanel-stacks")
rc, out, err, log, sock = run("list")
d = json.loads(out)
check(rc == 0 and d["compose"] is True, "Stacks: Docker Compose found")
# the command lines, directly (a saved stack needs root-owned files)
for name in ("adminpanel-stacks", "adminpanel-compose"):
    s2 = (ROOT / "packaging/live/sbin" / name).read_text()
    ns = {"os": os, "re": __import__("re"), "subprocess": subprocess, "time": __import__("time"), "ENGINE": "podman", "DOCKER": "/usr/bin/podman", "ENV": {},
          "PODMAN_SOCK": "/nonexistent-ok", "COMPOSES": ("/bin/sh",)}
    exec(s2[s2.index("PS_FORMAT = ("):s2.index("\n\n\ndef _engine")], ns)
    exec(s2[s2.index("def compose_bin():"):s2.index("\n\n\n", s2.index("def argv(args):"))], ns)
    ns["podman_socket"] = lambda: None
    a = ns["argv"]
    check(a(["compose", "-p", "x", "restart"]) == ["/bin/sh", "-p", "x", "restart"], f"{name}: compose ARGS is Docker Compose's program with ARGS")
    c = a(["ps", "-a", "--format", "{{json .}}"])
    check(c[0] == "/usr/bin/podman" and c[-1].startswith('{"ID":{{json .ID}}') and '"Labels":{{json .Labels}}' in c[-1], f"{name}: ps asks Podman for the fields by name")
    ns["COMPOSES"] = ()
    check(a(["compose", "ls"]) is None, f"{name}: no Docker Compose: no command (the helper says how to get it)")
    ns["ENGINE"] = "docker"; ns["DOCKER"] = "/usr/bin/docker"
    check(a(["compose", "ls"]) == ["/usr/bin/docker", "compose", "ls"], f"{name}: with Docker, unchanged")
run = helper("adminpanel-stacks", with_compose=False)
rc, out, err, log, sock = run("up", "nothere")
src = (ROOT / "packaging/live/sbin/adminpanel-stacks").read_text()
check("sudo dnf install docker-compose-plugin" in src and "Docker Compose's own program" in src, "Stacks: without Docker Compose, it says how to get it on a Podman server")

# the safety check: Podman's socket and storage are refused like Docker's
ns = {}
exec(src[src.index("SYSTEM_DIRS = ("):src.index("TOP = {")], ns)
exec("import os\n" + src[src.index("def system_path(p):"):src.index("\n\n\n", src.index("def system_path(p):"))], ns)
for path in ("/run/podman/podman.sock", "/var/run/podman/podman.sock", "/var/lib/containers", "/var/lib/containers/storage", "/var/run/docker.sock"):
    check(ns["system_path"](path) != "", f"refused: {path}")
check(ns["system_path"]("/srv/apps/site") == "", "allowed: /srv/apps/site")

# ports from Publishers, and only when Ports has no address
cs = (ROOT / "packaging/live/sbin/adminpanel-compose").read_text()
ns2 = {}
exec(cs[cs.index("def ports_of(c):"):cs.index("\ndef labels_of")], ns2)
po = ns2["ports_of"]
check(po({"Ports": "0.0.0.0:80->80/tcp", "Publishers": []}) == "0.0.0.0:80->80/tcp", "Docker's ports stay as they are")
check(po({"Ports": "80/tcp", "Publishers": [{"URL": "", "TargetPort": 80, "PublishedPort": 8097, "Protocol": "tcp"}]}) == "0.0.0.0:8097->80/tcp", "Podman's: from Publishers")
check(po({"Ports": "80/tcp", "Publishers": [{"TargetPort": 80, "PublishedPort": 0}]}) == "80/tcp", "a port that is not published stays as it is")

# Podman's socket is turned on when it is off
check('subprocess.run(["systemctl", "enable", "--now", "podman.socket"]' in src and 'subprocess.run(["systemctl", "enable", "--now", "podman.socket"]' in cs, "podman.socket is turned on when needed, by both")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
