"""App logos on the Docker pages (6.76.0): which logo an image gets, the catalog and PNG download (stood in for: no
network in tests), only real PNGs of known names served, the on/off switch (administrators), the local folder, the
lists carrying "icon", the helper's label and the pages."""
import json, os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

import containericons as CI
PNGDATA = CI.PNG + b"\x00" * 100
TREE = {"png": [n + ".png" for n in ("jellyfin", "nginx", "postgres", "portainer", "pi-hole", "home-assistant-alt", "vaultwarden", "nodejs",
                                     "ubuntu-linux", "uptime-kuma", "plex-alt", "gitea", "sonarr", "grafana", "evil")] + [f"x{i}.png" for i in range(60)] + ["../bad.png"],
        "svg": ["jellyfin.svg"]}
fetched = []
def fake_fetch(url, limit):
    fetched.append(url)
    if OFFLINE[0]:
        raise OSError("no network")
    if url.endswith("tree.json"):
        return json.dumps(TREE).encode()
    if url.endswith("/evil.png"):
        return b"<svg onload=alert(1)>"
    return PNGDATA
OFFLINE = [False]
CI._fetch = fake_fetch
CI.LOCAL = os.path.join(d, "local")

# ---- which logo
for image, want in (("lscr.io/linuxserver/jellyfin:latest", "jellyfin"), ("jellyfin/jellyfin", "jellyfin"), ("postgres:17", "postgres"),
                    ("portainer/portainer-ce:2.21", "portainer"), ("ghcr.io/home-assistant/home-assistant:stable", "home-assistant-alt"),
                    ("pihole/pihole", "pi-hole"), ("vaultwarden/server:latest", "vaultwarden"), ("node:20-alpine", "nodejs"),
                    ("ubuntu:24.04", "ubuntu-linux"), ("louislam/uptime-kuma:1", "uptime-kuma"), ("plexinc/pms-docker", "plex-alt"),
                    ("grafana/grafana-oss", "grafana"), ("nginx@sha256:" + "a" * 64, "nginx")):
    check(want in CI.candidates(image), f"candidates for {image}: {CI.candidates(image)}")
check(CI.candidates("localhost:5000/myapp:1") == ["myapp"], "a private registry's name is dropped")

# no catalog yet: nothing picked, and the catalog is fetched in the background once
check(CI.pick("jellyfin/jellyfin") is None, "no catalog yet: no logo")
for _ in range(50):
    if not CI._state["fetching"]:
        break
    time.sleep(0.05)
check(json.loads((CI.DIR / "tree.json").read_text()).count("jellyfin") == 1 and "../bad" not in (CI.DIR / "tree.json").read_text(), "the catalog is kept (PNG names only, odd names dropped)")
CI._state["loaded"] = 0
check(CI.pick("lscr.io/linuxserver/jellyfin:latest") == "jellyfin" and CI.pick("hello-world") is None, "picked from the catalog")
check(CI.pick("nginx", "gitea") == "gitea" and CI.pick("nginx", "../x") == "nginx" and CI.pick("nginx", "not-there") == "nginx", "a label picks another logo, if the catalog has it")
items = CI.add_icons([{"image": "postgres:17"}, {"image": "busybox"}, "x"])
check(items[0]["icon"] == "postgres" and items[1]["icon"] is None, f"add_icons: {items}")

# ---- the PNG
n0 = len(fetched)
check(CI._get_png("jellyfin") == PNGDATA and (CI.DIR / "png" / "jellyfin.png").exists(), "downloaded and kept")
check(CI._get_png("jellyfin") == PNGDATA and len(fetched) == n0 + 1, "then served from the copy kept here")
check(CI._get_png("evil") is None and not (CI.DIR / "png" / "evil.png").exists(), "something that is not a PNG is refused")
n1 = len(fetched); CI._get_png("evil")
check(len(fetched) == n1, "a failed logo is not asked for again at once")
check(CI._get_png("not-in-catalog") is None and len(fetched) == n1, "only names the catalog lists are fetched")
os.makedirs(CI.LOCAL); open(os.path.join(CI.LOCAL, "myapp.png"), "wb").write(PNGDATA + b"local")
check(CI.pick("localhost:5000/myapp:1") == "myapp" and CI._get_png("myapp").endswith(b"local"), "a PNG in /etc/adminpanel/container-logos is used")

# ---- off: nothing fetched, local logos still shown
(CI.DIR / "settings.json").write_text(json.dumps({"enabled": False}))
n2 = len(fetched)
check(CI.pick("jellyfin/jellyfin") is None and CI._get_png("nginx") is None and CI._get_png("myapp") is not None and len(fetched) == n2,
      "logos off: nothing is fetched or picked from the catalog; local ones stay")
(CI.DIR / "settings.json").write_text(json.dumps({"enabled": True}))

# ---- routes
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s_, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, ops = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234")
r = ops.get("/api/containers/logo/jellyfin.png")
check(r.status_code == 200 and r.content == PNGDATA and r.headers["content-type"] == "image/png" and r.headers["x-content-type-options"] == "nosniff"
      and "sandbox" in r.headers["content-security-policy"], f"served as a PNG: {r.status_code} {dict(r.headers)}")
check(ops.get("/api/containers/logo/evil.png").status_code == 404 and ops.get("/api/containers/logo/UPPER.png").status_code == 404, "no such logo")
check(TestClient(app, base_url="https://testserver").get("/api/containers/logo/jellyfin.png").status_code == 401, "signed in only")
check(ops.get("/api/containers/logos").json()["enabled"] is True, "anyone sees whether logos are on")
check(ops.post("/api/containers/logos", json={"enabled": False}).status_code == 403, "operators cannot switch them")
check(boss.post("/api/containers/logos", json={"enabled": False}).json() == {"enabled": False} and not CI.enabled(), "administrators can")
boss.post("/api/containers/logos", json={"enabled": True})
import audit as A
ev = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "container_logos"]
check([x["enabled"] for x in ev] == [False, True], f"audited: {ev}")
import containers, images, compose
containers.run = lambda *a, **k: type("R", (), {"stdout": json.dumps({"installed": True, "running": True, "containers": [
    {"id": "a" * 64, "name": "jf", "image": "jellyfin/jellyfin", "icon_label": ""}, {"id": "b" * 64, "name": "db", "image": "nginx", "icon_label": "postgres"}]})})()
cs = boss.get("/api/containers").json()
check([c["icon"] for c in cs["containers"]] == ["jellyfin", "postgres"] and cs["logos_pending"] is False, f"containers list: {cs}")
images.run = lambda *a, **k: type("R", (), {"stdout": json.dumps({"installed": True, "running": True, "images": [{"id": "c" * 64, "repository": "gitea/gitea"}, {"id": "d" * 64, "repository": "<none>"}]})})()
check([i["icon"] for i in boss.get("/api/images").json()["images"]] == ["gitea", None], "images list")
compose.stacks_run = lambda *a, **k: type("R", (), {"stdout": json.dumps({"installed": True, "stacks": [{"name": "s", "services": [{"image": "busybox"}, {"image": "postgres:17"}]}]})})()
st = boss.get("/api/compose/stacks").json()["stacks"][0]
check(st["icon"] == "postgres" and st["services"][1]["icon"] == "postgres", f"stacks list: {st}")

src = open("packaging/live/sbin/adminpanel-docker").read()
check('"icon_label": cut(labels.get("adminpanel.icon", ""), 80)' in src, "the helper passes the adminpanel.icon label")
check(" containericons " in open("packaging/build.sh").read(), "the module is packaged")
import roles
check(roles.decide("operator", "POST", "/api/containers/logos") and roles.decide("operator", "GET", "/api/containers/logo/x.png") is None, "roles")
dk = open("static/dockercards.js").read()
check("logoBox" in dk and "onerror" in dk and "innerHTML" not in dk, "the shared logo box falls back to the drawn icon")
for p in ("static/page/containers.js", "static/page/images.js", "static/page/stacks.js"):
    check("DK.logoBox(" in open(p).read(), f"{p} shows logos")
html = open("static/containers.html").read()
check('id="logoson"' in html and "/dockercards.js" in html, "the switch on the Containers page")
print("\n".join(fails) if fails else "container logos ok")
sys.exit(1 if fails else 0)
