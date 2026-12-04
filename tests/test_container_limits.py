"""Container limits (6.96.0): the Docker helper's `limits` (memory with its swap, CPUs, restart policy, in place with
docker update), what it refuses (a Compose container, a limit below what it uses, --rm and a restart policy, out of
range), Recreate keeping the values, the route (administrators only, audited), the sudo rule and the Settings tab."""
import io, json, os, sys, tempfile, contextlib, types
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
def run(H, f, *a):
    b = io.StringIO()
    try:
        with contextlib.redirect_stdout(b):
            H[f](*a)
        return b.getvalue().strip()
    except Refused as e:
        return "REFUSED " + str(e)

H = load("packaging/live/sbin/adminpanel-docker")
CID = "a" * 64
state = {"Memory": 0, "MemorySwap": 0, "NanoCpus": 0, "RestartPolicy": {"Name": "no", "MaximumRetryCount": 0}, "AutoRemove": False}
box = {"labels": {}, "running": True, "usage": "300MiB / 7.8GiB", "fail": ""}
calls = []
def fake(*a, timeout=30):
    calls.append(a)
    ok = lambda out="": types.SimpleNamespace(returncode=0, stdout=out, stderr="")
    if a[:3] == ("ps", "-a", "-q"):
        return ok(CID + "\n")
    if a[0] == "inspect":
        return ok(json.dumps([{"Config": {"Labels": box["labels"]}, "HostConfig": state, "State": {"Running": box["running"]}}]))
    if a[0] == "stats":
        return ok(box["usage"] + "\n")
    if a[0] == "update":
        if box["fail"]:
            return types.SimpleNamespace(returncode=1, stdout="", stderr="Error response from daemon: " + box["fail"])
        args = list(a[1:-1])
        while args:
            k, v = args.pop(0), args.pop(0)
            if k == "--memory": state["Memory"] = int(v[:-1]) * 1048576
            if k == "--memory-swap": state["MemorySwap"] = int(v[:-1]) * 1048576
            if k == "--cpus": state["NanoCpus"] = int(float(v) * 1e9)
            if k == "--restart":
                n, _, m = v.partition(":"); state["RestartPolicy"] = {"Name": n, "MaximumRetryCount": int(m or 0)}
        return ok(CID)
    raise AssertionError(a)
H["docker"] = fake
H["host_memory"] = lambda: 8 * 1024 ** 3
H["os"] = types.SimpleNamespace(cpu_count=lambda: 4)

out = run(H, "cmd_limits", CID, "512", "1.5", "on-failure:5")
check(json.loads(out) == {"memory_limit": 536870912, "cpus": 1.5, "restart_policy": "on-failure", "restart_max": 5}, f"set all: {out}")
up = [c for c in calls if c[0] == "update"][-1]
check(up == ("update", "--memory", "512m", "--memory-swap", "1024m", "--cpus", "1.5", "--restart", "on-failure:5", CID), f"update args {up}")
calls.clear()
check(json.loads(run(H, "cmd_limits", CID, "-", "-", "unless-stopped"))["restart_policy"] == "unless-stopped", "restart alone")
check([c for c in calls if c[0] == "update"][-1] == ("update", "--restart", "unless-stopped", CID), "only what was asked")
check(state["Memory"] == 536870912 and state["NanoCpus"] == 1500000000, "the rest kept")
# what is refused
for args, words in [(("5", "-", "-"), "6 MB to 8192 MB"), (("9000", "-", "-"), "6 MB to 8192 MB"), (("1e3", "-", "-"), "whole number"),
                    (("-", "5", "-"), "0.01 to 4"), (("-", "0.001", "-"), "a number such as"), (("-", "0", "-"), "0.01 to 4"),
                    (("-", "-", "sometimes"), "Restart is no"), (("-", "-", "on-failure:0"), "Restart is no"), (("-", "-", "-"), "Nothing to change"),
                    (("300", "-", "-"), "uses 300 MB now"), (("320", "-", "-"), "uses 300 MB now")]:
    out = run(H, "cmd_limits", CID, *args)
    check(out.startswith("REFUSED") and words in out, f"{args}: {out}")
check(not run(H, "cmd_limits", CID, "340", "-", "-").startswith("REFUSED"), "just above what it uses")
box["running"] = False
check(not run(H, "cmd_limits", CID, "64", "-", "-").startswith("REFUSED"), "a stopped one can go lower")
box["running"] = True
box["usage"] = "garbage"
check(not run(H, "cmd_limits", CID, "128", "-", "-").startswith("REFUSED"), "usage not known: Docker decides")
box["usage"] = "1.2GiB / 2GiB"
check("uses 1229 MB now" in run(H, "cmd_limits", CID, "1024", "-", "-"), "GiB read")
box["labels"] = {"com.docker.compose.project": "blog"}
check("Compose project blog" in run(H, "cmd_limits", CID, "2048", "-", "-"), "a Compose container")
box["labels"] = {}; state["AutoRemove"] = True
check("--rm" in run(H, "cmd_limits", CID, "-", "-", "always"), "--rm and a restart policy")
check(not run(H, "cmd_limits", CID, "2048", "-", "-").startswith("REFUSED"), "--rm: limits still fine")
state["AutoRemove"] = False
box["fail"] = "Minimum memory limit should be larger than memory reservation limit"
check(run(H, "cmd_limits", CID, "2048", "-", "-") == "REFUSED Error response from daemon: Minimum memory limit should be larger than memory reservation limit", "Docker's own words")
box["fail"] = ""
check(run(H, "cmd_limits", "x" * 64, "64", "-", "-").startswith("REFUSED"), "unknown id")
# Recreate keeps them: the swap the helper sets is the one Recreate accepts
spec, labels, probs = H["spec_from"]({"Config": {"Image": "x", "Labels": {}}, "HostConfig": dict(state, RestartPolicy={"Name": "on-failure", "MaximumRetryCount": 5})}, {"Config": {}})
check(not probs and spec.get("memory_mb") == 2048 and spec.get("cpus") == 1.5, f"Recreate carries them over: {spec} {probs}")

# the route
import containers as CT, roles
logs = []
CT.audit = lambda *a, **k: logs.append((a[2], k))
CT.listing = lambda user=None: {"containers": [{"id": CID, "name": "jellyfin"}]}
seen = []
def frun(*a, timeout=100):
    seen.append(a)
    if a[2] == "9999":
        raise CT.HTTPException(400, "The memory limit is 6 MB to 8192 MB")
    return types.SimpleNamespace(stdout=json.dumps({"memory_limit": 1073741824, "cpus": 2, "restart_policy": "on-failure", "restart_max": 3}))
CT.run = frun
from fastapi import FastAPI
from fastapi.testclient import TestClient
from auth import current_user
app = FastAPI(); app.include_router(CT.router); app.dependency_overrides[current_user] = lambda: "boss"
c = TestClient(app)
r = c.post("/api/containers/limits", json={"id": CID, "memory_mb": 1024, "cpus": 2, "restart": "on-failure", "restart_max": 3})
check(r.status_code == 200 and r.json()["cpus"] == 2 and seen[-1] == ("limits", CID, "1024", "2", "on-failure:3"), f"route {r.text} {seen}")
check(logs[-1] == ("container_limits", {"target": "jellyfin", "ok": True, "memory_mb": 1024, "cpus": 2.0, "restart": "on-failure:3"}), f"audit {logs[-1]}")
c.post("/api/containers/limits", json={"id": CID, "restart": "always", "restart_max": 4})
check(seen[-1] == ("limits", CID, "-", "-", "always"), f"retries only with on-failure: {seen[-1]}")
c.post("/api/containers/limits", json={"id": CID, "cpus": 0.333})
check(seen[-1][3] == "0.33", "CPUs to two places")
r = c.post("/api/containers/limits", json={"id": CID, "memory_mb": 9999})
check(r.status_code == 400 and logs[-1][1]["ok"] is False and "6 MB" in logs[-1][1]["error"], "a refusal is audited")
for bad in ({"id": CID, "memory_mb": 5}, {"id": CID, "cpus": 0}, {"id": CID, "restart": "sometimes"}, {"id": CID, "restart_max": 1000}, {"id": "../x", "cpus": 1}):
    check(c.post("/api/containers/limits", json=bad).status_code == 422, f"refused {bad}")
check(c.post("/api/containers/limits", json={"id": "b" * 64, "cpus": 1}).status_code == 404, "unknown container")
for role in ("operator", "viewer"):
    check(roles.decide(role, "POST", "/api/containers/limits") is not None, role + " refused")
check(roles.decide("admin", "POST", "/api/containers/limits", phone=True) is not None, "never from a phone")
check(roles.decide("admin", "POST", "/api/containers/limits") is None, "administrators")
check("/usr/local/sbin/adminpanel-docker limits *" in open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-docker").read(), "sudo rule")
js = open("static/page/container.js").read()
check("function limitsBox()" in js and '"/api/containers/limits"' in js and "not removed" in js, "the Settings tab")
print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
