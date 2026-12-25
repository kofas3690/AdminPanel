"""7.9.102: Docker Hub as a source in the app store (Containers page, Find an app). Docker Hub's answers are replaced by
canned ones, so nothing is downloaded. Checks: only administrators search; names and tags are checked; official images get
docker.io/library/...; each tag says whether this server's processor can run it; answers are kept; Docker Hub's errors
become plain words; and the page has the store with its four sources."""
import json, os, sys, tempfile, urllib.error, io
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "viv": {"hash": ph.hash("Viv!pass1234"), "totp": "x", "role": "viewer"},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": "x", "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
import dockerhub, containericons
containericons.pick = lambda image, label="": "nginx" if "nginx" in image else None
SEARCH = {"count": 3, "next": "https://hub.docker.com/v2/search/repositories/?page=2", "results": [
    {"repo_name": "bitnami/nginx", "short_description": "Bitnami nginx", "star_count": 196, "pull_count": 10**9, "is_official": False},
    {"repo_name": "nginx", "short_description": "Official build of Nginx.", "star_count": 20981, "pull_count": 12 * 10**9, "is_official": True},
    {"repo_name": "Bad Name!", "short_description": "x"},
    {"repo_name": "evil/x\x1b[31m", "short_description": "y"},
    {"repo_name": "someone/app", "short_description": "line\nbreak\x07", "star_count": -5, "pull_count": "lots"}]}
TAGS = {"next": None, "results": [
    {"name": "latest", "full_size": 72_000_000, "last_updated": "2026-12-18T10:00:00Z", "images": [{"architecture": "amd64", "os": "linux"}, {"architecture": "arm64", "os": "linux", "variant": "v8"}, {"architecture": "amd64", "os": "windows"}]},
    {"name": "arm-only", "full_size": 1, "images": [{"architecture": "arm64", "os": "linux"}]},
    {"name": "no-archs", "full_size": 1, "images": []},
    {"name": "../../etc", "images": []}, {"name": "-bad", "images": []}]}
BROWSE = {"results": [
    {"name": "redis", "namespace": "library", "description": "Redis", "star_count": 13000, "pull_count": 5 * 10**9, "last_updated": "2026-12-20T00:00:00Z",
     "categories": [{"name": "Databases & storage", "slug": "databases"}]},
    {"name": "nginx", "namespace": "library", "description": "Nginx", "star_count": 21000, "pull_count": 12 * 10**9, "last_updated": "2026-12-23T00:00:00Z",
     "categories": [{"name": "Web servers"}, {"name": "Networking"}, "junk"]},
    {"name": "Bad!", "namespace": "library"}]}
GRAFANA = {"results": [
    {"name": "grafana", "namespace": "grafana", "description": "Dashboards", "star_count": 3200, "pull_count": 3 * 10**9, "categories": [{"name": "Monitoring & observability"}]},
    {"name": "secret", "namespace": "grafana", "is_private": True, "pull_count": 99 * 10**9},
    {"name": "old", "namespace": "grafana", "status_description": "inactive", "pull_count": 99 * 10**9},
    {"name": "never", "namespace": "grafana", "pull_count": 0}]}
calls = []
class Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False
def fake_urlopen(req, timeout=None, context=None):
    calls.append(req.full_url)
    if "/tags" in req.full_url and "nosuch" in req.full_url:
        raise urllib.error.HTTPError(req.full_url, 404, "nf", {}, None)
    if "busy" in req.full_url:
        raise urllib.error.HTTPError(req.full_url, 429, "slow", {}, None)
    if "offline" in req.full_url:
        raise urllib.error.URLError("Name or service not known")
    if "/namespaces/library/repositories" in req.full_url:
        return Resp(json.dumps(BROWSE).encode())
    if "/namespaces/grafana/repositories" in req.full_url:
        return Resp(json.dumps(GRAFANA).encode())
    if "/namespaces/jc21/" in req.full_url:
        raise urllib.error.URLError("down")
    if "/namespaces/" in req.full_url:
        return Resp(json.dumps({"results": []}).encode())
    return Resp(json.dumps(SEARCH if "/search/" in req.full_url else TAGS).encode())
dockerhub.urllib.request.urlopen = fake_urlopen
dockerhub.here_arch = lambda: "amd64"
from app import app

def login(u, p):
    c = TestClient(app, base_url="https://testserver")
    check(c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200, f"{u} signed in")
    return c
boss, viv, ops = login("boss", "Boss!pass123"), login("viv", "Viv!pass1234"), login("ops", "Ops!pass1234")

for who, c in (("viewer", viv), ("operator", ops)):
    r = c.get("/api/containers/hub/search?q=nginx")
    check(r.status_code == 403, f"a {who} cannot search Docker Hub: {r.status_code}")
    r = c.get("/api/containers/hub/tags?repo=nginx")
    check(r.status_code == 403, f"a {who} cannot list tags: {r.status_code}")
check(calls == [], "nothing was asked of Docker Hub for them")

r = boss.get("/api/containers/hub/search?q=nginx")
j = r.json()
check(r.status_code == 200, f"an administrator searches: {r.status_code}")
check(calls and calls[-1].startswith("https://hub.docker.com/v2/search/repositories/?query=nginx&page=1&page_size=25"), f"the fixed Docker Hub address: {calls[-1:]}")
names = [x["name"] for x in j["results"]]
check(names[0] == "nginx", f"the exact name first: {names}")
check("Bad Name!" not in names and not any("\x1b" in n for n in names), "names Docker Hub could not have made are left out")
x = j["results"][0]
check(x["image"] == "docker.io/library/nginx" and x["official"] and x["page"] == "https://hub.docker.com/_/nginx", f"an official image: {x}")
b = [y for y in j["results"] if y["name"] == "bitnami/nginx"][0]
check(b["image"] == "docker.io/bitnami/nginx" and not b["official"] and b["page"] == "https://hub.docker.com/r/bitnami/nginx", "another publisher's image")
s = [y for y in j["results"] if y["name"] == "someone/app"][0]
check(s["description"] == "line break" and s["stars"] == 0 and s["pulls"] == 0, f"odd values are made safe: {s}")
check(x["icon"] == "nginx" and s["icon"] is None, "a known app's logo")
check(j["more"] is True and j["count"] == 3, "more results")
n = len(calls)
boss.get("/api/containers/hub/search?q=nginx")
check(len(calls) == n, "the same search again is answered from the kept copy")
for bad in ["", " ", "a" * 81, "x;rm -rf /", "<script>", "%00"]:
    r = boss.get("/api/containers/hub/search", params={"q": bad})
    check(r.status_code in (400, 422), f"a bad search is refused: {bad!r} {r.status_code}")
check(len(calls) == n, "a refused search asks nothing of Docker Hub")

r = boss.get("/api/containers/hub/tags?repo=nginx")
t = r.json()
check(r.status_code == 200 and "/v2/repositories/library/nginx/tags?page=1&page_size=25&ordering=last_updated" in calls[-1], f"tags of an official image: {calls[-1]}")
tn = [g["name"] for g in t["tags"]]
check(tn == ["latest", "arm-only", "no-archs"], f"bad tag names are left out: {tn}")
g = t["tags"][0]
check(g["image"] == "docker.io/library/nginx:latest" and g["archs"] == ["amd64", "arm64/v8"] and g["here"] and g["size"] == 72_000_000,
      f"a tag: the name to download, the Linux processors it is built for: {g}")
check(not t["tags"][1]["here"] and t["tags"][2]["here"], "a tag not built for this server says so; one that does not say is allowed")
check(t["arch"] == "amd64" and t["more"] is False, "this server's processor")
r = boss.get("/api/containers/hub/tags?repo=docker.io/library/nginx")
check(r.status_code == 200 and r.json()["repo"] == "nginx", "a full name works too")
r = boss.get("/api/containers/hub/tags?repo=bitnami/nginx")
check(r.json()["tags"][0]["image"] == "docker.io/bitnami/nginx:latest", "another publisher's tag")
for bad in ["../etc", "a/b/c", "UPPER", "x y", "a//b", ""]:
    r = boss.get("/api/containers/hub/tags", params={"repo": bad})
    check(r.status_code in (400, 422) or (bad == "UPPER" and r.status_code == 200), f"a bad image name is refused: {bad!r} {r.status_code}")
r = boss.get("/api/containers/hub/tags?repo=someone/nosuch")
check(r.status_code == 404 and "no such image" in r.text, f"an image Docker Hub does not have: {r.status_code}")
r = boss.get("/api/containers/hub/search?q=busy")
check(r.status_code == 503 and "wait" in r.text, f"Docker Hub's too many requests: {r.status_code}")
r = boss.get("/api/containers/hub/search?q=offline")
check(r.status_code == 502 and "could not be reached" in r.text, f"no network: {r.status_code} {r.text[:120]}")

# browse (7.9.103): the most pulled images of Docker and of well-known publishers, together, most pulled first
n = len(calls)
r = boss.get("/api/containers/hub/browse")
bj = r.json()
asked = calls[n:]
check(r.status_code == 200 and any("/v2/namespaces/library/repositories?page_size=100&ordering=-pull_count" in u for u in asked),
      "browse asks for Docker's own images")
check(any("/v2/namespaces/grafana/repositories?page_size=25&ordering=-pull_count" in u for u in asked) and len(asked) == len(dockerhub.PUBLISHERS),
      f"and for each publisher's most pulled ({len(asked)} asked)")
check(all(u.startswith("https://hub.docker.com/v2/namespaces/") for u in asked), "only Docker Hub's fixed addresses")
check([x["name"] for x in bj["results"]] == ["nginx", "redis", "grafana/grafana"], f"together, most pulled first; private, inactive, never pulled and bad names left out: {[x['name'] for x in bj['results']]}")
n0 = bj["results"][0]
check(n0["official"] and n0["image"] == "docker.io/library/nginx" and n0["categories"] == ["Web servers", "Networking"] and n0["updated"].startswith("2026-12-23")
      and n0["publisher"] == "Docker", f"an official image with its categories, when it was updated and its publisher: {n0}")
gf = bj["results"][2]
check(not gf["official"] and gf["publisher"] == "grafana" and gf["image"] == "docker.io/grafana/grafana", f"another publisher's image: {gf}")
check(bj["categories"] == [["Databases & storage", 1], ["Monitoring & observability", 1], ["Networking", 1], ["Web servers", 1]], f"the categories, with how many: {bj['categories']}")
check(bj["publishers"] == [["Docker", 2], ["grafana", 1]], f"the publishers, Docker first: {bj['publishers']}")
check(bj["missing"] == 1, "one publisher that did not answer is counted, not an error")
n = len(calls); boss.get("/api/containers/hub/browse")
check(len(calls) == n, "browsing again is answered from the kept copies")
check(viv.get("/api/containers/hub/browse").status_code == 403, "a viewer cannot browse Docker Hub")

# the page
html = open("static/containers.html").read()
check('class="store"' in html and 'id="storetabs"' in html and all(f'data-from="{f}"' in html for f in ("all", "lsio", "panel", "hub")),
      "the app store with its four sources")
check('id="tplq"' in html and 'id="tplgrid"' in html and 'id="tplbtn"' in html, "the search, the grid and the button")
js = open("static/page/containers.js").read()
check("/api/containers/hub/browse" in js and 'id="storeside"' in html, "the browse page and the sidebar")
check("/api/containers/hub/search" in js and "/api/containers/hub/tags" in js and "/api/containers/images/inspect" in js,
      "the page searches, lists tags, and reads ports and folders from the downloaded image")
print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
