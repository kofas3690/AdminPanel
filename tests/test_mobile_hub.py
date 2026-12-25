"""The app store's Docker Hub on the phone (7.9.105, contract section 56): browse, search, versions, download, read what
the downloaded image declares, start it (the web's New container checks), and follow the job. Only an administrator on a
full phone. Docker Hub, the images helper and the Docker helper are replaced by stand-ins. Records fixtures for the app
(*_79105)."""
import os, sys, tempfile, json, time, io, urllib.error
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
from app import app
def phone_for(user, pw, ro=False, ip="198.51.100.9"):
    web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert web.post("/api/login", json={"username": user, "password": pw, "code": "123456"}).status_code == 200
    j = web.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": "Phone", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=(ip, 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "iPhone"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=(ip, 5555)); c.headers.update({"Authorization": "Bearer " + t})
    return c
phone = phone_for("boss", "Boss!pass123")
ro = phone_for("boss", "Boss!pass123", ro=True, ip="198.51.100.10")
opp = phone_for("op", "Op!pass12345", ip="198.51.100.11")
import fixturesave
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import dockerhub, containers, images, containericons, apptemplates, vpnports
containericons.pick = lambda image, label="": "nginx" if "nginx" in image else None
dockerhub.here_arch = lambda: "amd64"
LIB = {"results": [{"name": "nginx", "namespace": "library", "description": "Official build of Nginx.", "star_count": 21000, "pull_count": 12 * 10**9,
                    "last_updated": "2026-12-23T00:00:00Z", "categories": [{"name": "Web servers"}]}]}
GRAF = {"results": [{"name": "grafana", "namespace": "grafana", "description": "Dashboards", "star_count": 3200, "pull_count": 3 * 10**9,
                     "last_updated": "2026-12-22T00:00:00Z", "categories": [{"name": "Monitoring & observability"}]}]}
SEARCH = {"count": 2, "next": None, "results": [{"repo_name": "nginx", "short_description": "Official build of Nginx.", "star_count": 21000, "pull_count": 12 * 10**9, "is_official": True},
                                                {"repo_name": "jc21/nginx-proxy-manager", "short_description": "Proxy hosts made easy", "star_count": 1200, "pull_count": 9 * 10**8}]}
TAGS = {"next": "x", "results": [
    {"name": "latest", "full_size": 72_000_000, "last_updated": "2026-12-18T10:00:00Z", "images": [{"architecture": "amd64", "os": "linux"}, {"architecture": "arm64", "os": "linux"}]},
    {"name": "1.29.4-alpine", "full_size": 21_000_000, "last_updated": "2026-12-18T09:00:00Z", "images": [{"architecture": "amd64", "os": "linux"}]},
    {"name": "arm-only", "full_size": 1, "last_updated": "2026-10-01T00:00:00Z", "images": [{"architecture": "arm64", "os": "linux"}]}]}
class Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False
def fake_urlopen(req, timeout=None, context=None):
    u = req.full_url
    body = LIB if "/namespaces/library/" in u else GRAF if "/namespaces/grafana/" in u else {"results": []} if "/namespaces/" in u else SEARCH if "/search/" in u else TAGS
    return Resp(json.dumps(body).encode())
dockerhub.urllib.request.urlopen = fake_urlopen
vpnports.info = lambda: {"vpn": True, "address": "10.77.0.130", "ports": []}
apptemplates._listening = lambda: {"tcp": set(), "udp": set()}
apptemplates._ids = lambda user: (1000, 1000)
apptemplates._tz = lambda: "Africa/Accra"
class R:
    def __init__(self, o): self.stdout = o; self.returncode = 0
containers.run = lambda *a, timeout=100: R(json.dumps({"installed": True, "running": True, "containers": [{"id": "b" * 64, "name": "nginx", "image": "nginx:1.27", "state": "running", "ports": "", "project": ""}]}))
downloaded = set()
pulled, ran = [], []
def fake_pull(j, image, ip):
    pulled.append(image); downloaded.add(image)
    containers._feed(j, "latest: Pulling from library/nginx"); containers._feed(j, "Status: Downloaded newer image for " + image)
    containers._finish(j, True, "")
containers._pull_worker = fake_pull
def fake_run_worker(j, spec, ip, vpn_ports=()):
    ran.append((spec, list(vpn_ports))); containers._feed(j, "Started " + spec["name"]); containers._finish(j, True, "", {"id": "c" * 64})
containers._run_worker = fake_run_worker
IID = "sha256:" + "d" * 64
def fake_listing(user=None):
    return {"images": [{"id": IID, "tags": ["nginx:1.29.4-alpine"], "repository": "nginx"}] if "docker.io/library/nginx:1.29.4-alpine" in downloaded else []}
images.listing = fake_listing
images.inspect = lambda id, user=None: {"ports": ["80/tcp", "443/tcp", "8443/udp", "bad"], "volumes": ["/var/cache/nginx", "/", "/etc/nginx/conf.d", "/x y"], "env": ["PATH=/usr/bin"]}
def wait(jid):
    for _ in range(60):
        if containers.JOBS[jid]["status"] != "running":
            return
        time.sleep(0.05)
V = "/api/mobile/v1"
caps = lambda c: c.get(V + "/capabilities").json()["data"]
check(caps(phone)["features"]["app_store"] and caps(phone)["capabilities"]["templates"], "the feature, for an administrator on a full phone")
for who, c in (("a read-only phone", ro), ("an operator", opp)):
    for path in ("/hub/browse", "/hub/search?q=nginx", "/hub/tags?repo=nginx", "/hub/image?image=docker.io/library/nginx:latest", "/hub/jobs/x"):
        r = c.get(V + path)
        check(r.status_code == 403, f"{who} cannot use {path}: {r.status_code}")
    r = c.post(V + "/hub/pull", json={"image": "docker.io/library/nginx:latest"}, headers={"Idempotency-Key": "k" * 20})
    check(r.status_code == 403, f"{who} cannot download")

r = phone.get(V + "/hub/browse")
b = r.json()["data"]
check(r.status_code == 200 and [x["name"] for x in b["results"]] == ["nginx", "grafana/grafana"] and b["publishers"] == [["Docker", 1], ["grafana", 1]],
      f"browse: Docker's and the publishers' images, most pulled first: {r.status_code}")
fixturesave.save(FIX, "hub_browse_79105", r)
r = phone.get(V + "/hub/search?q=nginx")
check(r.status_code == 200 and r.json()["data"]["results"][0]["name"] == "nginx", "search")
fixturesave.save(FIX, "hub_search_79105", r)
check(phone.get(V + "/hub/search?q=x;rm").status_code == 400, "a bad search is refused")
r = phone.get(V + "/hub/tags?repo=nginx")
t = r.json()["data"]
check(r.status_code == 200 and [g["name"] for g in t["tags"]] == ["latest", "1.29.4-alpine", "arm-only"] and not t["tags"][2]["here"] and t["more"],
      "versions, with which this server can run")
fixturesave.save(FIX, "hub_tags_79105", r)

IMG = "docker.io/library/nginx:1.29.4-alpine"
r = phone.get(V + "/hub/image", params={"image": IMG})
i = r.json()["data"]
check(r.status_code == 200 and i["downloaded"] is False and i["ports"] == [] and i["volumes"] == [] and i["name"] == "nginx-2" and i["vpn"] is True,
      f"before the download: nothing declared yet, a free name, the VPN: {i}")
for bad in ("nginx:latest", "docker.io/../x:1", "ghcr.io/x/y:1", "docker.io/library/nginx", "docker.io/Bad/x:1", "docker.io/library/nginx:-x"):
    check(phone.get(V + "/hub/image", params={"image": bad}).status_code in (400, 422), f"not a Docker Hub image is refused: {bad}")
    check(phone.post(V + "/hub/pull", json={"image": bad}, headers={"Idempotency-Key": "q" * 20}).status_code in (400, 422), f"and not downloaded: {bad}")
r = phone.post(V + "/hub/pull", json={"image": IMG}, headers={"Idempotency-Key": "p" * 20})
check(r.status_code == 202, f"download: {r.status_code} {r.text[:200]}")
jid = r.json()["data"]["job"]; wait(jid)
r = phone.get(V + f"/hub/jobs/{jid}")
check(r.json()["data"]["status"] == "done" and pulled == [IMG], "the download job ends")
fixturesave.save(FIX, "hub_pull_job_79105", r)
r2 = phone.post(V + "/hub/pull", json={"image": IMG}, headers={"Idempotency-Key": "p" * 20})
check(r2.json()["data"]["job"] == jid and pulled == [IMG], "the same request again does not download twice")
r = phone.get(V + "/hub/image", params={"image": IMG})
i = r.json()["data"]
check(i["downloaded"] and i["ports"] == [{"container": 80, "proto": "tcp"}, {"container": 443, "proto": "tcp"}, {"container": 8443, "proto": "udp"}],
      f"after: the ports it declares: {i['ports']}")
check(i["volumes"] == [{"target": "/var/cache/nginx", "folder": "nginx"}, {"target": "/etc/nginx/conf.d", "folder": "conf.d"}], f"and its folders: {i['volumes']}")
fixturesave.save(FIX, "hub_image_79105", r)

body = {"image": IMG, "name": "web", "ports": [{"host": 8088, "container": 80, "proto": "tcp", "ip": ""}, {"host": 8443, "container": 443, "proto": "tcp", "ip": "vpn"}],
        "volumes": ["/var/cache/nginx", "/etc/nginx/conf.d"], "env": {"NGINX_HOST": "example.test"}}
r = phone.post(V + "/hub/run", json=body, headers={"Idempotency-Key": "r" * 20})
check(r.status_code == 202, f"start: {r.status_code} {r.text[:200]}")
jid = r.json()["data"]["job"]; wait(jid)
spec, vp = ran[-1]
check(spec["image"] == IMG and spec["name"] == "web" and spec["restart"] == "unless-stopped", "the image and name")
check([(v["source"], v["target"]) for v in spec["volumes"]] == [("/srv/apps/web/nginx", "/var/cache/nginx"), ("/srv/apps/web/conf.d", "/etc/nginx/conf.d")],
      f"folders under /srv/apps/NAME: {spec['volumes']}")
check(["NGINX_HOST", "example.test"] in spec["env"], "a variable")
r = phone.get(V + f"/hub/jobs/{jid}")
check(r.json()["data"]["status"] == "done" and r.json()["data"]["container"] == "c" * 64, "the start job ends with the container")
fixturesave.save(FIX, "hub_run_job_79105", r)
for bad, why in ((dict(body, image="nginx"), "a name not from Docker Hub"), (dict(body, volumes=["relative"]), "a relative folder"),
                 (dict(body, volumes=["/a/../etc"]), "a folder with .."), (dict(body, env={"BAD NAME": "x"}), "a bad variable name"),
                 (dict(body, name="-x"), "a bad name"), (dict(body, ports=[{"host": 0, "container": 80}]), "a bad port"),
                 (dict(body, privileged=True), "anything more")):
    r = phone.post(V + "/hub/run", json=bad, headers={"Idempotency-Key": "z" * 18 + str(len(why))})
    check(r.status_code in (400, 422), f"refused: {why}: {r.status_code}")
check(phone.get(V + "/hub/jobs/nosuch").status_code == 404, "an unknown job")
print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
