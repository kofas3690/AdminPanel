"""App templates (6.83.0): every template in the catalog becomes a description that the route and the Docker helper
accept unchanged (no privileged mode, no system folder), ports are moved off numbers in use, databases stay on this
machine, web pages go on the VPN when Quick VPN is set up, PUID/PGID/TZ come from this server, passwords are never
made on the server, the route is for administrators, and the page uses it."""
import io, json, os, sys, tempfile, types, re
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

import apptemplates, containers
from pydantic import ValidationError

# --- the Docker helper, as test_containers_run loads it (never makes folders, never runs Docker)
src = open("packaging/live/sbin/adminpanel-docker").read()
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-docker", "exec"), H)
class Refused(Exception):
    pass
def die(msg, code=2):
    raise Refused(f"{code}:{msg}")
H["die"] = die
H["make_missing"] = lambda: None
H["docker"] = lambda *a, timeout=30: types.SimpleNamespace(returncode=0, stdout="bridge\nhost\nnone\n" if a[:2] == ("network", "ls") else "", stderr="")

none = {"tcp": set(), "udp": set()}
ids = [t["id"] for t in apptemplates.CATALOG]
check(len(ids) == len(set(ids)) and len(ids) >= 12, f"the catalog: unique ids, at least 12 apps: {ids}")
for vpn in (False, True):
    for t in apptemplates.CATALOG:
        r = apptemplates.resolve(t, none, vpn, 1000, 1000, "Africa/Accra")
        name = t["id"] + "-2"
        env = [[e["name"], "x" * 24 if e["secret"] else e["value"]] for e in r["env"]]
        spec = {"image": r["image"], "name": name, "restart": "unless-stopped",
                "ports": [{k: p[k] for k in ("host", "container", "proto", "ip")} for p in r["ports"]],
                "volumes": [{**v, "source": v["source"].replace("{name}", name)} for v in r["volumes"]], "env": env, "shm_mb": r["shm_mb"]}
        try:
            containers.RunSpec(**spec)
        except ValidationError as e:
            check(False, f"{t['id']}: the route refuses it: {e}")
            continue
        for p in spec["ports"]:
            if p["ip"] == "vpn":
                p["ip"] = "127.0.0.1"                     # what run_new does before the helper
        if spec["shm_mb"] is None:
            spec.pop("shm_mb")
        try:
            args = H["build_run"](dict(spec, by="boss"))
        except Refused as e:
            check(False, f"{t['id']}: the helper refuses it: {e}")
            continue
        text = " ".join(map(str, args))
        check("--privileged" not in text and "--cap-add" not in text and "--device" not in text, f"{t['id']}: nothing more than the form can do")
        for v in spec["volumes"]:
            if v["source"].startswith("/"):
                check(v["source"].startswith("/srv/apps/" + name + "/"), f"{t['id']}: folders go under /srv/apps/NAME: {v}")
            else:
                check(re.fullmatch(r"[a-z0-9][a-z0-9_.-]*", v["source"]) and v["source"].startswith(name + "_"), f"{t['id']}: a volume is named after it: {v}")
        for p in r["ports"]:
            if any(q.get("local") for q in t["ports"] if q["container"] == p["container"]):
                check(p["ip"] == "127.0.0.1", f"{t['id']}: a database stays on this machine")
            elif p["web"]:
                check(p["ip"] == ("vpn" if vpn else ""), f"{t['id']}: the web page on the VPN when there is one ({vpn}): {p}")
            check(p["host"] not in (22, 80, 443, 8443), f"{t['id']}: never on SSH, websites or the panel's own ports: {p}")
        check(not any(e["value"].startswith("@") for e in r["env"]), f"{t['id']}: every marker is filled in: {r['env']}")
        check(all(e["value"] == "" for e in r["env"] if e["secret"]), f"{t['id']}: a password is left for the browser to make")
        check(t["docs"].startswith("https://"), f"{t['id']}: its instructions are an https link")

b = apptemplates.resolve(next(t for t in apptemplates.CATALOG if t["id"] == "blender"), none, False, 1001, 1002, "Africa/Accra")
envs = {e["name"]: e["value"] for e in b["env"]}
check(envs == {"PUID": "1001", "PGID": "1002", "TZ": "Africa/Accra"}, f"PUID, PGID and TZ from this server: {envs}")
check(b["shm_mb"] == 1024 and b["volumes"] == [{"source": "/srv/apps/{name}/config", "target": "/config", "read_only": False}], f"blender: {b}")
cs = next(t for t in apptemplates.CATALOG if t["id"] == "code-server")
r = apptemplates.resolve(cs, none, False, 1000, 1000, "Etc/UTC")
check([e for e in r["env"] if e["name"] == "PASSWORD"] == [{"name": "PASSWORD", "value": "", "secret": True}], "the password is made in the browser, never on the server")
check(r["ports"][0]["host"] == 8444 and r["ports"][0]["moved"], f"8443 is the panel's: code-server moves to 8444: {r['ports']}")

# ports in use: listening here, published by a container, on the VPN
taken = {"tcp": {3000, 3001, 3002}, "udp": {22000}}
r = apptemplates.resolve(next(t for t in apptemplates.CATALOG if t["id"] == "blender"), taken, True, 1000, 1000, "Etc/UTC")
check([p["host"] for p in r["ports"]] == [3003, 3004] and all(p["moved"] for p in r["ports"]), f"moved to the next free ports, not the same one twice: {r['ports']}")
r = apptemplates.resolve(next(t for t in apptemplates.CATALOG if t["id"] == "blender"), {"tcp": {3000}, "udp": set()}, True, 1000, 1000, "Etc/UTC")
check([(p["host"], p["moved"]) for p in r["ports"]] == [(3002, True), (3001, False)], f"only the port that is taken moves, and not onto the other one: {r['ports']}")
r = apptemplates.resolve(next(t for t in apptemplates.CATALOG if t["id"] == "syncthing"), taken, False, 1000, 1000, "Etc/UTC")
check([(p["host"], p["proto"]) for p in r["ports"]] == [(8384, "tcp"), (22000, "tcp"), (22001, "udp"), (21027, "udp")], f"tcp and udp counted apart: {r['ports']}")
apptemplates._listening = lambda: {"tcp": {8080}, "udp": set()}
import vpnports
vpnports.info = lambda: {"vpn": True, "address": "10.77.0.130", "ports": [{"port": 3001, "active": True}]}
t = apptemplates.taken_ports([{"ports": "0.0.0.0:3000->3000/tcp, 127.0.0.1:5432->5432/tcp, 0.0.0.0:6881->6881/udp"}, {"ports": ""}])
check(t == {"tcp": {8080, 3000, 5432, 3001}, "udp": {6881}}, f"taken ports: {t}")
real = apptemplates._listening
check(isinstance(apptemplates.free_port(40000, "tcp", none), int), "free_port")

# the time zone and the accounts
check(re.fullmatch(r"[A-Za-z0-9_+/-]+", apptemplates._tz()), "a time zone name")
u, g = apptemplates._ids("root")
check(u >= 1000 or (u, g) == (1000, 1000), f"root is never PUID: {u}")
check(apptemplates._ids("no-such-person-here")[0] >= 1000, "an unknown name: the first ordinary account, or 1000")

# the route: administrators only, the in-use names, the VPN choice
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth, roles
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
check(roles.decide("operator", "GET", "/api/containers/templates") is not None, "operators may not see the templates")
check(roles.decide("admin", "GET", "/api/containers/templates") is None, "administrators may")
class R:
    def __init__(self, o): self.stdout = o
containers.run = lambda *a, timeout=100: R(json.dumps({"installed": True, "running": True, "containers": [
    {"id": "a" * 64, "name": "jf", "image": "lscr.io/linuxserver/jellyfin:10.10", "state": "running", "ports": "0.0.0.0:8096->8096/tcp"}]}))
import containericons
containericons.pick = lambda image, label="": label if label in ("blender", "jellyfin") else None
from app import app
web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert web.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
j = web.get("/api/containers/templates").json()
tp = {t["id"]: t for t in j["templates"]}
check(j["vpn"] is True and j["vpn_address"] == "10.77.0.130" and j["base"] == "/srv/apps", f"the route: {list(j)}")
check(tp["jellyfin"]["in_use"] == ["jf"] and tp["jellyfin"]["ports"][0]["host"] == 8097, f"in use, and its port moved: {tp['jellyfin']}")
check(tp["jellyfin"]["icon"] == "jellyfin" and tp["nginx"]["icon"] is None, "the logo")
check(tp["blender"]["ports"][1]["host"] == 3002, f"3001 is on the VPN for another container: {tp['blender']['ports']}")
check(all(e["value"] == "" for t in j["templates"] for e in t["env"] if e["secret"]) and "@" not in json.dumps([t["env"] for t in j["templates"]]),
      "no password is made or sent by the server")
op = TestClient(app, base_url="https://testserver", client=("203.0.113.8", 4444))
assert op.post("/api/login", json={"username": "op", "password": "Op!pass12345", "code": "123456"}).status_code == 200
check(op.get("/api/containers/templates").status_code == 403, "an operator gets 403")

# the page
html = open("static/containers.html").read(); js = open("static/page/containers.js").read()
check('id="tplbtn"' in html and 'id="tplbox"' in html and 'id="ntpl"' in html, "the button, the picker and the notice")
check('api("/api/containers/templates")' in js and "crypto.getRandomValues" in js, "the page asks the route and makes passwords itself")
check("row.src.value !== row.last" in js, "a folder changed by hand is not renamed")
check("/srv/apps/" in html, "the folders are said")
check("apptemplates" in open("packaging/build.sh").read(), "the module is packaged")

print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
