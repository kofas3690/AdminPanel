"""The Images page in the style of Portainer (6.75.0): the helper's list (names grouped, containers using each image,
disk use), inspect (secret-looking values hidden), remove (every name, never forced, refused while used), prune-unused,
the routes and roles, the sudo rule and the page."""
import io, contextlib, json, os, sys, tempfile, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

src = open("packaging/live/sbin/adminpanel-images").read()
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-images", "exec"), H)
class Refused(Exception):
    pass
H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg))
H["DOCKER"] = sys.executable
A, B, C = "a" * 64, "b" * 64, "c" * 64
CT1, CT2 = "1" * 64, "2" * 64
IMAGES = [{"ID": "sha256:" + A, "Repository": "nginx", "Tag": "1.27", "Size": "192MB", "CreatedSince": "3 weeks ago", "CreatedAt": "2026-11-10 08:00:00 +0000 UTC"},
          {"ID": "sha256:" + A, "Repository": "nginx", "Tag": "latest", "Size": "192MB", "CreatedSince": "3 weeks ago", "CreatedAt": "2026-11-10 08:00:00 +0000 UTC"},
          {"ID": "sha256:" + B, "Repository": "jellyfin/jellyfin", "Tag": "latest", "Size": "2.49GB", "CreatedSince": "2 days ago", "CreatedAt": "2026-11-30 10:00:00 +0100 WAT"},
          {"ID": "sha256:" + C, "Repository": "<none>", "Tag": "<none>", "Size": "88MB", "CreatedSince": "2 months ago", "CreatedAt": "bad"}]
calls = []
def fake(*a, timeout=60):
    calls.append(a)
    ok = lambda out: types.SimpleNamespace(returncode=0, stdout=out, stderr="")
    if a[0] == "version":
        return ok("27.0\n")
    if a[0] == "images":
        return ok("\n".join(json.dumps(x) for x in IMAGES if x["ID"][7:] not in GONE))
    if a[0] == "ps":
        return ok(CT1 + "\n" + CT2 + "\n")
    if a[0] == "inspect":
        return ok(f"sha256:{B} /jellyfin\nsha256:{B} /jelly-old\n")
    if a[:2] == ("system", "df"):
        return ok(json.dumps({"Type": "Images", "Size": "2.77GB", "Reclaimable": "280MB (10%)"}) + "\n" + json.dumps({"Type": "Containers", "Size": "1kB"}))
    if a[:2] == ("image", "inspect"):
        return ok(json.dumps([{"RepoTags": ["nginx:1.27", "nginx:latest"], "Created": "2026-11-10T08:00:00Z", "Os": "linux", "Architecture": "amd64",
                               "Size": 192000000, "RootFS": {"Layers": ["x", "y", "z"]},
                               "Config": {"Cmd": ["nginx", "-g", "daemon off;"], "Entrypoint": ["/docker-entrypoint.sh"], "ExposedPorts": {"80/tcp": {}},
                                          "Env": ["PATH=/usr/bin", "DB_PASSWORD=hunter2", "URL=https://u:pw@example.com/x"], "Labels": {"maintainer": "NGINX"}}}]))
    if a[0] == "rmi":
        if a[1] in (A, "nginx:1.27", "nginx:latest"):
            REMOVED.append(a[1])
            if a[1] == "nginx:latest":
                GONE.add(A)
            return ok("Untagged\n")
        return types.SimpleNamespace(returncode=1, stdout="", stderr="Error: conflict: unable to remove\n")
    if a[:2] == ("image", "prune"):
        return ok("Total reclaimed space: 280MB\n")
    return types.SimpleNamespace(returncode=1, stdout="", stderr="unexpected " + " ".join(a))
GONE, REMOVED = set(), []
H["docker"] = fake
def run(fn, *args):
    o = io.StringIO()
    try:
        with contextlib.redirect_stdout(o):
            fn(*args)
        return o.getvalue()
    except Refused as e:
        return "REFUSED " + str(e)

lst = json.loads(run(H["cmd_list"]))
ims = {i["id"]: i for i in lst["images"]}
check(len(ims) == 3 and ims[A]["tags"] == ["nginx:1.27", "nginx:latest"] and ims[A]["repository"] == "nginx" and not ims[A]["dangling"], f"names grouped: {ims.get(A)}")
check(ims[B]["used"] and ims[B]["used_by"] == ["jelly-old", "jellyfin"] and not ims[A]["used"] and ims[A]["used_by"] == [], f"containers using each: {ims[B]}")
check(ims[C]["dangling"] and ims[C]["tags"] == [] and ims[C]["created_at"] is None, f"a dangling image: {ims[C]}")
check(ims[A]["created_at"] == 1794297600 and ims[B]["created_at"] == 1796029200, f"when made: {ims[A]['created_at']} {ims[B]['created_at']}")
check(lst["disk"] == {"size": "2.77GB", "reclaimable": "280MB (10%)"}, f"disk use: {lst['disk']}")
check(all(set(i) >= {"id", "repository", "tag", "dangling", "size", "created", "used"} for i in lst["images"]), "the fields New container already reads stay")

ins = json.loads(run(H["cmd_inspect"], A))
env = {k: (v, h) for k, v, h in ins["env"]}
check(env["DB_PASSWORD"] == ("(hidden)", True) and env["PATH"] == ("/usr/bin", False) and env["URL"][0] == "https://u:***@example.com/x",
      f"secret-looking values hidden: {env}")
check(ins["layers"] == 3 and ins["ports"] == ["80/tcp"] and ins["cmd"] == ["nginx", "-g", "daemon off;"] and ins["labels"] == [["maintainer", "NGINX"]]
      and ins["used_by"] == [], f"inspect: {ins}")
check(run(H["cmd_inspect"], "../x").startswith("REFUSED"), "inspect needs an image id")

check("uses this image" in run(H["cmd_remove"], B) and not [c for c in calls if c[0] == "rmi"], "an image in use is refused before Docker is asked")
check(run(H["cmd_remove"], A).strip() == "ok" and REMOVED == ["nginx:1.27", "nginx:latest"], f"every name taken off, no id needed once gone: {REMOVED}")
check(all("-f" not in c and "--force" not in c for c in calls if c[0] == "rmi"), "never forced")
check("no such image" in run(H["cmd_remove"], A), "a removed image is gone")
check("unable to remove" in run(H["cmd_remove"], C), "Docker's refusal is passed on")
check("280MB" in run(H["cmd_prune"], True) and ("image", "prune", "-f", "-a") in calls, "prune-unused is image prune -a")
run(H["cmd_prune"])
check(("image", "prune", "-f") in calls, "prune stays dangling only")
rule = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-images").read()
for v in ("list,", "inspect *,", "remove *,", "prune,", "prune-unused,", "check"):
    check("/usr/local/sbin/adminpanel-images " + v in rule, f"sudo rule: {v}")

# ---- the routes
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "look": {"hash": ph.hash("Look!pass123"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s_, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, ops, look = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("look", "Look!pass123")
import images, audit as AU
fake_sudo = os.path.join(d, "fakesudo")
open(fake_sudo, "w").write('#!/bin/sh\nshift\nshift\necho "$*" >> ' + d + '/sudo.log\ncase "$1" in\n  inspect) echo \'{"id": "x", "env": []}\' ;;\n'
                           '  prune-unused) echo "Total reclaimed space: 1GB" ;;\n  *) echo ok ;;\nesac\n')
os.chmod(fake_sudo, 0o755)
images.SUDO = fake_sudo
check(look.get("/api/images/inspect?id=" + A).json()["id"] == "x", "anyone signed in may read an image's details")
check(boss.get("/api/images/inspect?id=nope").status_code == 400, "a bad id is refused")
check(ops.post("/api/images/prune-unused").status_code == 403 and look.post("/api/images/prune-unused").status_code == 403, "remove-all-unused: administrators only")
r = boss.post("/api/images/prune-unused")
check(r.status_code == 200 and "1GB" in r.json()["output"], f"prune-unused: {r.text}")
check("prune-unused" in open(os.path.join(d, "sudo.log")).read(), "the helper is asked")
ev = [x["event"] for x in map(json.loads, AU.AUDIT.read_text().splitlines()) if x.get("event", "").startswith("image_")]
check(ev == ["image_prune_unused"], f"audited: {ev}")
import roles
check(roles.decide("operator", "POST", "/api/images/remove") is None and roles.decide("operator", "POST", "/api/images/prune") is None,
      "removing one unused image and pruning dangling ones stay open to operators")

js = open("static/page/images.js").read()
check("innerHTML" not in js and "/api/images/inspect" in js and "/api/images/prune-unused" in js and "/api/containers/pull" in js
      and "/containers.html?image=" in js and "DK.summary" in js, "the page")
html = open("static/images.html").read()
check("/dockercards.js" in html and "/dockercards.css" in html and 'id="pullbox"' in html and 'id="pruneall"' in html, "the page's parts")
cj = open("static/page/containers.js").read()
check('get("image")' in cj and "i.tags" in cj, "New container takes the image from the Images page, and offers every name")
print("\n".join(fails) if fails else "images page ok")
sys.exit(1 if fails else 0)
