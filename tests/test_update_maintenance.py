"""7.9.58: updates start a whole-server maintenance window by themselves (updatemaint.py): the daily container
updates and Update all around their run, the system's automatic updates and Software updates' upgrade while their unit
runs. Each source is switched on the Alerts page (/api/maintenance/auto, administrators)."""
import os, sys, tempfile, time, json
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
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
import mobilemaint as mm, updatemaint as umt, autoupdate, uptime, uptimemaint as um
def login(u, p, ip):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, op, eye = login("boss", "Boss!pass123", "203.0.113.40"), login("op", "Op!pass12345", "203.0.113.41"), login("eye", "Eye!pass1234", "203.0.113.42")

import audit as auditmod

r = eye.get("/api/maintenance/auto")
v = r.json()
check(r.status_code == 200 and [s["id"] for s in v["sources"]] == ["containers", "system", "manual"] and [s["on"] for s in v["sources"]] == [True, True, False],
      f"defaults: the scheduled updates on, an administrator's own off: {v}")
check(eye.put("/api/maintenance/auto", json={"containers": False, "system": False, "manual": True}).status_code == 403 and
      op.put("/api/maintenance/auto", json={"containers": False, "system": False, "manual": True}).status_code == 403, "only administrators change them")
check(eye.get("/api/maintenance").json()["auto"] == ["containers", "system"], "the overview (and the phone) says which are on")

# the system's automatic updates: a unit seen running twice in a row starts a window; once it stops, it ends 2 minutes later
units = {}
act = lambda name: units.get(name, False)
now = int(time.time())
units["apt-daily-upgrade.service"] = True
umt.look(now, act)
check(mm.active(now) is None, "one look at a running unit starts nothing (a run with nothing to do)")
umt.look(now + 15, act)
w = mm.active(now + 15)
check(w and w["owner"] == "system" and w["mute"] and w["reason"].startswith("Automatic system updates") and w["end"] == now + 15 + 120 * 60,
      f"the second look starts a 2-hour window that holds alerts, by system: {w}")
r = umt.view(now + 20)
check(r["sources"][1]["window"] and r["sources"][1]["window"]["id"] == w["id"], "the switch shows its window")
umt.look(now + 30, act)
check(len(mm.q("SELECT id FROM maint")) == 1, "while it runs: still one window")
# near the end it gets more time
mm.q("UPDATE maint SET end=? WHERE id=?", (now + 300, w["id"]))
umt.look(now + 60, act)
check(mm.get(w["id"])["end"] == now + 300 + 1800, "a unit still running near the end: 30 minutes more")
units["apt-daily-upgrade.service"] = False
umt.look(now + 600, act)
x = mm.get(w["id"])
check(x["end"] == now + 600 + 120 and x["ended"] is None and mm.active(now + 650) and not mm.active(now + 721), f"it stopped: the window ends 2 minutes later: {x}")
check("open" not in umt.db.items() or not umt._open(), "and is no longer open")
mm.q("UPDATE maint SET ended=? WHERE id=?", (now + 700, w["id"]))

# a window on already (by hand): nothing new
now2 = now + 1000
mm.q("INSERT INTO maint (start, end, reason, mute, owner, created) VALUES (?,?,?,?,?,?)", (now2 - 10, now2 + 3600, "By hand", 1, "boss", now2))
units["adminpanel-autoupdate.service"] = True
umt.look(now2, act); umt.look(now2 + 15, act)
check(len(mm.q("SELECT id FROM maint")) == 2 and not umt._open(), "a window on already: none is started")
units["adminpanel-autoupdate.service"] = False
umt.look(now2 + 30, act)
mm.q("UPDATE maint SET ended=? WHERE reason='By hand'", (now2 + 40,))

# a planned window close ahead: cut short before it, or not started at all
now3 = now + 9000
mm.q("INSERT INTO maint (start, end, reason, mute, owner, created) VALUES (?,?,?,?,?,?)", (now3 + 1800, now3 + 3600, "Planned", 1, "boss", now3))
wid = umt.begin("system", 120, now3)
check(wid and mm.get(wid)["end"] == now3 + 1800, "a planned window ahead: the update's window stops where it starts")
umt.finish("system", now3 + 60)
now4 = now + 9000 + 1800 - 200
check(umt.begin("system", 120, now4) is None, "less than 5 minutes before a planned one: none")
mm.q("UPDATE maint SET ended=? WHERE reason='Planned'", (now3,))

mm.q("UPDATE maint SET ended=start WHERE ended IS NULL")
# switched off: nothing
boss.put("/api/maintenance/auto", json={"containers": True, "system": False, "manual": False})
check(umt.begin("system", 120, now + 20000) is None, "switched off: no window")
check(umt.settings() == {"containers": True, "system": False, "manual": False}, "the setting is kept")

# the daily container updates: a window around the run, ended 2 minutes after it
seen = {}
def fake_each(todo, cfg, who, ip, all_now, st, done):
    w = mm.active()
    seen["w"] = w
    done.append({"t": int(time.time()), "kind": "container", "name": "web", "ok": True, "rolled_back": False, "why": ""})
autoupdate._update_each = fake_each
import imageupdates, containers
imageupdates.run_check = lambda who: None
imageupdates.results = lambda: {"x": 1}
containers.run = lambda *a, **k: type("R", (), {"stdout": json.dumps({"containers": []})})()
autoupdate.plan = lambda cfg, results, listing, st: ([("container", "web", "abc123", [])], [])
autoupdate.settings = lambda: {"wait": 60, "containers": [], "stacks": []}
out = autoupdate.run_once()
w = seen.get("w")
t = int(time.time())
check(w and w["reason"].startswith("Container and stack automatic updates") and w["owner"] == "system", f"the daily run holds a window while it runs: {w}")
check(w and t + 100 <= mm.get(w["id"])["end"] <= t + 121 and out and out[0]["name"] == "web", "and it ends 2 minutes after the run")
mm.q("UPDATE maint SET ended=? WHERE id=?", (t, w["id"]))

# Update all is an administrator's own: under "manual", off by default
seen.clear()
autoupdate.run_once(all_now=True)
check(seen.get("w") is None, "Update all: no window while manual is off")
boss.put("/api/maintenance/auto", json={"containers": True, "system": True, "manual": True})
autoupdate.run_once(all_now=True)
check(seen.get("w") and seen["w"]["reason"].startswith("Updates started by an administrator"), "and one when it is on")
mm.q("UPDATE maint SET ended=? WHERE id=?", (int(time.time()), seen["w"]["id"]))

# a failure in the window never stops the update
orig = umt.begin
umt.begin = lambda *a, **k: 1 / 0
seen.clear()
out = autoupdate.run_once()
check(out and out[0]["ok"] and seen.get("w") is None, "a window that cannot start does not stop the update")
umt.begin = orig

# an unknown unit state changes nothing
umt.db["open"] = {}
umt.look(now + 30000, lambda n: None); umt.look(now + 30015, lambda n: None)
check(not umt._open(), "systemctl cannot answer: nothing starts")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
