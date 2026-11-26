"""Servers page (6.52.0): each server's AdminPanel version is compared with the newest known here (this server, the
servers it lists, and its own update check); older ones are marked behind. Down servers and odd versions never are."""
import os, sys, tempfile
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
import fleet, updatecheck
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, eye = web("boss", "Boss!pass123"), web("eye", "Eye!pass1234")

ST = {}
fleet.status_of = lambda hid, rec, fresh=False: ST[hid]
fleet.own_version = lambda: "6.51.0"
UP = {"latest": ""}
updatecheck.summary = lambda res=None: {"latest": UP["latest"]}
for hid, name in (("a1", "alpha"), ("b2", "bravo"), ("c3", "charlie"), ("d4", "delta")):
    fleet.hosts[hid] = {"name": name, "url": f"https://{name}.example:8443", "fp": "0" * 64}
def get(c=boss):
    r = c.get("/api/fleet/hosts"); assert r.status_code == 200, r.text
    j = r.json(); return j, {h["name"]: h for h in j["hosts"]}

ST.update({"a1": {"status": "up", "version": "6.52.0"}, "b2": {"status": "up", "version": "6.51.0"},
           "c3": {"status": "down", "error": "timed out"}, "d4": {"status": "up", "version": "not-a-version"}})
j, h = get()
check(j["newest"] == "6.52.0", f"the newest is the highest a server runs: {j['newest']}")
check(j["self"]["behind"] is True and h["bravo"]["behind"] is True and h["alpha"]["behind"] is False, "older ones are behind, the newest is not")
check(not h["charlie"].get("behind") and not h["delta"].get("behind"), "a down server and an odd version are never marked")
check(j["behind"] == 2, f"the count: {j['behind']}")
check(updatecheck.vkey("6.10.0") > updatecheck.vkey("6.9.9"), "versions compare as numbers, not text")

UP["latest"] = "6.53.0"
j, h = get()
check(j["newest"] == "6.53.0" and h["alpha"]["behind"] and j["behind"] == 3, "this server's update check knows a newer one: everyone is behind")
UP["latest"] = ""
ST.update({"a1": {"status": "up", "version": "6.51.0"}, "b2": {"status": "up", "version": "6.51.0"}})
j, h = get()
check(j["newest"] == "6.51.0" and j["behind"] == 0 and not j["self"]["behind"], "all the same: nobody behind")
ST.update({"a1": {"status": "cert_changed"}, "b2": {"status": "up", "version": "6.10.0"}})
j, h = get()
check(h["bravo"]["behind"] and not h["alpha"].get("behind"), "a server with a changed certificate is not judged")
check(get(eye)[0]["newest"] == "6.51.0", "a viewer sees it too")

js = open("static/page/fleet.js").read(); html = open("static/fleet.html").read()
check('id="vsum"' in html and "versionCell(h.version, h.behind, h.url)" in js and '"/updates.html#panel"' in js, "the page shows Behind and links to that server's update steps")
check("innerHTML" not in js, "the page puts text in as text")
print("\n".join(fails) if fails else "fleet versions ok")
sys.exit(1 if fails else 0)
