"""Templates as stacks (6.86.0): every template that may be a stack becomes a Compose file the stacks helper accepts as
written and as Docker would read it; the ready app + database pairs; passwords made here, shared where they must be;
ports (VPN, this machine, free numbers, a database never published); the apps stacks refuse too; the route
(administrators only) and the hand-over to the Stacks editor."""
import json, os, sys, tempfile, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

import yaml
import apptemplates as A, lsiocatalog as L
src = open("packaging/live/sbin/adminpanel-stacks").read()
S = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-stacks", "exec"), S)
check(L.BAD_CAPS == S["BAD_CAPS"], "the catalog knows the same refused capabilities as the stacks helper")

def as_docker(doc, home):
    """What `docker compose config` makes of the parts the helper checks: short volumes as binds or volumes, paths made full."""
    cfg = json.loads(json.dumps(doc))
    for s in cfg["services"].values():
        vols = []
        for v in s.get("volumes", []):
            a, b = v.split(":", 1)
            if a.startswith(("./", "/")):
                vols.append({"type": "bind", "source": os.path.normpath(os.path.join(home, a)), "target": b.split(":")[0]})
            else:
                vols.append({"type": "volume", "source": a, "target": b.split(":")[0]})
        s["volumes"] = vols
    return cfg

none = {"tcp": set(), "udp": set()}
lt = L.templates()[0]
every = A.CATALOG + A.STACKS + [t for t in lt if t["stack_ok"]]
check(len(every) >= 200, f"templates that may be stacks: {len(every)}")
for t in every:
    name = A.STACK_NAME.match(t["id"].replace("lsio-", "")[:60]) and t["id"].replace("lsio-", "")[:60] or "app"
    text, vp = A.build_stack(t, name, none, True, "10.77.0.130", 1000, 1000, "Etc/UTC")
    doc = yaml.safe_load(text)
    probs = S["check_raw"](doc) + S["check_config"](as_docker(doc, S["BASE"] + "/" + name), S["BASE"] + "/" + name)
    check(not probs, f"{t['id']}: the stacks helper refuses it: {probs}")
    check(text.startswith("# ") and t["docs"] in text, f"{t['id']}: says what it is and where its instructions are")
    for sname, s in doc["services"].items():
        for p in s.get("ports", []):
            check(p.count(":") in (1, 2), f"{t['id']}: port {p}")
        if t.get("kind") != "stack":
            check(s.get("container_name") == name, f"{t['id']}: the container is called as the stack")
    check(all(v in [int(p.split(":")[1]) for s in doc["services"].values() for p in s.get("ports", []) if p.startswith("127.0.0.1:")] for v in vp),
          f"{t['id']}: a VPN port is published on 127.0.0.1: {vp}")

# the pairs: one password per name, used by the app and its database, never published
wp = next(t for t in A.STACKS if t["id"] == "stack-wordpress")
doc = yaml.safe_load(A.build_stack(wp, "blog", none, False, "", 1000, 1000, "Etc/UTC")[0])
pw = doc["services"]["app"]["environment"]["WORDPRESS_DB_PASSWORD"]
check(pw == doc["services"]["db"]["environment"]["MARIADB_PASSWORD"] and len(pw) >= 20, "WordPress and its database share their password")
check("ports" not in doc["services"]["db"] and doc["volumes"] == {"db": {}}, f"the database is not published; its volume is named: {doc}")
doc2 = yaml.safe_load(A.build_stack(wp, "blog", none, False, "", 1000, 1000, "Etc/UTC")[0])
check(doc2["services"]["app"]["environment"]["WORDPRESS_DB_PASSWORD"] != pw, "a new password each time")
nc = yaml.safe_load(A.build_stack(A.STACKS[0], "cloud", none, False, "", 1000, 1000, "Etc/UTC")[0])
e = nc["services"]["db"]["environment"]
check(e["MYSQL_ROOT_PASSWORD"] != e["MYSQL_PASSWORD"], "the root password and the app's are different")
check(nc["services"]["app"]["ports"] == ["8445:443"] and nc["services"]["app"]["environment"]["PUID"] == "1000", f"nextcloud: {nc['services']['app']}")
gt = yaml.safe_load(A.build_stack(next(t for t in A.STACKS if t["id"] == "stack-gitea"), "git", {"tcp": {3000}, "udp": set()}, False, "", 1001, 1002, "Etc/UTC")[0])
check(gt["services"]["app"]["ports"] == ["3001:3000", "2222:22"] and gt["services"]["app"]["environment"]["USER_UID"] == "1001", f"gitea: a taken port moves: {gt['services']['app']}")

# one container: blender on the VPN, wireguard with its capability, a read-only folder
text, vp = A.build_stack(A.CATALOG[0], "blender", {"tcp": {3000}, "udp": set()}, True, "10.77.0.130", 1000, 1000, "Etc/UTC")
b = yaml.safe_load(text)["services"]["blender"]
check(b["ports"] == ["127.0.0.1:3002:3000", "127.0.0.1:3001:3001"] and vp == [3001, 3002] and b["shm_size"] == "1024m", f"blender: {b}, {vp}")
check("goes on the Quick VPN when the stack is deployed" in text and "https://10.77.0.130:3001" in text and yaml.safe_load(text)["x-adminpanel"] == {"vpn": [3001, 3002]},
      "6.87.0: says it goes on the VPN when deployed, and asks for it")
wg = yaml.safe_load(A.build_stack(next(t for t in lt if t["title"] == "wireguard"), "wg", none, False, "", 1000, 1000, "Etc/UTC")[0])["services"]["wg"]
check(wg["cap_add"] == ["NET_ADMIN"] and wg["ports"] == ["51820:51820/udp"], f"wireguard: {wg}")
ng = yaml.safe_load(A.build_stack(next(t for t in A.CATALOG if t["id"] == "nginx"), "site", none, False, "", 1000, 1000, "Etc/UTC")[0])["services"]["site"]
check(ng["volumes"] == ["./html:/usr/share/nginx/html:ro"], f"read only: {ng}")
pg = yaml.safe_load(A.build_stack(next(t for t in A.CATALOG if t["id"] == "postgres"), "pg", none, True, "10.77.0.130", 1000, 1000, "Etc/UTC")[0])
check(pg["services"]["pg"]["ports"] == ["127.0.0.1:5432:5432"] and pg["volumes"] == {"data": {}} and len(pg["services"]["pg"]["environment"]["POSTGRES_PASSWORD"]) >= 20,
      f"a database on this machine only, its own password: {pg}")
check({t["title"] for t in lt if t["needs"] and t["stack_ok"]} >= {"wireguard", "swag", "vscode"} and not any(t["stack_ok"] for t in lt if t["title"] in ("plex", "kasm", "homeassistant")),
      "which apps may be stacks")

# the route
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth, containers, vpnports
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
class R:
    def __init__(self, o): self.stdout = o
containers.run = lambda *a, timeout=100: R(json.dumps({"installed": True, "running": True, "containers": [{"id": "a" * 64, "name": "x", "image": "x", "state": "running", "ports": "0.0.0.0:8445->443/tcp"}]}))
vpnports.info = lambda: {"vpn": False, "address": "", "ports": []}
A._listening = lambda: {"tcp": set(), "udp": set()}
from app import app
web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert web.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
op = TestClient(app, base_url="https://testserver", client=("203.0.113.8", 4444))
assert op.post("/api/login", json={"username": "op", "password": "Op!pass12345", "code": "123456"}).status_code == 200
r = web.post("/api/containers/templates/stack", json={"id": "stack-nextcloud", "name": "cloud"})
check(r.status_code == 200 and "8446:443" in r.json()["yaml"] and r.json()["vpn_ports"] == [], f"8445 is taken by a container: {r.text[:300]}")
check(web.post("/api/containers/templates/stack", json={"id": "lsio-wireguard", "name": "wg"}).status_code == 200, "wireguard as a stack")
r = web.post("/api/containers/templates/stack", json={"id": "lsio-plex", "name": "plex"})
check(r.status_code == 400 and "stacks do not offer either" in r.text, f"plex: {r.text}")
check(web.post("/api/containers/templates/stack", json={"id": "nope", "name": "x"}).status_code == 404, "unknown template")
check(web.post("/api/containers/templates/stack", json={"id": "blender", "name": "Bad Name"}).status_code == 400, "a stack name")
check(op.post("/api/containers/templates/stack", json={"id": "blender", "name": "b"}).status_code == 403, "operators may not")
j = web.get("/api/containers/templates").json()
tp = {t["id"]: t for t in j["templates"]}
check(tp["stack-gitea"]["kind"] == "stack" and tp["stack-gitea"]["category"] == "App + database" and tp["lsio-swag"]["stack_ok"] and not tp["lsio-plex"]["stack_ok"]
      and tp["blender"]["stack_ok"], "the page learns which are stacks")

# the pages
cj, sj, html = open("static/page/containers.js").read(), open("static/page/stacks.js").read(), open("static/containers.html").read()
check('"/api/containers/templates/stack"' in cj and 'sessionStorage.setItem("ap-stack-draft"' in cj and 'location.href = "/compose.html#new-stack"' in cj, "the Containers page hands the file over")
check('sessionStorage.getItem("ap-stack-draft"' in sj and 'sessionStorage.removeItem("ap-stack-draft")' in sj and "openDraft()" in sj, "the Stacks editor opens it once")
check("Make it a stack instead" in cj and "makeStack(t)" in cj and "<b>stack</b>" in html, "the buttons and the words")

print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
