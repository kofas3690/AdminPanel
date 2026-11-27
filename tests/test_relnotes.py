"""Release notes on Software updates (6.59.0): what is new since this version, from GitHub's list of releases (cleaned, plain text), and this version's own notes from the installed RELEASE_NOTES.md."""
import os, sys, tempfile, json, time, re
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth, roles
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile, ipallow
paneladmin.check_totp = auth.check_totp
# a throw-away certificate to fingerprint
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
fp = os.popen(f"openssl x509 -in {d}/c.pem -noout -fingerprint -sha256").read().split("=")[1].strip().replace(":", "")
from app import app
def web(u, p, ip="203.0.113.7"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text; return c
boss, ops, eye = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234")
def start(c, pw, name="Pixel", ro=False):
    r = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": name, "read_only": ro}); return r
def phone_client(token, ip="198.51.100.9"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 5555)); c.headers.update({"Authorization": "Bearer " + token}); return c
def pair(code, ip="198.51.100.9"):
    return TestClient(app, base_url="https://testserver", client=(ip, 5555)).post("/api/mobile/pair", json={"code": code, "device": "Pixel 8"})
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    open(f"{FIX}/{name}.json", "w").write(json.dumps({"status": r.status_code, "request_id_header": r.headers.get("x-request-id"), "body": r.json()}, indent=1, sort_keys=True))
def mk(c, pw, ro=False, name="Pixel"):
    j = start(c, pw, name=name, ro=ro).json(); return phone_client(pair(j["code"]).json()["token"])
import mobileevents as E, alerts, reboot, store
import json as J, subprocess as SP, urllib.request as UR
import updatecheck as U
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

# ---- this version's notes, from RELEASE_NOTES.md
nf = d + "/RELEASE_NOTES.md"
open(nf, "w").write("""# Release notes

intro

---

## v6.59.0: Release notes on Software updates (2026-11-27)

**New**
- one\x07
- two

---

## v6.58.1: Release in one command (2026-11-27)

old
## v6.58.0
older
""")
U.NOTES = ("/nonexistent/RELEASE_NOTES.md", nf)
x = U.local_notes("6.59.0")
check(x == {"title": "Release notes on Software updates", "date": "2026-11-27", "notes": "**New**\n- one\n- two"}, f"this version's section, control characters removed: {x}")
check(U.local_notes("6.58.1")["notes"] == "old", "a section ends at the next version")
check(U.local_notes("6.58.0") == {"title": "", "date": "", "notes": "older"}, f"a heading without a title or date: {U.local_notes('6.58.0')}")
check(U.local_notes("6.5.0") == {} and U.local_notes("6.59") == {}, "a version that is not there: nothing (6.5.0 is not 6.59.0)")
U.NOTES = ("/nonexistent/a", "/nonexistent/b")
check(U.local_notes("6.59.0") == {}, "no notes file: nothing")
U.NOTES = ("/nonexistent/RELEASE_NOTES.md", nf)

# ---- GitHub's list
def rel(tag, body="notes", **k):
    return {"tag_name": tag, "html_url": f"https://github.com/kofas3690/AdminPanel/releases/tag/{tag}", "published_at": "2026-11-27T10:00:00Z", "body": body, **k}
L = [rel("v6.58.1", "release.sh"), rel("v6.60.0", "x" * 9000), rel("v6.59.0", "notes\r\nline\x1b[31m"), rel("v7.0.0-rc1", prerelease=True),
     rel("v6.61.0", draft=True), rel("nonsense"), "junk", rel("v6.59.0", "dupe"), rel("v6.58.0", html_url="https://evil.example/x", published_at=5)]
got = U.parse_releases(J.dumps(L).encode())
check([r["version"] for r in got] == ["6.60.0", "6.59.0", "6.58.1", "6.58.0"], f"newest first; no drafts, pre-releases, odd tags or repeats: {[r['version'] for r in got]}")
check(got[1]["notes"] == "notes\nline[31m" and got[1]["published"] == "2026-11-27", f"plain text, dates: {got[1]}")
check(len(got[0]["notes"]) < 8100 and got[0]["notes"].endswith("(The rest is on the release page.)"), "long notes are cut, with a pointer")
check(got[3]["url"] == "https://github.com/kofas3690/AdminPanel/releases/tag/v6.58.0" and got[3]["published"] == "", f"a link elsewhere is replaced: {got[3]}")
check(U.parse_releases(b"{") == [] and U.parse_releases(b'{"a":1}') == [], "an unreadable answer: nothing")
check(len(U.parse_releases(J.dumps([rel(f"v6.{i}.0") for i in range(30)]).encode())) == 10, "at most 10")

# ---- the route: newer from GitHub (at the last check) and apt, or this version's notes
U.own_version = lambda: "6.59.0"
U.state["enabled"] = True
U.state["last"] = {"checked": 1, "apt": {"candidate": "6.61.0"}, "releases": {"list": got}}
r = boss.get("/api/selfupdate/releases"); j = r.json()
check(r.status_code == 200 and [x["version"] for x in j["newer"]] == ["6.61.0", "6.60.0"] and j["newer"][0]["source"] == "apt", f"newer: apt's and GitHub's: {j.get('newer')}")
check(j["this"]["title"] == "Release notes on Software updates" and j["current"] == "6.59.0", "this version's notes too")
check(eye.get("/api/selfupdate/releases").status_code == 200, "a viewer may read them")
U.state["last"] = {"checked": 1, "apt": {"candidate": "6.59.0"}, "releases": {"error": "Could not reach GitHub"}}
j = boss.get("/api/selfupdate/releases").json()
check(j["newer"] == [] and j["github_error"] == "Could not reach GitHub" and j["this"]["notes"], f"nothing newer, GitHub down: this version's notes: {j}")
U.state["enabled"] = False
check(boss.get("/api/selfupdate/releases").json()["github_off"] is True, "GitHub switched off is said")

# ---- the check reads the list only when GitHub is on
calls = []
class Resp:
    def __init__(s, b): s.b = b
    def __enter__(s): return s
    def __exit__(s, *a): pass
    def read(s, n): return s.b[:n]
class Opener:
    def __init__(s, h): pass
    def open(s, req, timeout):
        calls.append(req.full_url)
        return Resp(J.dumps(L if "per_page" in req.full_url else rel("v6.60.0")).encode())
UR.build_opener = lambda *h: Opener(h)
U.subprocess.run = lambda a, **k: SP.CompletedProcess(a, 0, "adminpanel:\n  Installed: 6.59.0\n  Candidate: 6.59.0\n", "")
U.state["enabled"] = True
U.check()
check(any("per_page=10" in c for c in calls) and [x["version"] for x in boss.get("/api/selfupdate/releases").json()["newer"]] == ["6.60.0"], f"a check reads the list: {calls}")
calls.clear(); U.state["enabled"] = False
U.check()
check(calls == [] and "releases" not in U.state.get("last"), "GitHub switched off: the list is not read")

# ---- on the phone (6.60.0): GET /api/mobile/v1/release-notes
pa = mk(boss, "Boss!pass123"); pv = mk(eye, "Eye!pass1234", name="Viewer phone"); pro = mk(boss, "Boss!pass123", ro=True, name="Look only")
U.state["enabled"] = True
many = [{"version": f"6.{60 + i}.0", "published": "2026-11-28", "url": f"https://github.com/kofas3690/AdminPanel/releases/tag/v6.{60 + i}.0",
         "notes": ("### New: thing %d\n- a\n" % i) + ("y" * (6000 if i == 0 else 10))} for i in range(7)]
U.state["last"] = {"checked": 1764240000, "apt": {"candidate": "6.59.0"}, "releases": {"list": sorted(many, key=lambda r: U.vkey(r["version"]), reverse=True)}}
r = pa.get("/api/mobile/v1/release-notes"); dd = r.json()["data"]
check(r.status_code == 200 and dd["current"] == "6.59.0" and [x["version"] for x in dd["newer"]] == ["6.66.0", "6.65.0", "6.64.0", "6.63.0", "6.62.0"], f"newest 5: {[x['version'] for x in dd.get('newer', [])]}")
check(all(set(x) == {"version", "published", "url", "notes", "source"} and x["source"] == "github" for x in dd["newer"]), "the fields, one by one")
check(dd["this"]["title"] == "Release notes on Software updates" and dd["this"]["date"] == "2026-11-27", f"this version's notes: {dd['this']}")
U.state["last"] = {"checked": 1764240000, "apt": {"candidate": "6.61.0"}, "releases": {"list": [many[0]]}}
dd = pa.get("/api/mobile/v1/release-notes").json()["data"]
check(len(dd["newer"][1]["notes"]) < 4100 and dd["newer"][1]["notes"].endswith("(The rest is on the release page.)"), "long notes are cut at 4000 for the phone")
check(dd["newer"][0] == {"version": "6.61.0", "published": "", "url": "https://github.com/kofas3690/AdminPanel/releases/tag/v6.61.0", "notes": "", "source": "apt"}, f"an apt-only version: {dd['newer'][0]}")
save("release_notes_660", pa.get("/api/mobile/v1/release-notes"))
check(pv.get("/api/mobile/v1/release-notes").status_code == 200 and pro.get("/api/mobile/v1/release-notes").status_code == 200, "a viewer's and a read-only phone may read them")
U.NOTES = ("/nonexistent/x",)
check(pa.get("/api/mobile/v1/release-notes").json()["data"]["this"] is None, "no notes file: this is null")
U.NOTES = ("/nonexistent/RELEASE_NOTES.md", nf)
check(pa.get("/api/mobile/v1/capabilities").json()["data"]["features"].get("release_notes") is True, "features.release_notes")
check(pa.post("/api/mobile/v1/release-notes").status_code in (404, 405), "looking only")

# ---- the page and the package
js = open("static/page/selfupdate.js").read()
check("/api/selfupdate/releases" in js and "innerHTML" not in js and "textContent" in js, "the page shows them as text")
check('id="relbox"' in open("static/updates.html").read(), "Software updates has the box")
check("RELEASE_NOTES.md" in open("packaging/build.sh").read(), "the package installs RELEASE_NOTES.md")
print("\n".join(fails) if fails else "release notes ok")
sys.exit(1 if fails else 0)
