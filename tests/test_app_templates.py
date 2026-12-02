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
check(b["shm_mb"] == 1024 and [{k: v[k] for k in ("source", "target", "read_only")} for v in b["volumes"]] == [{"source": "/srv/apps/{name}/config", "target": "/config", "read_only": False}], f"blender: {b}")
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
check(all(e["value"] == "" for t in j["templates"] for e in t["env"] if e["secret"]) and not any(e["value"].startswith("@") for t in j["templates"] for e in t["env"]),
      "no password is made or sent by the server")
op = TestClient(app, base_url="https://testserver", client=("203.0.113.8", 4444))
assert op.post("/api/login", json={"username": "op", "password": "Op!pass12345", "code": "123456"}).status_code == 200
check(op.get("/api/containers/templates").status_code == 403, "an operator gets 403")

# 6.85.0: the LinuxServer.io catalog: every image converts into something the route and the helper accept, or says what it needs
import lsiocatalog
lt, info = lsiocatalog.templates()
check(info["source"] == "built in" and info["count"] >= 150, f"the built-in copy: {info}")
usable = [t for t in lt if not t["needs"]]
check(len(usable) >= 150, f"most images can start from the form: {len(usable)}")
for t in lt:
    r = apptemplates.resolve(t, none, False, 1000, 1000, "Etc/UTC")
    name = t["title"][:50]
    spec = {"image": r["image"], "name": name, "ports": [{k: p[k] for k in ("host", "container", "proto", "ip")} for p in r["ports"]],
            "volumes": [{"source": v["source"].replace("{name}", name), "target": v["target"], "read_only": v["read_only"]} for v in r["volumes"]],
            "env": [[e["name"], "x" * 24 if e["secret"] else e["value"]] for e in r["env"]], **({"shm_mb": r["shm_mb"]} if r["shm_mb"] else {})}
    try:
        containers.RunSpec(**spec)
        H["build_run"](dict(spec, by="boss"))
    except (ValidationError, Refused) as e:
        check(bool(t["needs"]), f"lsio {t['title']}: refused but not marked as needing something: {str(e)[:200]}")
    check(r["image"].startswith("lscr.io/linuxserver/") and r["docs"].startswith("https://docs.linuxserver.io/images/docker-"), f"lsio {t['title']}: image and docs")
    check(all(v["source"].startswith("/srv/apps/{name}/") for v in r["volumes"]), f"lsio {t['title']}: folders under /srv/apps/NAME")
    check(all(e["value"] == "" for e in r["env"] if e["secret"]) and not any(e["value"].startswith("@") for e in r["env"]), f"lsio {t['title']}: markers")
lt_by = {t["title"]: t for t in lt}
check("the capability NET_ADMIN" in lt_by["wireguard"]["needs"] and "the host network" in lt_by["plex"]["needs"], "wireguard and plex need what the form does not offer")
check("privileged mode" in lt_by["kasm"]["needs"] and any("docker.sock" in n for n in lt_by["sealskin"]["needs"]), "kasm and the Docker socket")
check(not any(t["title"] in ("deluge-deprecated",) for t in lt), "")
jf = lt_by["jellyfin"]
check([v["source"] for v in jf["volumes"]][:1] == ["config"] and jf["ports"][0]["web"] == "http", f"jellyfin: {jf['volumes']}, {jf['ports']}")
check(any("Optional" in x for x in jf["extras"]), "what is optional is said, not filled in")
check(lt_by["nextcloud"]["ports"][0]["web"] == "https", "443 inside is https")
check(next(v for v in lt_by["audiosilo"]["volumes"] if v["target"] == "/audiobooks").get("read_only") is True, "/audiobooks:ro is read only")
check(lsiocatalog._shm("1gb") == 1024 and lsiocatalog._shm("512m") == 512 and lsiocatalog._shm("lots") is None, "shm sizes")
check(lsiocatalog._port("127.0.0.1:3000") == ("127.0.0.1", 3000, "tcp") and lsiocatalog._port("6881/udp") == ("", 6881, "udp") and lsiocatalog._port("27031-27036") is None, "ports")
check(lsiocatalog.convert({"name": "x", "deprecated": True}) is None and lsiocatalog.convert({"name": "../x"}) is None, "deprecated and odd names left out")
odd = lsiocatalog.convert({"name": "odd", "config": {"env_vars": [{"name": "BAD NAME", "value": "1"}, {"name": "API_KEY", "value": "your-key", "optional": False},
      {"name": "MODE", "value": "fast", "optional": False}], "volumes": [{"path": "/config", "host_path": "/etc", "optional": False}],
      "ports": [{"external": "80", "internal": "80", "desc": "Web UI", "optional": False}]}})
check([(e["name"], e["value"]) for e in odd["env"]] == [("API_KEY", "@secret"), ("MODE", "fast")] and odd["needs"] == ["/etc of this machine"], f"odd values: {odd}")

# the route: the panel's own template once, the catalog after it
j = web.get("/api/containers/templates").json()
ids_ = [t["id"] for t in j["templates"]]
check(len(ids_) == len(set(ids_)) and "blender" in ids_ and "lsio-blender" not in ids_ and "lsio-jellyfin" not in ids_ and "lsio-wireguard" in ids_, "duplicates of the panel's own are left out")
check(j["lsio"]["count"] == sum(1 for t in j["templates"] if t["source"] == "linuxserver.io") and j["lsio"]["source"] == "built in", f"the catalog line: {j['lsio']}")
check(next(t for t in j["templates"] if t["id"] == "lsio-plex")["needs"] == ["the host network"], "needs reach the page")

# Update the list: the newest list is kept and used; a bad one changes nothing
import urllib.request, io as _io
small = {"last_updated": "2027-01-01 00:00:00+00:00", "data": {"repositories": {"linuxserver": [
    {"name": f"app{n}", "description": "An app", "category": "Tools", "deprecated": False, "stable": True, "tags": [{"tag": "latest", "desc": "x"}],
     "changelog": [{"date": "x", "desc": "big"}], "config": {"ports": [{"external": str(9000 + n), "internal": "80", "desc": "Web UI", "optional": False}]}} for n in range(25)]}}}
class Resp(_io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False
answer = {"body": json.dumps(small).encode()}
urllib.request.urlopen = lambda req, timeout=0, context=None: Resp(answer["body"]) if req.full_url == lsiocatalog.URL and context else None
r = web.post("/api/containers/templates/refresh")
check(r.status_code == 200 and r.json()["count"] == 25, f"refresh: {r.text}")
saved = json.loads(lsiocatalog.LOCAL.read_text())
check("changelog" not in json.dumps(saved) and saved["last_updated"].startswith("2027"), "only the fields used are kept")
j = web.get("/api/containers/templates").json()
check(j["lsio"]["source"] == "downloaded" and j["lsio"]["count"] == 25 and any(t["id"] == "lsio-app3" for t in j["templates"]), f"the downloaded list is used: {j['lsio']}")
for bad, why in ((b"<html>", "unexpected"), (json.dumps({"data": {"repositories": {"linuxserver": []}}}).encode(), "only 0"), (b"x" * (lsiocatalog.MAX_BYTES + 5), "larger")):
    answer["body"] = bad
    r = web.post("/api/containers/templates/refresh")
    check(r.status_code == 502 and why in r.text, f"a bad list is refused ({why}): {r.status_code} {r.text[:120]}")
check(json.loads(lsiocatalog.LOCAL.read_text())["last_updated"].startswith("2027"), "and the list in use is kept")
def down(req, timeout=0, context=None):
    raise OSError("Network is unreachable")
urllib.request.urlopen = down
r = web.post("/api/containers/templates/refresh")
check(r.status_code == 502 and "could not be reached" in r.text, "no internet: said plainly")
check(op.post("/api/containers/templates/refresh").status_code == 403, "operators may not update the list")
check(any("lsio_catalog_refresh" in open(p, errors="replace").read() for p in __import__("glob").glob(d + "/**", recursive=True) if os.path.isfile(p)), "audited")
lsiocatalog.LOCAL.unlink()

# the page
html = open("static/containers.html").read(); js = open("static/page/containers.js").read()
check('id="tplbtn"' in html and 'id="tplbox"' in html and 'id="ntpl"' in html, "the button, the picker and the notice")
check('api("/api/containers/templates")' in js and "crypto.getRandomValues" in js, "the page asks the route and makes passwords itself")
check("row.src.value !== row.last" in js, "a folder changed by hand is not renamed")
check("/srv/apps/" in html, "the folders are said")
check("apptemplates" in open("packaging/build.sh").read() and "lsiocatalog" in open("packaging/build.sh").read(), "the modules are packaged")
check('id="tplcat"' in html and 'id="tplsrc"' in html and "/api/containers/templates/refresh" in js and "cannotUse(t)" in js, "6.85.0: kinds, the catalog line, Update the list, and apps that need Compose")

print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
