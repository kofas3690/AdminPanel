"""A console inside a container (6.71.0): the Docker helper's `exec` (refused for containers whose shell would be a
shell on this machine), the WebSocket route (administrators only, a real pseudo-terminal, typed keys go in, output comes
out, the audit log) and the page."""
import json, os, sys, tempfile, types, stat
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

src = open("packaging/live/sbin/adminpanel-docker").read()
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-docker", "exec"), H)
class Refused(Exception):
    pass
H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg))
CID = "a" * 64
C = {"State": {"Running": True}, "HostConfig": {}, "Mounts": [{"Type": "volume", "Source": "/var/lib/docker/volumes/x/_data"}]}
H["docker"] = lambda *a, timeout=30: types.SimpleNamespace(returncode=0, stdout=CID + "\n" if a[:2] == ("ps", "-a") else json.dumps([C]) if a[0] == "inspect" else "", stderr="")
ran = []
H["os"] = types.SimpleNamespace(path=os.path, execve=lambda p, a, e: ran.append(a))
def try_exec(shell="auto"):
    ran.clear()
    try:
        H["cmd_exec"](CID, shell)
        return "ran"
    except Refused as e:
        return str(e)

check(try_exec() == "ran" and ran[0][:6] == ["/usr/bin/docker", "exec", "-it", "-e", "TERM=xterm-256color", CID] and ran[0][6] == "sh"
      and "exec bash" in ran[0][-1], f"auto: bash when it has it, else sh: {ran}")
check(try_exec("ash") == "ran" and ran[0][-1] == "ash", "ash")
check("auto, bash, sh or ash" in try_exec("python"), "only those shells")
for change, why in (({"HostConfig": {"Privileged": True}}, "privileged"), ({"HostConfig": {"PidMode": "host"}}, "processes"),
                    ({"HostConfig": {"NetworkMode": "host"}}, "network"), ({"HostConfig": {"CapAdd": ["CAP_SYS_ADMIN"]}}, "SYS_ADMIN"),
                    ({"HostConfig": {"Devices": [{"PathOnHost": "/dev/sda"}]}}, "devices"),
                    ({"Mounts": [{"Type": "bind", "Source": "/var/run/docker.sock"}]}, "docker.sock"),
                    ({"Mounts": [{"Type": "bind", "Source": "/etc"}]}, "/etc"), ({"Mounts": [{"Type": "bind", "Source": "/var"}]}, "/var"),
                    ({"Mounts": [{"Type": "bind", "Source": "/"}]}, "of this machine mounted"), ({"State": {"Running": False}}, "not running")):
    saved = dict(C); C.update(change)
    r = try_exec()
    check(why in r and not ran, f"refused ({why}): {r}")
    C.clear(); C.update(saved)
C["Mounts"] = [{"Type": "bind", "Source": "/srv/app/data"}]
check(try_exec() == "ran", "an ordinary folder is fine")
rule = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker").read()
check("adminpanel-docker exec *," in rule, "the sudo rule")

# ---- the route, with a stand-in for sudo that prints its arguments and then echoes what is typed
import pyotp
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s_, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, ops = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234")
import containers, audit as A
fake = os.path.join(d, "fakesudo")
open(fake, "w").write('#!/bin/sh\necho "ARGS: $*"\nstty -echo 2>/dev/null\nread line\necho "GOT: $line"\n')
os.chmod(fake, 0o755)
containers.SUDO = fake
containers.listing = lambda user=None: {"containers": [{"id": CID, "name": "web"}]}
HDR = {"origin": "https://testserver"}
out = b""
with boss.websocket_connect(f"/api/containers/console?id={CID}&shell=sh&cols=100&rows=30", headers=HDR) as ws:
    for _ in range(20):
        out += ws.receive_bytes()
        if b"ARGS:" in out and b"\n" in out.split(b"ARGS:")[1]:
            break
    ws.send_bytes(b"ls /\r")
    for _ in range(20):
        out += ws.receive_bytes()
        if b"GOT:" in out:
            break
    # 6.73.0: wait until the panel closes the console by itself (the program ended), so leaving this block never has to
    # cancel a console that is still closing (that raised CancelledError on a slow machine, with Python 3.14)
    try:
        for _ in range(200):
            out += ws.receive_bytes()
    except WebSocketDisconnect:
        pass
text = out.decode(errors="replace")
check(f"ARGS: -n /usr/local/sbin/adminpanel-docker exec {CID} sh" in text, f"the helper is asked through sudo -n: {text[:200]}")
check("GOT: ls /" in text, f"what is typed reaches the program: {text[-200:]}")
for who, url, why in ((ops, f"/api/containers/console?id={CID}", "an operator"), (boss, "/api/containers/console?id=../x", "a bad id"),
                      (boss, f"/api/containers/console?id={CID}&shell=python", "an unknown shell")):
    try:
        with who.websocket_connect(url, headers=HDR) as ws:
            ws.receive_bytes()
        ok = False
    except WebSocketDisconnect as e:
        ok = e.code in (1008, 4403, 1013)
    except Exception:
        ok = True
    check(ok, f"refused: {why}")
try:
    with boss.websocket_connect(f"/api/containers/console?id={CID}", headers={"origin": "https://evil.example"}) as ws:
        ws.receive_bytes()
    ok = False
except WebSocketDisconnect as e:
    ok = e.code == 1008
check(ok, "another site cannot open one")
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event", "").startswith("container_console")]
check([x["event"] for x in rows][:2] == ["container_console_open", "container_console_close"] and rows[0]["target"] == "web" and rows[0]["program"] == "sh", f"audited: {rows}")
check(containers.consoles == {}, f"no console left counted: {containers.consoles}")
import roles
check(roles.decide("operator", "WS", "/api/containers/console") and roles.decide("viewer", "WS", "/api/containers/console"), "admin only in the role table")
js = open("static/page/container.js").read()          # 6.77.0: the console moved to the container's own page
check("/api/containers/console" in js and "innerHTML" not in js and "closeConsole" in js, "the page")
html = open("static/container.html").read()
check("/vendor/xterm.js" in html and "/vendor/addon-fit.js" in html and "/vendor/xterm.css" in html, "the page loads xterm")
print("\n".join(fails) if fails else "container console ok")
sys.exit(1 if fails else 0)
