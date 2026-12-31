"""7.9.65: help for new users. Each panel user's own tour state (on or off, the pages seen, the checklist hidden, the
first question answered), for every role, and the "Set up this server" checklist from the real modules; the tours."""
import json, os, re, sys, tempfile, subprocess
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "eye": {"hash": ph.hash("Eye!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import firstrun
from app import app
def login(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, eye = login("boss", "Boss!pass123"), login("eye", "Eye!pass1234")

r = eye.get("/api/firstrun")
check(r.status_code == 200 and r.json() == {"enabled": True, "seen": [], "setup_hidden": False, "asked": False}, f"a new user: on, nothing seen, not asked yet: {r.json()}")
check(eye.post("/api/firstrun/seen", json={"page": "dashboard"}).json()["seen"] == ["dashboard"], "a viewer may record a page as seen (it is their own)")
eye.post("/api/firstrun/seen", json={"page": "dashboard"})
check(eye.get("/api/firstrun").json()["seen"] == ["dashboard"], "once only")
check(eye.post("/api/firstrun/seen", json={"page": "../etc"}).status_code == 400, "not a page name: refused")
check(boss.get("/api/firstrun").json()["seen"] == [], "each user has their own")
r = eye.put("/api/firstrun", json={"enabled": False})
check(r.status_code == 200 and r.json()["enabled"] is False and r.json()["asked"] is True, "turning them off also answers the first question")
check(eye.post("/api/firstrun/asked").json()["asked"] is True, "the first question")
check(eye.put("/api/firstrun/setup", json={"hidden": True}).json()["setup_hidden"] is True, "hide the checklist")
r = eye.post("/api/firstrun/reset").json()
check(r == {"enabled": True, "seen": [], "setup_hidden": False, "asked": True}, f"show all again: on, nothing seen, the list back: {r}")
for i in range(firstrun.MAX_SEEN + 20):
    firstrun._change("boss", seen=firstrun.state("boss")["seen"] + [f"p{i}"])
boss.post("/api/firstrun/seen", json={"page": "last"})
check(len(firstrun.state("boss")["seen"]) == firstrun.MAX_SEEN and firstrun.state("boss")["seen"][-1] == "last", "the list of pages seen is bounded")

# the checklist, from the real modules (with their helpers answering as on a new server)
import mailer, backupcheck, autoupdates, firewall, hangguard, mobile, network
backupcheck.brief = lambda: {"schedule": "off", "last": None}
autoupdates.run = lambda *a: subprocess.CompletedProcess(a, 0, json.dumps({"enabled": False}), "")
firewall.run = lambda *a: subprocess.CompletedProcess(a, 0, "Status: inactive\n", "")
hangguard.status = lambda fresh=False: {"journal": {"kept": False}, "earlyoom": {"installed": True, "active": False}, "restart": {"on": False, "values": {}},
                                         "last_boot": {"known": False}, "verdict": None, "memory_mb": 900, "swap_mb": 0, "watchdog": {}}
network.net_state = lambda: {"state": {"wireguard": {}}, "wg": {"available": True}}
r = boss.get("/api/setup?fresh=1").json()
ids = [i["id"] for i in r["items"]]
check(ids == ["alerts", "backups", "updates", "firewall", "hangguard", "phone", "uptime", "vpn"], f"the items: {ids}")
check(r["done"] == 0 and r["total"] == 5 and all(i["done"] is False for i in r["items"]), f"a new server: nothing done, 5 needed and 3 also useful: {r['done']} of {r['total']}")
check(all(i["link"].startswith("/") and i["detail"] for i in r["items"]), "each has where to do it, and why")
check([i["optional"] for i in r["items"]] == [False] * 5 + [True] * 3, "the phone, uptime and the VPN are also useful, not needed")
mailer.get = lambda: {"enabled": True, "host": "smtp.example.com", "to": ["k@example.com"]}
backupcheck.brief = lambda: {"schedule": "daily", "last": {"ok": True, "t": 1}}
autoupdates.run = lambda *a: subprocess.CompletedProcess(a, 0, json.dumps({"enabled": True}), "")
firewall.run = lambda *a: subprocess.CompletedProcess(a, 0, "Status: active\n", "")
r = boss.get("/api/setup").json()
check(r["done"] == 0, "kept a minute, so the Overview does not ask the helpers on every look")
r = boss.get("/api/setup?fresh=1").json()
by = {i["id"]: i for i in r["items"]}
check(r["done"] == 4 and by["alerts"]["done"] and "email" in by["alerts"]["detail"] and by["backups"]["done"] and "daily" in by["backups"]["detail"]
      and by["updates"]["done"] and by["firewall"]["done"] and not by["hangguard"]["done"], f"set up: 4 of 5: {[(k, v['done']) for k, v in by.items()]}")
check("free memory before the server freezes" in by["hangguard"]["detail"].lower(), f"the Hang guard item says what is still off: {by['hangguard']['detail']}")
def boom(*a):
    raise RuntimeError("helper missing")
backupcheck.brief = boom
r = boss.get("/api/setup?fresh=1").json()
check({i["id"]: i["done"] for i in r["items"]}["backups"] is None, "a check that cannot tell says so (null), never done or not done")
d0 = mobile.load(); d0.setdefault("phones", {})["p1"] = {"user": "eye", "created": 1}
mobile.load = lambda: d0
check({i["id"]: i["done"] for i in eye.get("/api/setup").json()["items"]}["phone"] is True and
      {i["id"]: i["done"] for i in boss.get("/api/setup").json()["items"]}["phone"] is False, "the phone item is per user: their own phones")

# the pages
js, tours, shell, css = (open(f"static/{f}").read() for f in ("tour.js", "tours.js", "shell.js", "app.css"))
check('t.src = "/tour.js"' in shell, "every page loads the tours (through the shared frame)")
check("/api/firstrun/seen" in js and "Turn off tours" in js and "Tour of this page" in js and "Show all tours again" in js and "Hide this list" in js,
      "a tour can be skipped or turned off, replayed from the Session menu, and the checklist hidden")
pages = set(re.findall(r"^  ([a-z0-9]+): \[", tours, re.M))
nav = set(re.findall(r'\["[^"]+", "/([a-z0-9]*)(?:\.html)?"', shell)) - {""} | {"index"}
check(nav <= pages, f"every page in the menu has a tour: missing {sorted(nav - pages)}")
check(all(os.path.exists(f"static/{p}.html") for p in pages), "and every tour is for a page that exists")
check(not re.search(r"^    \[", tours, re.M) and len(re.findall(r"^    \{ .*title: .*text: ", tours, re.M)) == len(re.findall(r"^    \S", tours, re.M)), "every step is {el, title, text}, as tour.js reads it")
check("<script" not in tours and not re.search(r"<(?!/?(b|code|br)>)", tours), "the tours' text uses only <b>, <code> and <br>")
check(".tour-card.sheet" in css and ".setupcard" in css, "a sheet at the bottom on a phone; the checklist's look")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
