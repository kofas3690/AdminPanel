"""Docker disk cleanup (6.97.0): the helper's preview (what could go, with sizes, from docker system df -v), its clean
(only what was chosen and still could go, one by one, never forced; volumes kept unless named; all unused build cache),
the routes (administrators only, "delete" typed for volumes, one at a time, audited), the page and the packaging.
Docker is stood in for, with the answers a real Docker Engine 29.9 gave."""
import io, json, os, sys, tempfile, contextlib, types, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
class Refused(Exception):
    def __init__(self, msg, code): super().__init__(msg); self.code = code
def load(path):
    H = {"__name__": "helper"}
    src = open(path).read()
    exec(compile(src.rstrip()[: -len("main()")], path, "exec"), H)
    H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg, code))
    H["sys"] = types.SimpleNamespace(stdin=io.StringIO(""), exit=lambda c=0: (_ for _ in ()).throw(SystemExit(c)), argv=[], stderr=sys.stderr)
    return H
H = load("packaging/live/sbin/adminpanel-dockerclean")
check(H["size"]("9.56MB") == 9560000 and H["size"]("4.1kB") == 4100 and H["size"]("0B") == 0 and H["size"]("1.5GiB") == 1610612736 and H["size"]("x") == 0 and H["size"](None) == 0, "sizes")
check(H["labels"]("a=1,com.docker.compose.project=blog") == {"a": "1", "com.docker.compose.project": "blog"} and H["labels"]("") == {}, "labels")
C1, C2, C3 = "1" * 64, "2" * 64, "3" * 64
IM1, IM2 = "sha256:" + "a" * 64, "sha256:" + "b" * 64
DF = {"Containers": [
        {"ID": C1, "Names": "oldjob", "Image": "tiny:1", "State": "exited", "Status": "Exited (0) 2 days ago", "Size": "4.1kB", "Labels": "", "CreatedAt": "2026-12-01 08:00:00 +0000 GMT"},
        {"ID": C2, "Names": "blog-db-1", "Image": "mariadb:11", "State": "exited", "Status": "Exited (0)", "Size": "1MB", "Labels": "com.docker.compose.project=blog,x=y"},
        {"ID": C3, "Names": "web", "Image": "nginx", "State": "running", "Status": "Up 3 hours", "Size": "2MB", "Labels": ""}],
      "Images": [{"ID": IM1, "Repository": "nightly", "Tag": "2026-11", "Containers": "0", "Size": "60MB", "UniqueSize": "56MB", "CreatedAt": "2026-11-30"},
                 {"ID": IM2, "Repository": "<none>", "Tag": "<none>", "Containers": "0", "Size": "3MB", "UniqueSize": "3MB"},
                 {"ID": "sha256:" + "c" * 64, "Repository": "nginx", "Tag": "latest", "Containers": "1", "Size": "190MB", "UniqueSize": "190MB"}],
      "Volumes": [{"Name": "media_cache", "Links": "0", "Size": "25MB", "Labels": ""}, {"Name": "blog_db", "Links": "0", "Size": "300MB", "Labels": "com.docker.compose.project=blog"},
                  {"Name": "d" * 64, "Links": "0", "Size": "1kB", "Labels": ""}, {"Name": "web_data", "Links": "1", "Size": "9GB", "Labels": ""}],
      "BuildCache": [{"InUse": "false", "Size": "60MB"}, {"InUse": "true", "Size": "5MB"}, {"InUse": "false", "Size": "9.57MB"}]}
calls, fail = [], {}
def fake(*a, timeout=120):
    calls.append(a)
    ok = lambda out="": types.SimpleNamespace(returncode=0, stdout=out, stderr="")
    if a[:2] == ("system", "df"): return ok(json.dumps(DF))
    if a[0] == "info": return ok("/var/lib/docker\n")
    if a[:2] == ("builder", "prune"): return ok("ID  RECLAIMABLE  SIZE\nTotal:\t69.57MB\n")
    key = a[-1]
    if key in fail: return types.SimpleNamespace(returncode=1, stdout="", stderr="Error response from daemon: " + fail[key])
    return ok(key)
H["docker"] = fake
H["os"] = types.SimpleNamespace(path=types.SimpleNamespace(exists=lambda p: True))
H["shutil"] = types.SimpleNamespace(disk_usage=lambda p: types.SimpleNamespace(free=30 * 10 ** 9))
p = H["collect"]()
check([c["name"] for c in p["containers"]] == ["oldjob"] and p["kept"] == {"compose_containers": 1, "running": 1}, f"containers {p['containers']} {p['kept']}")
check([(i["name"], i["size"]) for i in p["images"]] == [("nightly:2026-11", 56000000), ("", 3000000)], f"images: unique size, no name {p['images']}")
check([v["name"] for v in p["volumes"]] == ["blog_db", "media_cache", "d" * 64] and p["volumes"][0]["project"] == "blog" and p["volumes"][2]["anonymous"], f"volumes {p['volumes']}")
check(p["build_cache"] == {"size": 69570000, "entries": 2} and p["totals"]["volumes"] == 325001000 and p["free"] == 30 * 10 ** 9, f"cache and totals {p['build_cache']} {p['totals']}")
def clean(req):
    H["sys"].stdin = io.StringIO(json.dumps(req)); out = io.StringIO(); code = 0
    try:
        with contextlib.redirect_stdout(out): H["cmd_clean"]()
    except SystemExit as e: code = e.code
    except Refused as e: return e.code, str(e), None
    lines = out.getvalue().splitlines()
    res = json.loads(lines[-1][7:]) if lines and lines[-1].startswith("RESULT ") else None
    return code, lines, res
calls.clear()
code, lines, res = clean({"containers": [C1, C3, C2], "images": [IM1], "volumes": ["media_cache", "web_data"], "build_cache": True})
done = [c for c in calls if c[0] in ("rm", "image", "volume", "builder")]
check(done == [("rm", C1), ("image", "rm", IM1), ("volume", "rm", "media_cache"), ("builder", "prune", "-a", "-f")], f"only what could go, never forced: {done}")
check(code == 0 and res["freed"] == 4100 + 56000000 + 25000000 + 69570000 and len(res["skipped"]) == 3, f"result {code} {res}")
check(any("Skipped the container" in l and "in use now" in l for l in lines) and any(l == "Removed the volume media_cache." for l in lines), f"lines {lines}")
fail[IM1] = "conflict: unable to delete (image is being used by a stopped container)"
code, lines, res = clean({"images": [IM1]})
check(code == 4 and res["failed"][0]["why"].startswith("Error response") and res["freed"] == 0, f"Docker's refusal: {code} {res}")
fail.clear()
check(clean({"containers": [IM1[:5]]})[0] == 2, "not an id")
check(clean({"volumes": ["../etc"]})[0] == 2, "not a volume")
check(clean({"evil": 1})[0] == 2 and clean({})[0] == 3, "unknown keys, nothing chosen")
code, lines, res = clean({"containers": [C1[:12]]})
check(code == 0 and res["removed"][0]["name"] == "oldjob", "a short id")

# the routes
import dockerclean as DC, roles, containers as CT
logs = []
DC.audit = lambda *a, **k: logs.append((a[2], k))
class FakeP:
    def __init__(self, args, **k):
        self.stdin = io.StringIO(); self._args = args
        res = {"removed": [{"kind": "container", "id": C1, "name": "oldjob", "size": 4100}, {"kind": "volume", "id": "media_cache", "name": "media_cache", "size": 25000000}],
               "skipped": [], "failed": [], "freed": 25004100, "free_before": 1, "free_after": 2}
        self.stdout = iter(["Removed the container oldjob.\n", "Removed the volume media_cache.\n", "RESULT " + json.dumps(res) + "\n"])
    def wait(self, timeout=None): return 0
DC.subprocess = types.SimpleNamespace(Popen=FakeP, run=lambda *a, **k: types.SimpleNamespace(returncode=0, stdout=json.dumps(p), stderr=""), PIPE=-1, STDOUT=-2, DEVNULL=-3, TimeoutExpired=Exception)
from fastapi import FastAPI
from fastapi.testclient import TestClient
from auth import current_user
app = FastAPI(); app.include_router(DC.router); app.include_router(CT.router); app.dependency_overrides[current_user] = lambda: "boss"
c = TestClient(app)
g = c.get("/api/docker/cleanup").json()
check(g["containers"][0]["name"] == "oldjob" and g["running"] is False, "preview route")
check(c.post("/api/docker/cleanup/run", json={}).status_code == 400, "nothing chosen")
check(c.post("/api/docker/cleanup/run", json={"volumes": ["media_cache"]}).status_code == 400, "volumes need delete typed")
check(c.post("/api/docker/cleanup/run", json={"containers": ["; rm -rf /"]}).status_code == 400, "not an id")
DC._running["on"] = True
check(c.post("/api/docker/cleanup/run", json={"build_cache": True}).status_code == 409, "one at a time"); DC._running["on"] = False
r = c.post("/api/docker/cleanup/run", json={"containers": [C1], "volumes": ["media_cache"], "confirm": " Delete "})
check(r.status_code == 200, r.text); jid = r.json()["job"]
for _ in range(50):
    j = c.get("/api/containers/jobs/" + jid).json()
    if j["status"] != "running": break
    time.sleep(0.05)
check(j["status"] == "done" and j["result"]["freed"] == 25004100 and j["lines"][-1] == "Removed the volume media_cache.", f"job {j}")
check(logs and logs[-1][0] == "docker_cleanup" and logs[-1][1]["removed"]["volume"] == 1 and logs[-1][1]["volumes"] == ["media_cache"] and DC._running["on"] is False, f"audit {logs}")
for role in ("operator", "viewer"):
    check(roles.decide(role, "GET", "/api/docker/cleanup") is not None and roles.decide(role, "POST", "/api/docker/cleanup/run") is not None, role + " refused")
check(roles.decide("admin", "POST", "/api/docker/cleanup/run", phone=True) is not None and roles.decide("admin", "POST", "/api/docker/cleanup/run") is None, "administrators, not phones")
# the page and the packaging
check("adminpanel-dockerclean clean" in open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-dockerclean").read(), "sudo rule")
import re as _re
check("dockerclean" in _re.search(r"HELPERS=\(([^)]*)\)", open("packaging/build.sh").read()).group(1).split() and "adminpanel-dockerclean" in open("packaging/debian/postrm").read()
      and 'adminpanel-dockerclean check' in open("packaging/files/usr/sbin/adminpanel-selfcheck").read(), "packaged, removed, self-checked")
import glob
tabs = [f for f in glob.glob("static/*.html") if 'href="/dnetworks.html"' in open(f).read()]
check(tabs and all('href="/dockerclean.html"' in open(f).read() for f in tabs), "the tab on every Docker page")
js = open("static/page/dockerclean.js").read()
check("ticked.volumes = new Set();" in js and '"/api/docker/cleanup/run"' in js, "volumes never ticked for you")
print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
