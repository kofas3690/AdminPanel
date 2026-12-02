"""New volumes and networks (6.73.0): the helpers' `create` (names, the address range, internal), the volume list's
"used by", the routes and the audit log, the sudo rules, and the pages in the style of Portainer."""
import io, json, os, sys, tempfile, contextlib, subprocess, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
class Refused(Exception):
    pass
def load(path):
    H = {"__name__": "helper"}
    src = open(path).read()
    exec(compile(src.rstrip()[: -len("main()")], path, "exec"), H)
    H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg))
    return H
def ok(**kw):
    return types.SimpleNamespace(returncode=0, stdout=kw.get("out", ""), stderr="")
def run(H, f, *a):
    b = io.StringIO()
    try:
        with contextlib.redirect_stdout(b):
            H[f](*a)
        return b.getvalue().strip()
    except Refused as e:
        return "REFUSED " + str(e)

# ---- volumes
V = load("packaging/live/sbin/adminpanel-volumes")
calls = []
def vdocker(*a, timeout=90):
    calls.append(a)
    if a[:2] == ("volume", "ls"):
        return ok(out="\n".join(json.dumps({"Name": n, "Driver": "local"}) for n in ("app_data", "shop_db", "spare")))
    if a[:2] == ("volume", "inspect"):
        return ok(out=json.dumps([{"Name": "shop_db", "CreatedAt": "2026-11-20T10:00:00Z", "Labels": {"com.docker.compose.project": "shop"}},
                                  {"Name": "app_data", "CreatedAt": "2026-12-02T09:40:00Z", "Labels": {"adminpanel.created-by": "kofi"}},
                                  {"Name": "spare", "Labels": None}]))
    if a[:2] == ("ps", "-a"):
        return ok(out="\n".join(json.dumps(x) for x in [{"Names": "shop-db-1", "Mounts": "shop_db,/etc/locali…"}, {"Names": "web", "Mounts": "app_data"},
                                                         {"Names": "jellyfin", "Mounts": "app_data,/srv/media"}]))
    if a[:2] == ("system", "df"):
        return ok(out=json.dumps({"Volumes": [{"Name": "shop_db", "Size": "1.1GB", "Links": 1}]}))
    if a[0] == "version":
        return ok(out="27.5.1")
    return ok()
V["docker"] = vdocker
V["os"] = types.SimpleNamespace(path=types.SimpleNamespace(exists=lambda p: True))
lst = {v["name"]: v for v in json.loads(run(V, "cmd_list"))["volumes"]}
check(lst["app_data"]["used_by"] == ["web", "jellyfin"] and lst["shop_db"]["used_by"] == ["shop-db-1"] and lst["spare"]["used_by"] == []
      and lst["shop_db"]["project"] == "shop" and lst["app_data"]["by"] == "kofi" and lst["shop_db"]["size"] == "1.1GB", f"the list: {lst}")
calls.clear()
check(run(V, "cmd_create", "new_data", "kofi") == "ok" and calls[-1] == ("volume", "create", "--driver", "local", "--label", "adminpanel.created-by=kofi", "new_data"),
      f"create: {calls[-1:]}")
check("already a volume" in run(V, "cmd_create", "app_data", "kofi"), "an existing name is refused")
for bad in ("-x", "a b", "../x", "", "x" * 129):
    check(run(V, "cmd_create", bad, "kofi").startswith("REFUSED"), f"volume name {bad!r} refused")
check(run(V, "cmd_create", "ok", "a b").startswith("REFUSED"), "who asked is checked")

# ---- networks
N = load("packaging/live/sbin/adminpanel-dnetworks")
ncalls = []
NETS = [("bridge", "1" * 64, "172.17.0.0/16"), ("shop_default", "2" * 64, "172.18.0.0/16"), ("host", "3" * 64, "")]
def ndocker(*a, timeout=60):
    ncalls.append(a)
    if a[:2] == ("network", "ls"):
        return ok(out="\n".join(json.dumps({"Name": n, "ID": i, "Driver": "bridge", "Scope": "local"}) for n, i, _ in NETS))
    if a[:2] == ("network", "inspect"):
        return ok(out=json.dumps([{"Id": i, "IPAM": {"Config": [{"Subnet": s}] if s else []}, "Containers": {}, "Labels": {}} for n, i, s in NETS if i in a]))
    return ok()
N["docker"] = ndocker
def create(*a):
    ncalls.clear()
    return run(N, "cmd_create", *a)
check(create("app_net", "kofi", "-", "no") == "ok" and ncalls[-1] == ("network", "create", "--driver", "bridge", "--label", "adminpanel.created-by=kofi", "app_net"), f"auto range: {ncalls[-1:]}")
check(create("db_only", "kofi", "172.30.0.0/24", "yes") == "ok" and ncalls[-1][-4:] == ("--subnet", "172.30.0.0/24", "--internal", "db_only"), f"range and internal: {ncalls[-1:]}")
for args, why in ((("bridge", "kofi", "-", "no"), "is not bridge"), (("shop_default", "kofi", "-", "no"), "already a network"),
                  (("x", "kofi", "172.18.5.0/24", "no"), "overlaps 172.18.0.0/16"), (("x", "kofi", "8.8.8.0/24", "no"), "private"),
                  (("x", "kofi", "10.0.0.0/8", "no"), "/16 to /29"), (("x", "kofi", "10.0.0.1/24", "no"), "first address"),
                  (("x", "kofi", "10.1.0.0/24", "maybe"), "yes or no"), (("-x", "kofi", "-", "no"), "letters, digits"), (("x", "a b", "-", "no"), "who asked")):
    r = create(*args)
    check(r.startswith("REFUSED") and why in r and not any(c[:2] == ("network", "create") for c in ncalls), f"refused ({why}): {r}")

for f, cmd in (("adminpanel-volumes", "create *,"), ("adminpanel-dnetworks", "create *,")):
    rule = open("packaging/files/usr/share/adminpanel/sudoers/" + f).read()
    check(f"/usr/local/sbin/{f} {cmd}" in rule, f"the sudo rule of {f}")
    if os.path.exists("/usr/sbin/visudo"):
        check(subprocess.run(["/usr/sbin/visudo", "-cf", "packaging/files/usr/share/adminpanel/sudoers/" + f], capture_output=True).returncode == 0, f"{f} rule parses")

# ---- the routes
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s_, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, eye = web("boss", "Boss!pass123"), web("eye", "Eye!pass1234")
import volumes, dnetworks, audit as A
got = []
volumes.run = lambda *a, timeout=0: got.append(("v",) + a) or types.SimpleNamespace(stdout="ok")
dnetworks.run = lambda *a, timeout=0: got.append(("n",) + a) or types.SimpleNamespace(stdout="ok")
check(eye.post("/api/volumes/create", json={"name": "x"}).status_code == 403 and eye.post("/api/dnetworks/create", json={"name": "x"}).status_code == 403, "viewers cannot")
check(boss.post("/api/volumes/create", json={"name": "app_data"}).status_code == 200 and got[-1] == ("v", "create", "app_data", "boss"), f"volume route: {got[-1:]}")
check(boss.post("/api/dnetworks/create", json={"name": "app_net"}).status_code == 200 and got[-1] == ("n", "create", "app_net", "boss", "-", "no"), f"network route: {got[-1:]}")
check(boss.post("/api/dnetworks/create", json={"name": "db", "subnet": "172.30.0.0/24", "internal": True}).status_code == 200
      and got[-1] == ("n", "create", "db", "boss", "172.30.0.0/24", "yes"), f"network route with a range: {got[-1:]}")
check(boss.post("/api/volumes/create", json={"name": "-x"}).status_code == 422 and boss.post("/api/dnetworks/create", json={"name": "x", "subnet": "a; b"}).status_code == 422, "bad input stops at the route")
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event", "").endswith("_create")]
check([x["event"] for x in rows] == ["volume_create", "dnetwork_create", "dnetwork_create"] and rows[2]["subnet"] == "172.30.0.0/24" and rows[2]["internal"] is True, f"audited: {rows}")

# ---- the pages
for page, js in (("volumes", "volumes"), ("dnetworks", "dnetworks")):
    h, j = open(f"static/{page}.html").read(), open(f"static/page/{js}.js").read()
    check("/dockercards.css" in h and "/dockercards.js" in h and 'id="summary"' in h and 'id="rows"' in h and 'id="newform"' in h, f"{page}.html")
    check("innerHTML" not in j and "/create" in j and "DK.summary" in j, f"{js}.js")
check("innerHTML" not in open("static/dockercards.js").read() and "/dockercards.css" in open("static/containers.html").read(), "shared pieces; Containers uses them too")
print("\n".join(fails) if fails else "docker create ok")
sys.exit(1 if fails else 0)
