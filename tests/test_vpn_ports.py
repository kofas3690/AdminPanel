"""6.81.0: container ports on the Quick VPN only (the helper adminpanel-vpnports, its routes, New container's "VPN only"),
missing folders made for a new container, Docker's real error instead of "See 'docker run --help'.", shared memory
(New container and Recreate), a missing Docker Compose said plainly, and the Firewall page's note about Docker."""
import io, contextlib, copy, json, os, sys, tempfile, time, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

class Refused(Exception):
    pass
def load(path):
    g = {"__name__": "helper"}
    src = open(path).read()
    exec(compile(src.rstrip()[: -len("main()")], path, "exec"), g)
    g["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg))
    return g
def out(fn, *a):
    o = io.StringIO()
    try:
        with contextlib.redirect_stdout(o):
            fn(*a)
        return o.getvalue()
    except Refused as e:
        return "REFUSED " + str(e)

# ---- the VPN ports helper
V = load("packaging/live/sbin/adminpanel-vpnports")
V["UNIT_DIR"] = os.path.join(d, "units"); os.makedirs(V["UNIT_DIR"])
V["PROXYD"] = "/usr/lib/systemd/systemd-socket-proxyd"
calls, LISTEN, VPN = [], {}, ["    inet 10.77.0.130/24 brd 10.77.0.255 scope global adminvpn"]
def fake(*a, timeout=30):
    calls.append(a)
    ok = lambda o="": types.SimpleNamespace(returncode=0, stdout=o, stderr="")
    if a[:3] == ("ip", "-4", "-o"):
        return ok("\n".join(VPN)) if VPN else types.SimpleNamespace(returncode=1, stdout="", stderr="Device does not exist")
    if a[0] == "ss":
        port = int(a[-1].split(":")[1])
        return ok("\n".join(f"LISTEN 0 4096 {x} 0.0.0.0:*" for x in LISTEN.get(port, [])))
    if a[:2] == ("systemctl", "is-active"):
        return ok("active\n")
    if a[0] == "/usr/sbin/ufw" and a[1] == "status":
        return ok("Status: active\n")
    return ok()
V["run"] = fake
_exists = os.path.exists
V["os"].path.exists = lambda p: True if p == "/usr/sbin/ufw" else _exists(p)
check(V["vpn"]() == ("10.77.0.130", "10.77.0.0/24"), "the VPN address and network")
LISTEN[3001] = ["127.0.0.1:3001"]
r = json.loads(out(V["cmd_add"], 3001, "boss"))
check(r["ok"] and r["address"] == "10.77.0.130" and r["target"] is True, f"added: {r}")
sock = open(os.path.join(V["UNIT_DIR"], "adminpanel-vpnport-3001.socket")).read()
svc = open(os.path.join(V["UNIT_DIR"], "adminpanel-vpnport-3001.service")).read()
check("ListenStream=10.77.0.130:3001" in sock and "FreeBind=yes" in sock and "# by boss" in sock, f"the socket listens on the VPN address only: {sock}")
check("systemd-socket-proxyd 127.0.0.1:3001" in svc and "DynamicUser=yes" in svc and "ProtectSystem=strict" in svc, "passed to 127.0.0.1, as a locked-down service")
check(("systemctl", "enable", "--now", "adminpanel-vpnport-3001.socket") in calls, "started and kept over a reboot")
check(("/usr/sbin/ufw", "allow", "from", "10.77.0.0/24", "to", "10.77.0.130", "port", "3001", "proto", "tcp", "comment", "adminpanel-vpnport") in calls,
      "ufw lets the VPN in to that address and port only")
lst = json.loads(out(V["cmd_list"]))
check(lst["vpn"] and lst["address"] == "10.77.0.130" and lst["ports"] == [{"port": 3001, "active": True, "by": "boss", "target": True, "url_host": "10.77.0.130"}], f"list: {lst}")
check("on the VPN already" in out(V["cmd_add"], 3001, "boss"), "not twice")
LISTEN[8080] = ["0.0.0.0:8080"]
check("publish its port on this machine only" in out(V["cmd_add"], 8080, "boss"), "a port open on all addresses is refused (it is not VPN only)")
for p in (22, 80, 443, 8443):
    check("used by the system" in out(V["cmd_add"], p, "boss"), f"port {p} is the system's")
check("who asked" in out(V["cmd_add"], 3002, "bad name"), "who asked")
for bad in ("0", "65536", "x", "", "1e3"):
    try:
        V["port_of"](bad); r = ""
    except Refused as e:
        r = str(e)
    check("from 1 to 65535" in r, f"not a port: {bad!r}")
calls.clear()
check(json.loads(out(V["cmd_remove"], 3001))["ok"] and not os.listdir(V["UNIT_DIR"]), "removed, units gone")
check(("systemctl", "disable", "--now", "adminpanel-vpnport-3001.socket") in calls and
      ("/usr/sbin/ufw", "delete", "allow", "from", "10.77.0.0/24", "to", "10.77.0.130", "port", "3001", "proto", "tcp") in calls, "stopped, and its ufw rule deleted")
check("not on the VPN" in out(V["cmd_remove"], 3001), "removing one that is not there")
VPN.clear()
check("Quick VPN is not set up" in out(V["cmd_add"], 3005, "boss") and json.loads(out(V["cmd_list"]))["vpn"] is False, "no Quick VPN: nothing to listen on")
V["PROXYD"] = ""
check("systemd-socket-proxyd is missing" in out(V["cmd_add"], 3005, "boss"), "systemd-socket-proxyd missing")
rule = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-vpnports").read()
check(all(f"/usr/local/sbin/adminpanel-vpnports {v}" in rule for v in ("list,", "add *,", "remove *,", "check")), "the sudo rule")
pr = open("packaging/debian/postrm").read()
check("adminpanel-vpnports" in pr and "adminpanel-vpnport-*.socket" in pr, "postrm removes the rule and the ports")
check(" vpnports " in open("packaging/build.sh").read() and "adminpanel-vpnports check" in open("packaging/files/usr/sbin/adminpanel-selfcheck").read(), "packaged and self-checked")

# ---- the Docker helper: the real error, missing folders, shared memory
D = load("packaging/live/sbin/adminpanel-docker")
de = D["docker_error"]
check(de("docker: Error response from daemon: invalid mount config for type \"bind\": bind source path does not exist: /srv/blender/config.\nSee 'docker run --help'.")
      == 'invalid mount config for type "bind": bind source path does not exist: /srv/blender/config.', "the real reason, not See 'docker run --help'")
check(de("docker: 'compose' is not a docker command.\nSee 'docker --help'") == "'compose' is not a docker command.", "another one")
check(de("Error: No such container: x\n\nRun 'docker rm --help' for more information") == "Error: No such container: x", "the newer wording too")
check(de("") == "failed", "nothing at all")
dkr = []
def dfake(*a, timeout=60):
    dkr.append(a)
    if a[0] == "network":
        return types.SimpleNamespace(returncode=0, stdout="bridge\n", stderr="")
    if a[:2] == ("image", "inspect"):
        return types.SimpleNamespace(returncode=0, stdout="[]", stderr="")
    if a[0] == "run":
        return types.SimpleNamespace(returncode=125, stdout="", stderr="docker: Error response from daemon: driver failed programming external connectivity: Bind for 0.0.0.0:3001 failed: port is already allocated\nSee 'docker run --help'.\n")
    if a[0] == "ps":
        return types.SimpleNamespace(returncode=0, stdout="c" * 64 + "\n", stderr="")
    return types.SimpleNamespace(returncode=0, stdout="", stderr="")
D["docker"] = dfake
base = os.path.join(tempfile.mkdtemp(dir="/var/tmp" if os.access("/var/tmp", os.W_OK) else None), "blender", "config")
spec = {"image": "linuxserver/blender:latest", "name": "blender", "by": "boss", "volumes": [{"source": base, "target": "/config"}],
        "ports": [{"host": 3001, "container": 3001, "ip": "127.0.0.1"}], "shm_mb": 1024}
args = D["build_run"](copy.deepcopy(spec))
check(D["MISSING"] == [base] and not os.path.exists(base), "a missing folder is noted, not made, while checking")
check("--shm-size" in args and args[args.index("--shm-size") + 1] == "1024m" and "127.0.0.1:3001:3001/tcp" in args, f"shared memory and this machine only: {args}")
check("--shm-size" not in D["build_run"](dict(spec, shm_mb=64)) and "--shm-size" not in D["build_run"](dict(spec, shm_mb=None)), "Docker's default is not written out")
for bad in (0.5, -1, 70000, True, "1g"):
    try:
        D["build_run"](dict(spec, shm_mb=bad)); r = ""
    except Refused as e:
        r = str(e)
    check("Shared memory is a number" in r, f"bad shared memory refused: {bad!r}")
D["MISSING"].clear()
D["sys"].stdin = io.StringIO(json.dumps(spec))
o = io.StringIO()
try:
    with contextlib.redirect_stdout(o):
        D["cmd_run"]()
    r = ""
except Refused as e:
    r = str(e)
D["sys"].stdin = sys.__stdin__
check(os.path.isdir(base) and oct(os.stat(base).st_mode & 0o777) == "0o755" and f"Made the folder {base}" in o.getvalue(), "the folder is made before docker run, as -v would")
check(r == "driver failed programming external connectivity: Bind for 0.0.0.0:3001 failed: port is already allocated", f"the real error: {r!r}")
check(("rm", "c" * 64) in dkr and any(a[:2] == ("ps", "-a") and "name=^/blender$" in a and "status=created" in a for a in dkr), "the container left behind by the failed start is removed")
c = {"Name": "/blender", "Config": {"Image": "linuxserver/blender:latest", "Env": [], "Labels": {}}, "HostConfig": {"ShmSize": 1 << 30, "NetworkMode": "bridge"},
     "Mounts": [], "NetworkSettings": {"Networks": {"bridge": {}}}}
spec2, _, probs = D["spec_from"](c, {"Config": {}})
check(probs == [] and spec2.get("shm_mb") == 1024, f"Recreate carries shared memory: {probs} {spec2.get('shm_mb')}")

# ---- the stacks helper: a missing Docker Compose said plainly
S = load("packaging/live/sbin/adminpanel-stacks")
le = S["last_error"]
R = lambda err: types.SimpleNamespace(returncode=1, stdout="", stderr=err)
check(le(R("docker: 'compose' is not a docker command.\nSee 'docker --help'")) == S["NO_COMPOSE"], "Compose missing")
check(le(R("unknown shorthand flag: 'p' in -p\nSee 'docker --help'.")) == S["NO_COMPOSE"], "Compose missing (older Docker)")
check(le(R("service \"a\" depends on undefined service \"b\": invalid compose project\n")) == 'service "a" depends on undefined service "b": invalid compose project', "other errors as they are")
S["docker"] = lambda *a, timeout=60, stdin=None: R("docker: 'compose' is not a docker command.\nSee 'docker --help'")
p, _ = S["check_text"]("demo", "services:\n  a: {image: nginx}\n")
check(p == [S["NO_COMPOSE"]], f"the editor says so: {p}")
check(S["has_compose"]() is False, "the list says so")

# ---- routes
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s_, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app
def web(u, p):
    cl = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert cl.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return cl
boss, ops = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234")
import containers, vpnports, audit as A
fs = os.path.join(d, "fakesudo")
open(fs, "w").write('#!/bin/sh\nshift\nh="$1"; shift\necho "$h $*" >> ' + d + '/sudo.log\ncase "$h:$1" in\n'
                    '  *vpnports:list) if [ -f ' + d + '/novpn ]; then echo \'{"vpn": false, "address": "", "network": "", "proxyd": true, "ports": []}\'; else echo \'{"vpn": true, "address": "10.77.0.130", "network": "10.77.0.0/24", "proxyd": true, "ports": [{"port": 9000, "active": true, "by": "boss", "target": true, "url_host": "10.77.0.130"}]}\'; fi ;;\n'
                    '  *vpnports:add) echo \'{"ok": true, "port": \'$2\', "address": "10.77.0.130", "target": true}\' ;;\n'
                    '  *vpnports:remove) echo \'{"ok": true}\' ;;\n'
                    '  *docker:run) cat > ' + d + '/spec.json; echo "Starting the container..."; echo \'RESULT {"id": "' + "e" * 64 + '"}\' ;;\n'
                    '  *) echo \'{}\' ;;\nesac\n')
os.chmod(fs, 0o755)
vpnports.SUDO = containers.SUDO = fs
check(ops.get("/api/containers/vpnports").json()["ports"][0]["port"] == 9000, "anyone signed in sees the list")
check(ops.post("/api/containers/vpnports/add", json={"port": 3001}).status_code == 403 and ops.post("/api/containers/vpnports/remove", json={"port": 9000}).status_code == 403,
      "only administrators add or remove")
check(boss.post("/api/containers/vpnports/add", json={"port": 3001}).json()["ok"] and boss.post("/api/containers/vpnports/remove", json={"port": 9000}).json()["ok"], "administrators can")
check(boss.post("/api/containers/vpnports/add", json={"port": 70000}).status_code == 422, "a port number")
body = {"image": "linuxserver/blender:latest", "name": "blender", "shm_mb": 1024, "ports": [{"host": 3001, "container": 3001, "ip": "vpn"}]}
check(boss.post("/api/containers/run", json=dict(body, ports=[{"host": 3001, "container": 3001, "proto": "udp", "ip": "vpn"}])).status_code == 400, "UDP cannot be VPN only")
check("on the VPN already" in boss.post("/api/containers/run", json=dict(body, ports=[{"host": 9000, "container": 80, "ip": "vpn"}])).json()["detail"], "a port on the VPN already")
jid = boss.post("/api/containers/run", json=body).json()["job"]
for _ in range(50):
    j = boss.get("/api/containers/jobs/" + jid).json()
    if j["status"] != "running":
        break
    time.sleep(0.1)
sent = json.load(open(os.path.join(d, "spec.json")))
check(sent["ports"][0]["ip"] == "127.0.0.1" and sent["shm_mb"] == 1024, f"the container publishes on 127.0.0.1, with shared memory: {sent}")
check(j["status"] == "done" and "Port 3001 is on the VPN: 10.77.0.130:3001" in j["lines"], f"then its port is put on the VPN: {j}")
log = open(os.path.join(d, "sudo.log")).read()
check("adminpanel-vpnports add 3001 boss" in log, f"the helper is asked, as who asked: {log}")
open(os.path.join(d, "novpn"), "w").close()
check("Quick VPN is not set up" in boss.post("/api/containers/run", json=body).json()["detail"], "no Quick VPN: refused before anything starts")
ev = [(x["event"], x["target"], x["ok"]) for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event", "").startswith("vpn_port")]
check(ev == [("vpn_port_add", "3001", True), ("vpn_port_remove", "9000", True), ("vpn_port_add", "3001", True)], f"audited: {ev}")

js, html = open("static/page/containers.js").read(), open("static/containers.html").read()
check('new Option("VPN only (" + vpnInfo.address + ")", "vpn")' in js and "/api/containers/vpnports/add" in js and 'id="vpnsec"' in html and 'id="nshm"' in html
      and "shm_mb:" in js and "innerHTML" not in js, "the Containers page: VPN only, the VPN ports section, shared memory")
check('id="dockernote"' in open("static/firewall.html").read() and "dockernote" in open("static/page/firewall.js").read(), "the Firewall page's note")
check('id="nocompose"' in open("static/compose.html").read() and "data.compose !== false" in open("static/page/stacks.js").read(), "the Compose page says Compose is missing")
print("\n".join(fails) if fails else "vpn ports ok")
sys.exit(1 if fails else 0)
