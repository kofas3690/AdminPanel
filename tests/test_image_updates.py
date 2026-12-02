"""Which containers have a newer image (6.80.0): image names, the registry conversation (token, redirect, digest; the
network stood in for), the comparison (current, downloaded, update, unknown, pinned, local), alerts and phone events,
the lists, Check now and the switch (roles, audit), forgetting after Recreate, and the pages."""
import json, os, sys, tempfile, time, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

import imageupdates as U
P = U.parse_ref
check(P("nginx") == ("registry-1.docker.io", "library/nginx", "latest", None), f"Docker Hub's own images: {P('nginx')}")
check(P("jellyfin/jellyfin:10.10") == ("registry-1.docker.io", "jellyfin/jellyfin", "10.10", None), "a Docker Hub image with a tag")
check(P("lscr.io/linuxserver/jellyfin:latest") == ("lscr.io", "linuxserver/jellyfin", "latest", None), "another registry")
check(P("localhost:5000/app:1") == ("localhost:5000", "app", "1", None), "a registry with a port")
check(P("docker.io/library/redis:7") == ("registry-1.docker.io", "library/redis", "7", None), "docker.io written out")
check(P("nginx@sha256:" + "a" * 64)[3] == "sha256:" + "a" * 64, "a pinned version")
for bad in ("", "UPPER/Case", "a b", "nginx@sha256:short", "x/../y", "sha256:" + "1" * 64):
    check(P(bad) is None, f"not an image name: {bad!r}")
check(U.norm("nginx") == "nginx:latest" and U.norm("localhost:5000/app") == "localhost:5000/app:latest" and U.norm("a/b:1") == "a/b:1", "names with their tag")

# ---- the registry conversation
DG = "sha256:" + "d" * 64
calls = []
def fake_req(method, url, headers):
    calls.append((method, url, dict(headers)))
    if url.startswith("https://auth.docker.io/token"):
        return 200, {}, json.dumps({"token": "T0K"}).encode()
    if "registry-1.docker.io" in url:
        if headers.get("Authorization") != "Bearer T0K":
            return 401, {"WWW-Authenticate": 'Bearer realm="https://auth.docker.io/token",service="registry.docker.io",scope="repository:library/nginx:pull"'}, b""
        if "/nosuch/" in url:
            return 404, {}, b""
        return 200, {"Docker-Content-Digest": DG}, b""
    if url.startswith("https://lscr.io/"):
        return 307, {"Location": "https://ghcr.io/v2/linuxserver/jellyfin/manifests/latest"}, b""
    if url.startswith("https://ghcr.io/"):
        return 200, {}, b'{"manifest": 1}' if method == "GET" else b""      # no digest on HEAD: worked out from GET
    if url.startswith("https://private.example/"):
        return 401, {"WWW-Authenticate": 'Basic realm="x"'}, b""
    raise OSError("unreachable")
U._req = fake_req
check(U.remote_digest("nginx:1.27") == (DG, ""), "Docker Hub: anonymous token, then the digest")
tok = [c for c in calls if c[1].startswith("https://auth.docker.io/token")]
check(tok and "scope=repository%3Alibrary%2Fnginx%3Apull" in tok[0][1] and "service=registry.docker.io" in tok[0][1], f"the token request: {tok}")
check(all(c[0] == "HEAD" for c in calls if "registry-1" in c[1]), "only HEAD requests to the registry: nothing is downloaded")
import hashlib
calls.clear()
dg, why = U.remote_digest("lscr.io/linuxserver/jellyfin:latest")
check(dg == "sha256:" + hashlib.sha256(b'{"manifest": 1}').hexdigest() and calls[1][1].startswith("https://ghcr.io/"), f"a redirect, then a registry without HEAD digests: {dg} {why}")
check(U.remote_digest("nosuch/thing:1")[1].startswith("the registry has no such name"), "a name the registry does not know")
check("sign-in" in U.remote_digest("private.example/app:1")[1], "a private registry")
check(U.remote_digest("other.example/app:1")[0] is None and "could not reach" in U.remote_digest("other.example/app:1")[1], "no network")
check(U._token('Bearer realm="http://plain.example/token"') is None, "a sign-in service without https is not used")

# ---- the comparison
OLD, NEW, NEWER = "sha256:" + "1" * 64, DG, "sha256:" + "3" * 64
images = [
    {"id": "i1", "tags": [], "digests": [OLD], "used_by": ["web-old"]},                  # the old nginx, still used
    {"id": "i2", "tags": ["nginx:1.27"], "digests": [NEW], "used_by": ["web-new"]},      # the newest
    {"id": "i3", "tags": ["jellyfin/jellyfin:latest"], "digests": [OLD], "used_by": ["jf"]},
    {"id": "i4", "tags": ["mytool:1"], "digests": [], "used_by": ["built"]},
    {"id": "i5", "tags": ["private.example/app:1"], "digests": [OLD], "used_by": ["priv"]},
]
ctrs = [{"id": "c1", "name": "web-old", "image": "nginx:1.27"}, {"id": "c2", "name": "web-new", "image": "nginx:1.27", "project": "site"},
        {"id": "c3", "name": "jf", "image": "jellyfin/jellyfin"}, {"id": "c4", "name": "built", "image": "mytool:1"},
        {"id": "c5", "name": "pin", "image": "nginx@sha256:" + "a" * 64}, {"id": "c6", "name": "priv", "image": "private.example/app:1"}]
asked = []
def ask(ref):
    asked.append(ref)
    return {"nginx:1.27": (NEW, ""), "jellyfin/jellyfin:latest": (NEWER, ""), "private.example/app:1": (None, "the registry wants a sign-in (a private image?)")}[ref]
res = U.check(ctrs, images, ask)
st = {n: r["status"] for n, r in res.items()}
check(st == {"web-old": "downloaded", "web-new": "current", "jf": "update", "built": "local", "pin": "pinned", "priv": "unknown"}, f"statuses: {st}")
check(sorted(asked) == ["jellyfin/jellyfin:latest", "nginx:1.27", "private.example/app:1"], f"each name asked once: {asked}")
check(res["priv"]["error"].startswith("the registry wants") and res["jf"]["ref"] == "jellyfin/jellyfin:latest" and res["web-new"]["project"] == "site", "details kept")

# ---- results, alerts, phone events
U.FILE.parent.mkdir(parents=True, exist_ok=True)
U.FILE.write_text(json.dumps({"checked": int(time.time()), "containers": res}))
al = U.alerts()
check([a["id"] for a in al] == ["image-update:jf", "image-update:web-old"] and al[0]["link"] == "/container.html?id=c3" and al[0]["severity"] == "warning"
      and "recreate" in al[1]["detail"].lower(), f"one alert per container with a newer image: {al}")
import alerts as AL
check({"image-update:jf", "image-update:web-old"} <= {a["id"] for a in AL.scan()[1]}, "they are on the Alerts page")
import mobileevents
check(mobileevents.classify(al[0]) == ("image_update", "container", "jf", "containers", None), "the phone opens its Containers screen")
U.SETTINGS.write_text(json.dumps({"enabled": False}))
check(U.alerts() == [], "switched off: no alerts")
U.SETTINGS.write_text(json.dumps({"enabled": True}))
U.FILE.write_text(json.dumps({"checked": int(time.time()) - 9 * 86400, "containers": res}))
check(U.results() == {} and U.alerts() == [], "a check older than 8 days is not trusted")
U.FILE.write_text(json.dumps({"checked": int(time.time()), "containers": res}))
U.forget(["jf"])
check("jf" not in U.results()["containers"] and "web-old" in U.results()["containers"], "forgotten after its Recreate")
U.forget(project="site")
check("web-new" not in U.results()["containers"], "a stack's containers forgotten after its Update")
U.FILE.write_text(json.dumps({"checked": int(time.time()) - 600, "containers": res}))

# ---- routes and lists
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s_, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app
def web(u, p):
    cl = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert cl.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return cl
boss, ops, eye = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234")
import containers, images as IM, compose
containers.run = lambda *a, **k: types.SimpleNamespace(stdout=json.dumps({"installed": True, "running": True, "containers": ctrs}) if a[0] == "list"
    else json.dumps({"id": "c3", "name": "jf", "image": "jellyfin/jellyfin", "labels": [], "env": [], "state": {}}))
IM.run = lambda *a, **k: types.SimpleNamespace(stdout=json.dumps({"installed": True, "running": True, "images": images}))
g = eye.get("/api/containers/updates").json()
check(g["enabled"] is True and g["checked"] and g["containers"]["jf"]["status"] == "update", f"anyone signed in sees the results: {g}")
lst = {c["name"]: c["update"] for c in eye.get("/api/containers").json()["containers"]}
check(lst["jf"] == "update" and lst["web-old"] == "downloaded" and lst["built"] == "local", f"the container list: {lst}")
check(eye.get("/api/containers/inspect?id=" + "c" * 64).json()["update"]["status"] == "update", "the container's page")
imgs = {im["id"]: im["update"] for im in eye.get("/api/images").json()["images"]}
check(imgs["i3"] == "update" and imgs["i1"] == "downloaded" and imgs["i2"] == "", f"the image list: {imgs}")
compose.stacks_run = lambda *a, **k: types.SimpleNamespace(stdout=json.dumps({"installed": True, "stacks": [{"name": "site", "services": [], "containers": [{"name": "jf"}, {"name": "web-new"}]}]}))
st = boss.get("/api/compose/stacks").json()["stacks"][0]
check(st["updates"] == 1 and st["containers"][0]["update"] == "update", f"a stack's updates: {st}")
check(eye.post("/api/containers/updates/check").status_code == 403, "a viewer cannot start a check")
started = []
U.run_check = lambda who="system": started.append(who) or True
r = ops.post("/api/containers/updates/check")
check(r.status_code == 200 and r.json()["started"], f"an operator can: {r.text}")
time.sleep(0.2)
check(started == ["ops"], f"the check runs as who asked: {started}")
U.FILE.write_text(json.dumps({"checked": int(time.time()), "containers": res}))
check(ops.post("/api/containers/updates/check").status_code == 429, "not twice within two minutes")
check(ops.post("/api/containers/updates/settings", json={"enabled": False}).status_code == 403, "only administrators switch the daily check")
check(boss.post("/api/containers/updates/settings", json={"enabled": False}).json() == {"enabled": False} and not U.enabled(), "administrators can")
import audit as A
ev = [x["event"] for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event", "").startswith("image_updates")]
check(ev == ["image_updates_check", "image_updates_settings"], f"audited: {ev}")
import mobilecontainers
check(mobilecontainers._row({"id": "c" * 64, "update": "update"}, None)["update"] == "update", "the phone's rows carry it")

# ---- the real check end to end, with the helpers and the registry stood in for
import importlib
importlib.reload(U)
U.remote_digest = lambda ref: ask(ref)
U.SETTINGS.write_text(json.dumps({"enabled": True}))
U.FILE.unlink()
check(U.run_check("system") is True and U.results()["containers"]["jf"]["status"] == "update", "a whole check writes its results")
ev = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "image_updates_checked"]
check(ev and ev[-1]["found"] == 2 and ev[-1]["unknown"] == 1, f"the check is audited with what it found: {ev}")

src = open("packaging/live/sbin/adminpanel-images").read()
check('"--digests"' in src and 'im["digests"].append(dg)' in src, "the images helper gives the digests")
check(" imageupdates " in open("packaging/build.sh").read(), "the module is packaged")
js = open("static/page/containers.js").read()
check("/api/containers/updates/check" in js and '"updates", "Updates"' in js and "Update available" in js and "innerHTML" not in js, "the Containers page")
check("updnote" in open("static/page/container.js").read() and "s.updates" in open("static/page/stacks.js").read() and "im.update" in open("static/page/images.js").read(),
      "the container page, stacks and images")
print("\n".join(fails) if fails else "image updates ok")
sys.exit(1 if fails else 0)
