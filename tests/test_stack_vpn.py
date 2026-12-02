"""VPN ports for stacks (6.87.0): x-adminpanel: vpn: [PORT] in a stack's file (checked by the stacks helper: each port
published on 127.0.0.1 over TCP; kept in meta.json and listed); after a deploy or an update that worked, the panel puts
those ports on the Quick VPN, takes off the ones the stack no longer asks for, says so when Quick VPN is not set up, and
takes them off when the stack is deleted; templates write the setting; the pages show it."""
import io, json, os, sys, tempfile, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

import yaml
# --- the helper
src = open("packaging/live/sbin/adminpanel-stacks").read()
S = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-stacks", "exec"), S)
def cfg(*ports):
    return {"services": {"app": {"ports": [{"host_ip": ip, "published": str(n), "target": 80, "protocol": pr} for ip, n, pr in ports]}}}
local = cfg(("127.0.0.1", 3001, "tcp"), ("", 8080, "tcp"), ("127.0.0.1", 5000, "udp"))
W = S["vpn_wish"]
check(W({"services": {}}, local) == ([], []), "no wish: nothing")
check(W({"x-adminpanel": {"vpn": [3001, 3001]}}, local) == ([3001], []), "a port on 127.0.0.1")
for doc, why in (({"x-adminpanel": {"vpn": [8080]}}, "this machine only"), ({"x-adminpanel": {"vpn": [5000]}}, "this machine only"),
                 ({"x-adminpanel": {"vpn": [70000]}}, "list of up to 20"), ({"x-adminpanel": {"vpn": "3001"}}, "list of up to 20"),
                 ({"x-adminpanel": {"vpn": [True]}}, "list of up to 20"), ({"x-adminpanel": {"vpn": list(range(1, 30))}}, "list of up to 20"),
                 ({"x-adminpanel": {"vpn": [3001], "root": True}}, "only vpn"), ({"x-adminpanel": "yes"}, "only vpn")):
    ports, probs = W(doc, local)
    check(probs and why in probs[0], f"refused ({why}): {doc} -> {probs}")
check(S["check_raw"]({"x-adminpanel": {"vpn": [3001]}, "services": {"app": {"image": "nginx"}}}) == [], "x- at the top is allowed as written")

# check_text and save, with Docker's reading of the file stood in for
base = tempfile.mkdtemp()
S["BASE"] = base
TEXT = 'x-adminpanel:\n  vpn: [3001]\nservices:\n  app:\n    image: nginx:1.27\n    ports:\n      - "127.0.0.1:3001:80"\n'
def fake_docker(*a, timeout=60, stdin=None):
    if a[:2] == ("compose", "ls"):
        return types.SimpleNamespace(returncode=0, stdout="[]", stderr="")
    if a[0] == "compose" and "config" in a:
        return types.SimpleNamespace(returncode=0, stdout=json.dumps({"services": {"app": {"image": "nginx:1.27", "ports": [
            {"host_ip": "127.0.0.1", "published": "3001", "target": 80, "protocol": "tcp", "mode": "ingress"}]}}}), stderr="")
    return types.SimpleNamespace(returncode=0, stdout="", stderr="")
S["docker"] = fake_docker
probs, c = S["check_text"]("web", TEXT)
check(probs == [] and c["_vpn"] == [3001], f"check_text: {probs} {c and c.get('_vpn')}")
S["read_stdin"] = lambda: TEXT
buf = io.StringIO()
import contextlib
with contextlib.redirect_stdout(buf):
    S["cmd_save"]("web", "boss")
check(json.load(open(os.path.join(base, "web", "meta.json")))["vpn"] == [3001], "kept with the stack")
S["containers_by_project"] = lambda names: {}
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    S["cmd_list"]()
check(json.loads(buf.getvalue())["stacks"][0]["vpn"] == [3001], f"listed: {buf.getvalue()[:200]}")
json.dump({"vpn": [3001, "x", True, 99999]}, open(os.path.join(base, "web", "meta.json"), "w"))
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    S["cmd_list"]()
check(json.loads(buf.getvalue())["stacks"][0]["vpn"] == [3001], "odd values in meta.json are left out")
S["read_stdin"] = lambda: TEXT.replace("127.0.0.1:3001:80", "3001:80")
def fake_docker2(*a, timeout=60, stdin=None):
    r = fake_docker(*a, timeout=timeout, stdin=stdin)
    return types.SimpleNamespace(returncode=0, stdout=r.stdout.replace('"127.0.0.1"', '""'), stderr="") if "config" in a else r
S["docker"] = fake_docker2
try:
    with contextlib.redirect_stderr(io.StringIO()):
        S["cmd_save"]("web", "boss")
    check(False, "a VPN port on all addresses is refused at save")
except SystemExit as e:
    check(e.code == 3, "refused with the checks' code")

# --- the panel: after a deploy
import compose, containers, vpnports
state = {"vpn": True, "ports": [], "calls": [], "fail": set()}
vpnports.info = lambda: {"vpn": state["vpn"], "address": "10.77.0.130", "ports": [{"port": p, "active": True} for p in state["ports"]]}
def add(p, user, ip):
    state["calls"].append(("add", p))
    if p in state["fail"]:
        from fastapi import HTTPException
        raise HTTPException(400, "Port 22 is kept for this server")
    state["ports"].append(p); return {}
def remove(p, user, ip):
    state["calls"].append(("remove", p)); state["ports"].remove(p); return {}
vpnports.add, vpnports.remove = add, remove
listed = {"vpn": [3001]}
compose.stacks_run = lambda *a, text=None, timeout=120: types.SimpleNamespace(stdout=json.dumps({"stacks": [{"name": "web", **listed}]}), returncode=0)
def job():
    return containers._new_job("stack", "Deploy stack web", "boss")

state["vpn"] = False
j = job(); compose.vpn_after(j, "web", "1.2.3.4")
check(state["calls"] == [] and any("Quick VPN is not set up" in l for l in j["lines"]) and compose.stack_vpn.get("web") is None, f"no VPN: said, nothing done: {j['lines']}")
state["vpn"] = True
j = job(); compose.vpn_after(j, "web", "1.2.3.4")
check(state["calls"] == [("add", 3001)] and compose.stack_vpn.get("web") == [3001] and any("10.77.0.130:3001" in l for l in j["lines"]), f"put on the VPN: {j['lines']}")
j = job(); compose.vpn_after(j, "web", "1.2.3.4")
check(state["calls"] == [("add", 3001)] and any("is on the VPN" in l for l in j["lines"]), "deployed again: nothing twice")
listed["vpn"] = [3002]; state["fail"] = {3002}
j = job(); compose.vpn_after(j, "web", "1.2.3.4")
check(("remove", 3001) in state["calls"] and compose.stack_vpn.get("web") is None and any("could not be put on the VPN" in l for l in j["lines"]),
      f"a port no longer asked for goes; one that fails is said: {j['lines']}")
state["fail"] = set(); listed["vpn"] = [3002]
j = job(); compose.vpn_after(j, "web", "1.2.3.4")
check(compose.stack_vpn.get("web") == [3002], "added")
state["ports"].append(4000)                      # someone else's port on the VPN is never touched
listed["vpn"] = []
compose.stacks_run = lambda *a, text=None, timeout=120: types.SimpleNamespace(stdout=json.dumps({"stacks": [{"name": "web", **listed}]}) if a[0] == "list" else "", returncode=0)
j = job(); compose.vpn_after(j, "web", "1.2.3.4")
check(state["ports"] == [4000] and compose.stack_vpn.get("web") is None, f"only its own ports go: {state['ports']}")

# the deploy job calls it only when the deploy worked; delete takes its ports off
compose.stack_vpn["web"] = [3005]; state["ports"].append(3005)
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
auth.save_users({"boss": {"hash": PasswordHasher().hash("Boss!pass123"), "totp": "x"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert web.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
r = web.post("/api/compose/stacks/delete", json={"name": "web"})
check(r.status_code == 200 and r.json()["vpn_removed"] == [3005] and state["ports"] == [4000] and compose.stack_vpn.get("web") is None, f"delete: {r.text}")
code = open("compose.py").read()
check(code.count("if rc == 0:\n        vpn_after(j, name, ip)") == 2, "deploy and update both, only when they worked")

# templates write it, and the helper accepts what they write
import apptemplates as A
text, vp = A.build_stack(A.CATALOG[0], "blender", {"tcp": set(), "udp": set()}, True, "10.77.0.130", 1000, 1000, "Etc/UTC")
doc = yaml.safe_load(text)
check(doc["x-adminpanel"] == {"vpn": [3000, 3001]} and vp == [3000, 3001] and "goes on the Quick VPN when the stack is deployed" in text, f"template: {doc.get('x-adminpanel')}")
cfgd = {"services": {n: {"ports": [{"host_ip": p.split(":")[0] if p.count(":") == 2 else "", "published": p.split(":")[-2], "target": 1, "protocol": "tcp"} for p in s["ports"]]}
                     for n, s in doc["services"].items()}}
check(S["vpn_wish"](doc, cfgd) == ([3000, 3001], []) and S["check_raw"](doc) == [], "the helper accepts it")
text, vp = A.build_stack(A.CATALOG[0], "blender", {"tcp": set(), "udp": set()}, False, "", 1000, 1000, "Etc/UTC")
check("x-adminpanel" not in yaml.safe_load(text) and vp == [], "no VPN: no setting")

# the pages
sj, ch = open("static/page/stacks.js").read(), open("static/compose.html").read()
check("on the VPN: port" in sj and "On the Quick VPN after deploying" in sj and "goes on the Quick VPN when it is deployed" in sj, "the Stacks page shows it")
check("x-adminpanel: {vpn: [3001]}" in ch, "the Compose page explains it")

print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
