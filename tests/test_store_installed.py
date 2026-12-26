"""7.9.108: the app store's Installed tab: every container as the store shows it, matched by its image (a panel or
LinuxServer.io template's title and what it is; a Docker Hub image's name; anything else as it is), with its state, Open
links, an update of its tag and newer versions already known (never asking Docker Hub), grouped by stack. Administrators
on the web, the `templates` capability on the phone (contract section 58). Records a fixture for the app
(store_installed_79108)."""
import os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from pathlib import Path
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import auth, containers, lsiocatalog, containerversions, dockerhub, paneladmin, mobile, mobilecontainers
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
paneladmin.check_totp = auth.check_totp
A, B, C, D, E = ("a" * 64, "b" * 64, "c" * 64, "d" * 64, "e" * 64)
ROWS = [
    {"id": A, "name": "jellyfin", "image": "lscr.io/linuxserver/jellyfin:latest", "state": "running", "status": "Up 2 days", "ports": "0.0.0.0:8096->8096/tcp", "project": "", "icon": "jellyfin", "update": "update"},
    {"id": B, "name": "web", "image": "grafana/grafana:11.2.0", "state": "running", "status": "Up", "ports": "127.0.0.1:8080->80/tcp, 0.0.0.0:8443->443/tcp", "project": "", "icon": "nginx", "update": ""},
    {"id": C, "name": "app", "image": "ghcr.io/me/app:1.0", "state": "exited", "status": "Exited (0)", "ports": "", "project": "", "icon": None, "update": ""},
    {"id": D, "name": "blog-db-1", "image": "postgres:16.4", "state": "running", "status": "Up", "ports": "", "project": "blog", "icon": None, "update": ""},
    {"id": E, "name": "sonarr", "image": "lscr.io/linuxserver/sonarr:4.0.11", "state": "running", "status": "Up", "ports": "", "project": "", "icon": None, "update": ""},
]
state = {"rows": ROWS}
containers.listing = lambda user=None: {"installed": True, "running": True, "containers": state["rows"]}
lsiocatalog.templates = lambda: ([{"id": "sonarr", "title": "Sonarr", "category": "Media", "image": "lscr.io/linuxserver/sonarr:latest",
                                   "about": "Finds and downloads TV shows.", "docs": "", "source": "lsio", "ports": [], "volumes": [], "env": []}], {"count": 1})
mobilecontainers._vpn = lambda: {}
asked = []
dockerhub.fetch = lambda path: asked.append(path) or {"results": [], "next": None}
from app import app
def login(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    check(c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200, f"{u} signed in")
    return c
boss, op = login("boss", "Boss!pass123"), login("op", "Op!pass12345")
check(op.get("/api/containers/templates/installed").status_code == 403, "an operator cannot (the store is for administrators)")

# newer versions: none known yet, so none shown and Docker Hub is not asked
r = boss.get("/api/containers/templates/installed")
j = r.json()
check(r.status_code == 200 and j["running"] and len(j["apps"]) == 5, f"every container: {r.status_code} {len(j.get('apps', []))}")
check(asked == [], "Docker Hub is never asked by the Installed tab")
a = {x["name"]: x for x in j["apps"]}
check(a["jellyfin"]["source"] == "panel" and a["jellyfin"]["title"] == "Jellyfin" and a["jellyfin"]["template"] == "jellyfin" and a["jellyfin"]["about"],
      f"a panel template, matched by its image: {a['jellyfin']['title']}")
check(a["sonarr"]["source"] == "lsio" and a["sonarr"]["title"] == "Sonarr" and a["sonarr"]["category"] == "Media", "a LinuxServer.io template, another tag")
check(a["web"]["source"] == "hub" and a["web"]["title"] == "grafana/grafana" and a["web"]["newer"] is None, f"a Docker Hub image no template covers: its name; no versions known yet: {a['web']['source']} {a['web']['title']}")
check(a["app"]["source"] == "other" and a["app"]["title"] == "ghcr.io/me/app" and a["app"]["open"] == [], "another registry, stopped: no Open")
check(a["blog-db-1"]["stack"] == "blog" and a["blog-db-1"]["title"] == "PostgreSQL", "a stack's container says its stack (and matches the panel's PostgreSQL template)")
check(a["jellyfin"]["open"] == [{"port": 8096, "host": "", "scheme": "http", "vpn": False}], f"Open links: {a['jellyfin']['open']}")
check([o["port"] for o in a["web"]["open"]] == [8443] and a["web"]["open"][0]["scheme"] == "https", "a port on 127.0.0.1 has no Open; 443 is https")
check([x["name"] for x in j["apps"]][-1] == "blog-db-1", "stacks after the other apps")
check(j["counts"] == {"apps": 5, "running": 4, "updates": 1}, f"the counts: {j['counts']}")

# once the Containers page has read nginx's tags, its newer versions show
containerversions._tags["grafana/grafana"] = (time.time(), [("11.2.1", True, "2026-12-01"), ("11.3.0", True, "")])
j = boss.get("/api/containers/templates/installed").json()
w = next(x for x in j["apps"] if x["name"] == "web")
check(w["newer"]["fix"]["tag"] == "11.2.1" and w["newer"]["minor"]["tag"] == "11.3.0" and j["counts"]["updates"] == 2, f"known newer versions: {w['newer']}")
containerversions._tags["grafana/grafana"] = (time.time() - 7 * 3600, containerversions._tags["grafana/grafana"][1])
check(next(x for x in boss.get("/api/containers/templates/installed").json()["apps"] if x["name"] == "web")["newer"] is None, "older than six hours: not shown")
containerversions._tags["grafana/grafana"] = (time.time(), [("11.2.1", True, "2026-12-01"), ("11.3.0", True, "")])

containers.listing = lambda user=None: {"installed": True, "running": False, "error": "Docker is not running", "containers": []}
j = boss.get("/api/containers/templates/installed").json()
check(j["running"] is False and j["apps"] == [] and "not running" in j["error"], "Docker not running: said so")
containers.listing = lambda user=None: {"installed": True, "running": True, "containers": state["rows"]}

# the phone
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
def pair(c, pw, ro=False):
    jj = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": "P", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver").post("/api/mobile/pair", json={"code": jj["code"], "device": "Pixel"}).json()["token"]
    return {"Authorization": f"Bearer {t}"}
phone = TestClient(app, base_url="https://testserver")
hb, hr, ho = pair(boss, "Boss!pass123"), pair(boss, "Boss!pass123", True), pair(op, "Op!pass12345")
check(phone.get("/api/mobile/v1/capabilities", headers=hb).json()["data"]["features"]["store_installed"] is True, "the feature")
r = phone.get("/api/mobile/v1/templates/installed", headers=hb)
check(r.status_code == 200 and len(r.json()["data"]["apps"]) == 5, f"the phone sees them: {r.status_code}")
import fixturesave
fixturesave.save(os.environ.get("FIXDIR", d), "store_installed_79108", r)
for h, who in ((hr, "a read-only phone"), (ho, "an operator's phone")):
    check(phone.get("/api/mobile/v1/templates/installed", headers=h).status_code == 403, f"{who} cannot")
check(phone.get("/api/mobile/v1/templates/jellyfin", headers=hb).status_code in (200, 404), "a template's own route still works beside it")

# the page
html, js = open("static/containers.html").read(), open("static/page/containers.js").read()
check('data-from="installed"' in html and '"/api/containers/templates/installed"' in js and "drawInstalled" in js and '"Manage"' in js, "the Installed tab")
print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
