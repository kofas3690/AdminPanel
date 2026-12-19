"""7.9.49: maintenance windows for the Uptime monitors. During one, its monitors are not checked, raise no "is down"
alert and do not count in the uptime; after it, they start afresh. Windows: now for a while, once from a start to an
end, or weekly on chosen days at a time. End now, remove; the history chart's bands; the phone sees "paused"."""
import os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
os.environ["TZ"] = "Europe/London"; time.tzset()
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import uptime, uptimemaint as um, mobileuptime
from fastapi import HTTPException
base = dict(interval=60, timeout=2, retries=0, keyword="", ignore_tls=False, cert_days=14, paused=False)
uptime.monitors["aaaaaaaaaaa1"] = dict(base, name="Web", kind="http", target="https://x/")
uptime.monitors["aaaaaaaaaaa2"] = dict(base, name="DB", kind="tcp", target="db:5432")
now = int(time.time())

def bad(body, msg):
    try:
        um.clean(um.Window(**body), now)
        check(False, "refused: " + msg)
    except HTTPException as e:
        check(e.status_code == 400 and msg in e.detail, f"refused: {e.detail}")

# ---- what a window may be
w = um.clean(um.Window(title=" Updates ", kind="now", minutes=30), now)
check(w == {"title": "Updates", "monitors": [], "kind": "once", "start": now, "end": now + 1800}, f"now for 30 minutes: a once-window from now {w}")
w = um.clean(um.Window(title="Move", kind="once", start=now + 3600, end=now + 7200, monitors=["aaaaaaaaaaa1", "aaaaaaaaaaa1"]), now)
check(w["monitors"] == ["aaaaaaaaaaa1"] and w["start"] == now + 3600, "once, one monitor (named twice: once)")
w = um.clean(um.Window(title="Sunday updates", kind="weekly", days=[6], at="03:00", minutes=90), now)
check(w == {"title": "Sunday updates", "monitors": [], "kind": "weekly", "days": [6], "at": "03:00", "minutes": 90}, f"weekly {w}")
bad(dict(title="x", kind="once", start=now, end=now), "end after it starts")
bad(dict(title="x", kind="once", start=now - 7200, end=now - 3600), "already over")
bad(dict(title="x", kind="once", start=now, end=now + 31 * 86400), "at most 30 days")
bad(dict(title="x", kind="once"), "a start and an end")
bad(dict(title="x", kind="weekly", days=[], at="03:00"), "days of the week")
bad(dict(title="x", kind="weekly", days=[7], at="03:00"), "days of the week")
bad(dict(title="x", kind="weekly", days=[1], at="25:00"), "HH:MM")
bad(dict(title="x", kind="weekly", days=[1], at="03:00", minutes=2000), "at most a day")
bad(dict(title="x", kind="now", monitors=["bbbbbbbbbbbb"]), "no longer exists")
bad(dict(title="\x07", kind="now"), "Give it a name")

# ---- weekly times, on this server's clock (London: GMT in winter, BST in summer)
wk = {"kind": "weekly", "days": [6], "at": "03:00", "minutes": 90, "monitors": []}
sun_w = int(time.mktime((2026, 12, 20, 3, 0, 0, 0, 0, -1)))       # Sunday 20 December 2026, 03:00 GMT
sun_s = int(time.mktime((2026, 7, 19, 3, 0, 0, 0, 0, -1)))        # Sunday 19 July 2026, 03:00 BST
check(um.current(wk, sun_w + 60) == (sun_w, sun_w + 5400) and um.current(wk, sun_w - 60) is None and um.current(wk, sun_w + 5400) is None, "on Sunday 03:00 to 04:30, not before or after")
check(sun_w % 86400 == 3 * 3600 and sun_s % 86400 == 2 * 3600 and um.current(wk, sun_s + 10) == (sun_s, sun_s + 5400), "daylight saving time is followed")
check(um.upcoming(wk, sun_w - 3 * 86400) == (sun_w, sun_w + 5400), "the next one")
late = {"kind": "weekly", "days": [5], "at": "23:30", "minutes": 120, "monitors": []}
sat = int(time.mktime((2026, 12, 19, 23, 30, 0, 0, 0, -1)))
check(um.current(late, sat + 7000) == (sat, sat + 7200), "a window past midnight is still on the next day")
check(len(um.occurrences(wk, sun_w - 14 * 86400, sun_w + 1)) == 3, "three Sundays in two weeks and a bit")
check(um.describe(wk) == "Sun at 03:00 for 1 h 30 min" and um.describe({**wk, "days": [0, 1, 2, 3, 4], "minutes": 30}) == "weekdays at 03:00 for 30 min", "described in words")

# ---- windows and monitors
um.windows["000000000001"] = {"title": "Web move", "kind": "once", "start": now - 600, "end": now + 600, "monitors": ["aaaaaaaaaaa1"]}
um.windows["000000000002"] = {"title": "Later", "kind": "once", "start": now + 7200, "end": now + 9000, "monitors": []}
a = um.active_for("aaaaaaaaaaa1", now)
check(a and a[0] == "000000000001" and a[2] == now + 600 and um.active_for("aaaaaaaaaaa2", now) is None, "Web is in maintenance, DB is not")
check(um.periods("aaaaaaaaaaa1", now - 3600, now + 10000) == [[now - 600, now + 600], [now + 7200, now + 9000]] and um.periods("aaaaaaaaaaa2", now - 3600, now + 10000) == [[now + 7200, now + 9000]],
      "periods for the history chart: each monitor its own, a window for all counts for each")
um.windows["000000000003"] = {"title": "Overlap", "kind": "once", "start": now, "end": now + 1200, "monitors": ["aaaaaaaaaaa1"]}
check(um.periods("aaaaaaaaaaa1", now - 3600, now + 3600) == [[now - 600, now + 1200]] and um.active_for("aaaaaaaaaaa1", now)[2] == now + 1200,
      "overlapping windows: merged, and the one that ends last counts")
um.windows.pop("000000000003")

# the loop: no checks during it; afterwards a fresh start
uptime._state.clear()
uptime._state["aaaaaaaaaaa1"] = {"status": "down", "fails": 5, "last": now - 3600, "since": now - 9000}
ids = [m for m, _ in uptime.due(now)]
check(ids == ["aaaaaaaaaaa2"] and uptime._state["aaaaaaaaaaa1"]["maint"] is True, f"not checked during the window: {ids}")
uptime._state["aaaaaaaaaaa2"]["running"] = False
v = uptime.view("aaaaaaaaaaa1", uptime.monitors.get("aaaaaaaaaaa1"), now)
check(v["status"] == "maintenance" and v["maintenance"] == {"id": "000000000001", "title": "Web move", "until": now + 600}, f"its status: {v['status']} {v['maintenance']}")
uptime._state["aaaaaaaaaaa1"]["cert_days"] = 3
al = uptime.alerts()
check([x["id"] for x in al] == ["uptime-cert:aaaaaaaaaaa1"], f"no 'is down' alert, the certificate one stays: {[x['id'] for x in al]}")
ids = [m for m, _ in uptime.due(now + 700)]
check("aaaaaaaaaaa1" in ids and uptime._state["aaaaaaaaaaa1"] == {"running": True}, f"after it: checked at once, its failures forgotten {uptime._state['aaaaaaaaaaa1']}")
uptime._state["aaaaaaaaaaa1"]["running"] = False
check(uptime.view("aaaaaaaaaaa1", uptime.monitors.get("aaaaaaaaaaa1"), now + 700)["status"] == "waiting", "and it waits for that check")
uptime.monitors["aaaaaaaaaaa1"] = {**uptime.monitors.get("aaaaaaaaaaa1"), "paused": True}
check(uptime.view("aaaaaaaaaaa1", uptime.monitors.get("aaaaaaaaaaa1"), now)["status"] == "paused", "paused wins over maintenance")
uptime.monitors["aaaaaaaaaaa1"] = {**uptime.monitors.get("aaaaaaaaaaa1"), "paused": False}

# the phone: paused, with the reason
pv = mobileuptime.phone_view(uptime.view("aaaaaaaaaaa1", uptime.monitors.get("aaaaaaaaaaa1"), now))
check(pv["status"] == "paused" and pv["msg"].startswith("In maintenance (Web move) until ") and "no alerts" in pv["msg"] and pv["paused"] is False, f"the phone: {pv['status']} {pv['msg']}")

# ---- the API
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "eye": {"hash": ph.hash("Eye!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
def login(u, p, ip):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, eye = login("boss", "Boss!pass123", "203.0.113.30"), login("eye", "Eye!pass1234", "203.0.113.31")
[um.windows.pop(k) for k, _ in um.windows.items()]
r = eye.get("/api/uptime/maintenance")
check(r.status_code == 200 and r.json()["windows"] == [] and r.json()["max"] == 50 and r.json()["tz"] in ("GMT", "BST"), "a viewer may look")
check(eye.post("/api/uptime/maintenance", json={"title": "x", "kind": "now"}).status_code == 403, "but not add")
r = boss.post("/api/uptime/maintenance", json={"title": "Reboot", "kind": "now", "minutes": 15, "monitors": ["aaaaaaaaaaa2"]})
j = r.json()
check(r.status_code == 200 and j["active"] and j["names"] == ["DB"] and not j["all"] and 895 <= j["until"] - time.time() <= 901, f"an administrator: now for 15 minutes {j}")
wid = j["id"]
r = boss.post("/api/uptime/maintenance", json={"title": "Sunday", "kind": "weekly", "days": [6], "at": "03:00", "minutes": 60})
check(r.status_code == 200 and r.json()["every"] == "Sun at 03:00 for 1 h" and r.json()["all"] and r.json()["next"], f"weekly, all monitors {r.json()}")
wk_id = r.json()["id"]
check(boss.post("/api/uptime/maintenance", json={"title": "x", "kind": "weekly", "days": [9], "at": "03:00"}).status_code == 400, "a bad day: 400")
L = boss.get("/api/uptime").json()
check(next(m for m in L["monitors"] if m["id"] == "aaaaaaaaaaa2")["status"] == "maintenance" and L["count"]["maintenance"] == 1, "the list counts it")
um.windows[wid] = {**um.windows.get(wid), "start": um.windows.get(wid)["start"] - 300}
h = boss.get("/api/uptime/aaaaaaaaaaa2/history?rng=1h").json()
check(len(h["maintenance"]) == 1 and h["maintenance"][0][1] >= h["end"] - 2 and "start" in h and "end" in h, f"the history has its band, up to now {h['maintenance']}")
s = boss.get("/api/uptime/series?rng=1h").json()
check(next(m for m in s["monitors"] if m["id"] == "aaaaaaaaaaa2")["status"] == "maintenance", "the Dashboard sees it too")
check(eye.post(f"/api/uptime/maintenance/{wid}/end").status_code == 403, "a viewer cannot end it")
r = boss.post(f"/api/uptime/maintenance/{wid}/end")
check(r.status_code == 200 and not r.json()["active"] and r.json()["over"] and um.active_for("aaaaaaaaaaa2") is None, "End now")
check(boss.post(f"/api/uptime/maintenance/{wid}/end").status_code == 409, "it is not on any more: 409")
check(boss.post(f"/api/uptime/maintenance/{wk_id}/end").status_code == 409 or um.current(um.windows.get(wk_id)), "a weekly one that is not on: 409")
# End now on a weekly window ends only this time
cur = int(time.time())
um.windows[wk_id] = {**um.windows.get(wk_id), "days": list(range(7)), "at": time.strftime("%H:%M", time.localtime(cur - 120)), "minutes": 60}
check(um.current(um.windows.get(wk_id)) is not None, "weekly: on now")
r = boss.post(f"/api/uptime/maintenance/{wk_id}/end")
w = um.windows.get(wk_id)
check(r.status_code == 200 and not r.json()["active"] and len(w["cut"]) == 1 and r.json()["next"] and r.json()["next"][0] > cur + 80000, f"weekly: only this time ends, tomorrow's stays {r.json()['next']}")
check(boss.delete(f"/api/uptime/maintenance/{wk_id}").json() == {"ok": True} and um.windows.get(wk_id) is None, "removed")
check(boss.delete("/api/uptime/maintenance/nothing").status_code == 400 and boss.delete("/api/uptime/maintenance/ffffffffffff").status_code == 404, "bad and unknown ids")
[um.windows.pop(k) for k, _ in um.windows.items()]
for i in range(50):
    um.windows[f"{i:012x}"] = {"title": "x", "kind": "once", "start": now + 3600, "end": now + 7200, "monitors": []}
check(boss.post("/api/uptime/maintenance", json={"title": "y", "kind": "now"}).status_code == 400, "at most 50")
[um.windows.pop(k) for k, _ in um.windows.items()]
um.windows["000000000009"] = {"title": "Old", "kind": "once", "start": now - 40 * 86400, "end": now - 39 * 86400, "monitors": []}
boss.get("/api/uptime/maintenance")
check(um.windows.get("000000000009") is None, "windows over for a month are cleared away")
check(boss.post("/api/uptime/pause", json={}).status_code in (400, 404, 405, 422), "the monitors' own routes are untouched")

# ---- the page
js, html = open("static/page/uptime.js").read(), open("static/uptime.html").read()
check('"/api/uptime/maintenance"' in js and "/end`" in js and "h.maintenance" in js and 'maintenance: "Maintenance"' in js, "the page: list, end, remove, the chart's bands, the status")
check('id="madd"' in html and 'id="mform"' in html and '<option value="weekly">' in html and "b-maintenance" in html, "Schedule maintenance and its form")
check(" uptimemaint " in open("packaging/build.sh").read() and "app.include_router(uptimemaint.router)" in open("app.py").read(), "packaged and served")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
