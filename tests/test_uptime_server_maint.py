"""7.9.51: the two maintenances joined. While a whole-server maintenance window that holds alerts is on (the phone's,
mobilemaint.py, 6.8.0), every uptime monitor is in maintenance: not checked, no down alert, a band in its history. The
Uptime page and the phone's Uptime list show it, and it can be ended (or cancelled before it starts) from there."""
import os, sys, tempfile, json
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
from app import app
def web(u, p, ip="203.0.113.7"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text; return c
boss, ops, eye = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234")
def phone_client(token, ip="198.51.100.9"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 5555)); c.headers.update({"Authorization": "Bearer " + token}); return c
def mk(c, pw, ro=False, name="Pixel"):
    j = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": name, "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel 8"}).json()["token"]
    return phone_client(t)
import fixturesave
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    fixturesave.save(FIX, name, r)
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)




import time
import uptime, uptimemaint as um, mobilemaint as mm
WEB, DB = "aaaaaaaaaaa1", "bbbbbbbbbbb2"
base = dict(interval=60, timeout=2, retries=1, keyword="", ignore_tls=False, cert_days=0, paused=False)
uptime.monitors[WEB] = dict(base, name="Nextcloud", kind="http", target="http://127.0.0.1:9/")
uptime.monitors[DB] = dict(base, name="Postgres", kind="tcp", target="127.0.0.1:9")
now = int(time.time())
def window(start, end, mute=1, reason="Kernel update", ended=None):
    return mm.q("INSERT INTO maint (start, end, reason, mute, owner, created, ended) VALUES (?,?,?,?,?,?,?) RETURNING id", (start, end, reason, mute, "boss", now, ended))[0][0]

# a server window that does not hold alerts does not count
n0 = window(now - 600, now + 600, mute=0)
check(um.active_for(WEB, now) is None, "a window that holds no alerts: monitors are checked")
mm.q("UPDATE maint SET ended=? WHERE id=?", (now - 1, n0))
# one that holds them covers every monitor
n1 = window(now - 300, now + 1500)
a = um.active_for(DB, now)
check(a and a[0] == um.server_id(n1) and a[0].startswith("fffff") and len(a[0]) == 12 and a[2] == now + 1500 and a[1]["title"] == "Whole server: Kernel update",
      f"every monitor is in it: {a}")
check(um.server_number(a[0]) == n1 and um.server_number("aaaaaaaaaaa1") is None and um.server_number("fffffzzzzzzz") is None, "its id, both ways")
uptime._state.clear()
ids = [m for m, _ in uptime.due(now)]
check(ids == [], "nothing is checked")
v = uptime.view(DB, uptime.monitors.get(DB), now)
check(v["status"] == "maintenance" and v["maintenance"]["title"] == "Whole server: Kernel update", "status maintenance, named")
uptime._state[DB] = {"status": "down", "since": now - 900, "msg": "refused"}
check(not [x for x in uptime.alerts() if x["id"].startswith("uptime-down")], "no down alert")
p = um.periods(WEB, now - 3600, now + 3600)
check(p == [[now - 300, now + 1500]], f"a band in every monitor's history: {p}")
# the uptime window and the server window together: merged, the later end wins
um.windows["0000000000a1"] = {"title": "Web move", "kind": "once", "start": now - 900, "end": now + 3000, "monitors": [WEB]}
check(um.active_for(WEB, now)[0] == "0000000000a1" and um.periods(WEB, now - 3600, now + 3600) == [[now - 900, now + 3000]], "with an uptime window too: the one ending later")
um.windows.pop("0000000000a1")
check(all(not um.new_id().startswith("fffff") for _ in range(2000)), "a new uptime window's id never looks like a server window's")

# the Uptime page
r = eye.get("/api/uptime/maintenance").json()
sv = [w for w in r["windows"] if w.get("server")]
check(len(sv) == 1 and sv[0]["id"] == um.server_id(n1) and sv[0]["active"] and sv[0]["all"] and sv[0]["until"] == now + 1500 and "every alert is held" in sv[0]["every"],
      f"listed on the Uptime page: {sv}")
n2 = window(now + 7200, now + 9000, reason="")
sv = [w for w in eye.get("/api/uptime/maintenance").json()["windows"] if w.get("server")]
check([w["id"] for w in sv] == [um.server_id(n1), um.server_id(n2)] and sv[1]["next"] == [now + 7200, now + 9000] and sv[1]["title"] == "Whole server", "a planned one too")
check(eye.post(f"/api/uptime/maintenance/{um.server_id(n1)}/end").status_code == 403, "a viewer cannot end it")
check(boss.delete(f"/api/uptime/maintenance/{um.server_id(n1)}").status_code == 409, "it is ended, not removed")
r = boss.post(f"/api/uptime/maintenance/{um.server_id(n2)}/end")
check(r.status_code == 200 and mm.state_of(mm.get(n2), int(time.time())) == "cancelled", "a planned one is cancelled")
r = boss.post(f"/api/uptime/maintenance/{um.server_id(n1)}/end")
check(r.status_code == 200 and r.json()["over"] and mm.state_of(mm.get(n1), int(time.time())) == "done" and um.active_for(WEB) is None, "End now, from the web: the phone's window ends")
check(boss.post(f"/api/uptime/maintenance/{um.server_id(n1)}/end").status_code == 409 and boss.post("/api/uptime/maintenance/fffff9999999/end").status_code == 404, "again: 409; unknown: 404")
check(mm.active() is None, "the phone's maintenance sees it ended")

# the phone
boss_ph, eye_ph = mk(boss, "Boss!pass123"), mk(eye, "Eye!pass1234")
n3 = window(int(time.time()) - 60, int(time.time()) + 900)
d = eye_ph.get("/api/mobile/v1/uptime").json()["data"]
check(all(m["maintenance"] and m["maintenance"]["id"] == um.server_id(n3) and m["status"] == "paused" for m in d["monitors"]), "the phone's monitors: in it")
L = eye_ph.get("/api/mobile/v1/uptime/maintenance").json()["data"]["windows"]
check(L[0]["server"] is True and L[0]["id"] == um.server_id(n3) and L[0]["active"], "the phone's list: the server window, marked")
check(eye_ph.post(f"/api/mobile/v1/uptime/maintenance/{um.server_id(n3)}/end", headers={"Idempotency-Key": "s-end-000000001"}).status_code == 403, "a viewer's phone: 403")
r = boss_ph.post(f"/api/mobile/v1/uptime/maintenance/{um.server_id(n3)}/end", headers={"Idempotency-Key": "s-end-000000002"})
check(r.status_code == 200 and r.json()["data"]["over"] and mm.active() is None, "ended from the phone's Uptime list")
r2 = boss_ph.post(f"/api/mobile/v1/uptime/maintenance/{um.server_id(n3)}/end", headers={"Idempotency-Key": "s-end-000000002"})
check(r2.status_code == 200, "the same key again: the same answer, not a 409")
js = open("static/page/uptime.js").read()
check("w.server" in js and '"Cancel"' in js, "the page: Cancel for a planned one, no Remove")
print("\n".join(fails) if fails else "ALL OK")
raise SystemExit(1 if fails else 0)
