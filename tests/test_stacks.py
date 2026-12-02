"""Stacks (6.74.0): Compose files written in the panel. The root helper adminpanel-stacks (the checks of the file as
written and as Docker reads it, save, read, delete), the routes (administrators only, audited, deploy as a job), the
sudo rule, the packaging and the page."""
import json, os, shutil, subprocess, sys, tempfile, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

src = open("packaging/live/sbin/adminpanel-stacks").read()
check(src.rstrip().endswith("main()") and src.startswith("#!/usr/bin/python3 -I"), "the helper's shape")
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-stacks", "exec"), H)
class Refused(Exception):
    pass
H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg))
base = os.path.join(d, "stacks"); H["BASE"] = base

# ---- 1. the file as written
raw = H["check_raw"]
def first(y):
    import yaml
    p = raw(yaml.safe_load(y))
    return p[0] if p else ""
check(first("services:\n  a: {image: nginx}\n") == "", "a plain service is fine")
for y, why in (("services:\n  a: {image: x, build: .}\n", "building images"), ("services:\n  a: {image: x, env_file: .env}\n", "environment:"),
               ("services:\n  a: {image: x, privileged: true}\n", "whole machine"), ("services:\n  a: {image: x, devices: ['/dev/sda']}\n", "devices"),
               ("services:\n  a: {image: x, pid: host}\n", "processes"), ("services:\n  a: {image: x, network_mode: host}\n", "network_mode"),
               ("services:\n  a: {image: x, volumes_from: [b]}\n", "not offered"), ("services:\n  a: {image: x, sysctls: {a: 1}}\n", "not offered"),
               ("services:\n  a: {image: x, extends: {service: b}}\n", "not offered"), ("services:\n  a: {image: x, frobnicate: 1}\n", "not a setting"),
               ("services:\n  a: {command: ls}\n", "image: is required"), ("include: [other.yml]\nservices:\n  a: {image: x}\n", "include"),
               ("secrets: {s: {file: /etc/shadow}}\nservices:\n  a: {image: x}\n", "not allowed at the top"), ("services: {}\n", "missing or empty"),
               ("volumes:\n  v: {driver_opts: {type: none, device: /etc, o: bind}}\nservices:\n  a: {image: x}\n", "driver_opts"),
               ("networks:\n  n: {driver: macvlan}\nservices:\n  a: {image: x}\n", "bridge driver"), ("- a\n- b\n", "mapping"),
               ("services:\n  a: {image: x, deploy: {resources: {reservations: {devices: [{capabilities: [gpu]}]}}}}\n", "devices")):
    check(why in first(y), f"refused as written ({why}): {first(y)}")

# ---- the folders a bind may name
sp = H["system_path"]
for p in ("/", "/etc", "/etc/ssl", "/var", "/var/run/docker.sock", "/run/containerd/containerd.sock", "/usr/lib", "/var/lib/docker/volumes",
          "/home", "/home/adminpanel", "/var/lib/adminpanel/x", "/root/.ssh", "/proc/1"):
    check(sp(p), f"system folder refused: {p}")
for p in ("/srv/media", "/home/kofas/films", "/mnt/disk1", "/opt/app", "/data"):
    check(sp(p) == "", f"an ordinary folder is fine: {p} -> {sp(p)}")
link = os.path.join(d, "etclink"); os.symlink("/etc", link)
check(sp(link), "a link to /etc is followed and refused")

# ---- the file as Docker reads it (a stand-in for docker compose config, then the real one when it is here)
cc = H["check_config"]
home = os.path.join(base, "demo")
def cfg(**svc):
    return {"services": {"a": dict({"image": "x"}, **svc)}}
check(cc(cfg(volumes=[{"type": "bind", "source": home + "/data", "target": "/d"}]), home) == [], "a folder of the stack itself is fine")
for c, why in ((cfg(volumes=[{"type": "bind", "source": "/etc", "target": "/x"}]), "system itself"),
               (cfg(volumes=[{"type": "bind", "source": os.path.join(base, "other", "x"), "target": "/x"}]), "other stacks"),
               (cfg(volumes=[{"type": "bind", "source": base, "target": "/x"}]), "other stacks"),
               (cfg(volumes=[{"type": "npipe", "source": "x", "target": "/x"}]), "type npipe"),
               (cfg(cap_add=["CAP_SYS_ADMIN"]), "SYS_ADMIN"), (cfg(cap_add=["all"]), "ALL"), (cfg(security_opt=["seccomp:unconfined"]), "no-new-privileges"),
               (cfg(privileged=True), "privileged"), (cfg(ipc="host"), "ipc"), (cfg(network_mode="container:abc"), "network_mode"),
               ({"services": {}, "volumes": {"v": {"driver": "nfs"}}}, "nfs driver")):
    p = cc(c, home)
    check(p and why in p[0], f"refused as Docker reads it ({why}): {p}")
check(cc(cfg(cap_add=["NET_ADMIN"], security_opt=["no-new-privileges:true"]), home) == [], "harmless capabilities and no-new-privileges are fine")
check(cc({"services": {}, "volumes": {"v": {"external": True, "driver": "whatever"}}}, home) == [], "an existing volume may be named")

have = subprocess.run(["docker", "compose", "version"], capture_output=True).returncode == 0 if shutil.which("docker") else False
if have:
    ct = H["check_text"]
    p, c = ct("demo", "services:\n  web:\n    image: nginx:1.27\n    ports: ['8080:80']\n    volumes: ['./html:/usr/share/nginx/html:ro', 'd:/d']\nvolumes:\n  d: {}\n")
    check(p == [] and H["summary"](c) == [{"service": "web", "image": "nginx:1.27", "ports": ["8080->80/tcp"]}], f"docker compose config: fine ({p})")
    for y, why in (("services:\n  a:\n    image: x\n    volumes: ['${X:-/etc}:/x']\n", "system itself"),
                   ("services:\n  a:\n    image: x\n    volumes: ['../other:/x']\n", "other stacks"),
                   ("services:\n  a:\n    image: x\n    volumes: ['/var/run/docker.sock:/s']\n", "whole machine"),
                   ("services:\n  a:\n    image: x\n    volumes:\n      - {type: bind, source: /, target: /h}\n", "whole machine"),
                   ("services:\n  a:\n    image: x\n    depends_on: [nothere]\n", "Docker Compose says"),
                   ("services: [\n", "not valid YAML (line 2")):
        p, _ = ct("demo", y)
        check(p and why in p[0], f"docker compose config: refused ({why}): {p}")
else:
    print("note: docker compose is not installed here, so the checks with the real `docker compose config` were skipped")

# ---- save, read, list, delete (Docker stood in for)
calls = []
def fake_docker(*a, timeout=60, stdin=None):
    calls.append(a)
    if a[:2] == ("compose", "ls"):
        return types.SimpleNamespace(returncode=0, stdout=json.dumps([{"Name": "theirs", "Status": "running(2)"}]
                                     + ([{"Name": "demo", "Status": "running(1)"}] if os.path.isdir(os.path.join(base, "demo")) else [])), stderr="")
    if a[:3] == ("compose", "-p", "demo") or a[:2] == ("compose", "-p"):
        return types.SimpleNamespace(returncode=0, stdout=json.dumps({"services": {"web": {"image": "nginx", "ports": []}}}), stderr="")
    if a[0] == "ps":
        return types.SimpleNamespace(returncode=0, stdout=PS[0], stderr="")
    return types.SimpleNamespace(returncode=0, stdout="", stderr="")
PS = [""]
H["docker"] = fake_docker
H["DOCKER"] = sys.executable          # the list says "installed" only when docker is there
import io, contextlib
def run(fn, *args, stdin=""):
    sys.stdin = io.StringIO(stdin); o = io.StringIO()
    try:
        with contextlib.redirect_stdout(o):
            fn(*args)
        return o.getvalue()
    except Refused as e:
        return "REFUSED " + str(e)
    finally:
        sys.stdin = sys.__stdin__
Y = "services:\n  web:\n    image: nginx\n"
out = run(H["cmd_save"], "demo", "boss", stdin=Y)
check(json.loads(out)["ok"], f"saved: {out}")
f = os.path.join(base, "demo", "compose.yaml")
check(open(f).read() == Y and oct(os.stat(f).st_mode & 0o777) == "0o600" and oct(os.stat(os.path.dirname(f)).st_mode & 0o777) == "0o700",
      "the file is kept 0600 in a 0700 folder")
check(run(H["cmd_read"], "demo") == Y, "read")
check("not made in the panel" in run(H["cmd_save"], "theirs", "boss", stdin=Y), "a project made elsewhere is not taken over")
check("was not saved" in run(H["cmd_save"], "bad", "boss", stdin="services:\n  a: {image: x, privileged: true}\n") and not os.path.exists(os.path.join(base, "bad")),
      "a refused file is not saved")
check("who asked" in run(H["cmd_save"], "demo", "bad name", stdin=Y), "who asked must be a plain name")
lst = json.loads(run(H["cmd_list"]))
check([s["name"] for s in lst["stacks"]] == ["demo"] and lst["stacks"][0]["status"] == "running(1)" and lst["stacks"][0]["by"] == "boss", f"list: {lst}")
for bad in ("../x", "A", "-x", "", "x" * 65, "a/b"):
    check(run(H["folder"], bad).startswith("REFUSED"), f"bad name refused: {bad!r}")
PS[0] = "abc\n"
check("Take it down first" in run(H["cmd_delete"], "demo") and os.path.exists(f), "a stack with containers is not deleted")
PS[0] = ""
check(run(H["cmd_delete"], "demo").strip() == "ok" and not os.path.exists(os.path.dirname(f)), "deleted")
check("no stack" in run(H["cmd_up"], "demo"), "up needs a saved stack")

rule = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-stacks").read()
for v in ("list", "read *", "check *", "save *", "up *", "down *", "delete *"):
    check(f"/usr/local/sbin/adminpanel-stacks {v}," in rule, f"sudo rule: {v}")
check("ALL)" not in rule.replace("(root)", "") and "adminpanel-stacks *" not in rule, "the sudo rule allows nothing else")
b = open("packaging/build.sh").read()
check(" stacks " in b[b.index("HELPERS=("):].split("\n")[0] and "python3-yaml" in b, "build.sh: the helper and python3-yaml")
sc = open("packaging/files/usr/sbin/adminpanel-selfcheck").read()
check("adminpanel-stacks adminpanel-vpnports adminpanel-schedule" in sc and " dnetworks stacks vpnports " in sc and "adminpanel-stacks check" in sc, "the self-check")
check("adminpanel-stacks" in open("packaging/debian/postrm").read(), "postrm removes the sudo rule")

# ---- the routes, with a stand-in for sudo
import pyotp
from fastapi.testclient import TestClient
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
import compose, audit as A, time
fake = os.path.join(d, "fakesudo")
open(fake, "w").write('#!/bin/sh\nshift\nshift\necho "$*" >> ' + d + '/sudo.log\ncase "$1" in\n'
                      '  list) echo \'{"installed": true, "base": "/srv/adminpanel-stacks", "stacks": []}\' ;;\n'
                      '  read) echo "services: {}" ;;\n  check) cat >/dev/null; echo \'{"ok": true, "problems": [], "services": []}\' ;;\n'
                      '  save) cat >/dev/null; if [ "$2" = bad ]; then echo "The compose file was not saved:" >&2; exit 3; fi; echo \'{"ok": true, "services": []}\' ;;\n'
                      '  up) echo " a2abf6c4d29d Pulling fs layer"; echo " a2abf6c4d29d Pull complete"; echo " Container demo-web-1  Started" ;;\n'
                      '  *) echo ok ;;\nesac\n')
os.chmod(fake, 0o755)
compose.SUDO = fake
J = {"Content-Type": "application/json"}
check(boss.get("/api/compose/stacks").json()["installed"] is True, "list")
check(boss.get("/api/compose/stacks/file?name=demo").json()["yaml"].startswith("services"), "read")
check(boss.get("/api/compose/stacks/file?name=../x").status_code == 400, "a bad name is refused")
check(boss.post("/api/compose/stacks/check", json={"name": "demo", "yaml": Y}).json()["ok"], "check")
check(boss.post("/api/compose/stacks/save", json={"name": "demo", "yaml": Y}).json()["ok"], "save")
r = boss.post("/api/compose/stacks/save", json={"name": "bad", "yaml": Y})
check(r.status_code == 400 and "not saved" in r.json()["detail"], f"a refused save: {r.text}")
check(boss.post("/api/compose/stacks/save", json={"name": "demo", "yaml": "x" * (256 * 1024 + 1)}).status_code == 422, "at most 256 KB")
jid = boss.post("/api/compose/stacks/deploy", json={"name": "demo"}).json()["job"]
for _ in range(50):
    j = boss.get("/api/containers/jobs/" + jid).json()
    if j["status"] != "running":
        break
    time.sleep(0.1)
check(j["status"] == "done" and j["progress"]["parts"] == 1 and j["progress"]["downloaded"] == 1 and "Started" in j["lines"][-1], f"deploy as a job, with compose's progress: {j}")
check(boss.post("/api/compose/stacks/down", json={"name": "demo"}).json()["ok"], "down")
check(boss.post("/api/compose/stacks/delete", json={"name": "demo"}).json()["ok"], "delete")
for path, body in (("/api/compose/stacks/save", {"name": "demo", "yaml": Y}), ("/api/compose/stacks/deploy", {"name": "demo"}),
                   ("/api/compose/stacks/delete", {"name": "demo"})):
    check(ops.post(path, json=body).status_code == 403, f"operators refused: {path}")
check(ops.get("/api/compose/stacks/file?name=demo").status_code == 403 and ops.get("/api/compose").status_code != 403,
      "operators cannot read stack files (passwords), but still see Compose projects")
log = open(os.path.join(d, "sudo.log")).read()
check("save demo boss" in log and "up demo" in log and "down demo" in log and "delete demo" in log, f"the helper is asked: {log}")
ev = [x["event"] for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event", "").startswith("stack_")]
check(ev == ["stack_save", "stack_save", "stack_deploy", "stack_down", "stack_delete"], f"audited: {ev}")
import roles
check(roles.decide("operator", "POST", "/api/compose/stacks/save") and roles.decide("viewer", "GET", "/api/compose/stacks")
      and roles.decide("admin", "POST", "/api/compose/stacks/save") is None and roles.decide("operator", "POST", "/api/compose/action") is None,
      "admin only in the role table; the old actions are unchanged")
check(roles.decide("admin", "POST", "/api/compose/stacks/deploy", phone=True), "not from the phone")

js = open("static/page/stacks.js").read()
check("innerHTML" not in js and "/api/compose/stacks/deploy" in js and "/api/containers/jobs/" in js and "Tab" in js, "the page")
html = open("static/compose.html").read()
check("/page/stacks.js" in html and "/dockercards.js" in html and 'id="syaml"' in html and 'id="stacksec" hidden' in html, "the Compose page has the editor")
print("\n".join(fails) if fails else "stacks ok")
sys.exit(1 if fails else 0)
