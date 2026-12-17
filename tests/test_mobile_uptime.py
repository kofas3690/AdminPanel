"""7.9.42: uptime monitors on the phone (the Uptime page, 7.9.41). GET /api/mobile/v1/uptime (the list: status, uptime,
last response time, the last 60 heartbeats), /uptime/{id}, /uptime/{id}/history; POST /uptime/{id}/pause and /check
(uptime_manage: administrators on a full phone; Idempotency-Key; audited with the phone). A monitor that is down is the
event uptime_down, opening the uptime screen. Real checks against a small web server here. Fixtures for the app (0.65.0)."""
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


import http.server, socket, threading, time
import uptime, mobileevents, audit as A

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200 if self.path == "/ok" else 503); self.end_headers(); self.wfile.write(b"hello")
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
U = f"http://127.0.0.1:{srv.server_address[1]}"
s = socket.socket(); s.bind(("127.0.0.1", 0)); CLOSED = s.getsockname()[1]; s.close()

WEB, DB, OLD = "aaaaaaaaaaa1", "bbbbbbbbbbb2", "ccccccccccc3"
base = dict(interval=60, timeout=2, retries=1, keyword="", ignore_tls=False, cert_days=14, paused=False)
uptime.monitors[WEB] = dict(base, name="Nextcloud", kind="http", target=U + "/ok")
uptime.monitors[DB] = dict(base, name="Postgres", kind="tcp", target=f"127.0.0.1:{CLOSED}", cert_days=0)
uptime.monitors[OLD] = dict(base, name="Old blog", kind="http", target=U + "/x", paused=True)
t0 = int(time.time()) - 3600
for i in range(55):
    uptime.run_check(WEB, uptime.monitors.get(WEB), now=t0 + 60 * i)
for i in range(3):
    uptime.run_check(DB, uptime.monitors.get(DB), now=t0 + 3000 + 60 * i)

boss_ph, ops_ph, eye_ph, ro_ph = mk(boss, "Boss!pass123"), mk(ops, "Ops!pass1234"), mk(eye, "Eye!pass1234"), mk(boss, "Boss!pass123", ro=True, name="RO")
cap = boss_ph.get("/api/mobile/v1/capabilities").json()["data"]
check(cap["features"]["uptime"] is True and cap["capabilities"]["uptime_manage"] is True, "the feature; an administrator may manage")
for who, c in (("operator", ops_ph), ("viewer", eye_ph), ("look-only phone", ro_ph)):
    check(c.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["uptime_manage"] is False, f"a {who} may not")

r = eye_ph.get("/api/mobile/v1/uptime"); save("uptime_list_7942", r)
d = r.json()["data"]; ms = {m["name"]: m for m in d["monitors"]}
check(r.status_code == 200 and [m["name"] for m in d["monitors"]] == ["Nextcloud", "Old blog", "Postgres"], f"a viewer sees the list, by name: {r.text[:200]}")
check(d["count"] == {"up": 1, "down": 1, "pending": 0, "paused": 1, "waiting": 0} and d["keep_days"] == 30, f"counts: {d['count']}")
w = ms["Nextcloud"]
check(w["status"] == "up" and w["up24"] == 100.0 and len(w["beats"]) == 55 and w["beats"][-1][1] is True and isinstance(w["beats"][-1][2], float)
      and w["msg"] == "Status 200" and w["cert_left"] is None, f"a website, up: {w['status']} {len(w['beats'])}")
p = ms["Postgres"]
check(p["status"] == "down" and p["msg"] == "Connection refused" and p["since"] == t0 + 3000 and p["beats"][-1][1] is False and p["beats"][-1][2] is None,
      "a port, down since its first failure")
check(ms["Old blog"]["status"] == "paused" and ms["Old blog"]["beats"] == [], "paused, never checked")
r = eye_ph.get(f"/api/mobile/v1/uptime/{WEB}"); save("uptime_one_7942", r)
check(r.status_code == 200 and r.json()["data"]["id"] == WEB, "one monitor")
r = eye_ph.get(f"/api/mobile/v1/uptime/{WEB}/history?rng=24h"); save("uptime_history_7942", r)
h = r.json()["data"]
check(h["range"] == "24h" and h["step"] == 360 and sum(x["n"] for x in h["points"]) == 55 and all(x["ok"] == 1 for x in h["points"]), f"its history: {h['step']}")
check(eye_ph.get(f"/api/mobile/v1/uptime/{WEB}/history?rng=1y").status_code == 400, "a bad range: 400")
check(eye_ph.get("/api/mobile/v1/uptime/zzz").status_code == 400 and eye_ph.get("/api/mobile/v1/uptime/" + "d" * 12).status_code == 404, "unknown: 400, 404")

# pause, resume, check now
url = f"/api/mobile/v1/uptime/{DB}"
for who, c in (("operator", ops_ph), ("viewer", eye_ph), ("look-only phone", ro_ph)):
    check(c.post(url + "/pause", json={"paused": True}, headers={"Idempotency-Key": "k-no-0000001"}).status_code == 403
          and c.post(url + "/check", headers={"Idempotency-Key": "k-no-0000002"}).status_code == 403, f"a {who}: 403")
check(boss_ph.post(url + "/pause", json={"paused": True}).status_code == 400, "no Idempotency-Key: 400")
r = boss_ph.post(url + "/pause", json={"paused": True}, headers={"Idempotency-Key": "k-boss-00001"}); save("uptime_pause_7942", r)
check(r.status_code == 200 and r.json()["data"]["status"] == "paused" and uptime.monitors.get(DB)["paused"] is True and uptime.alerts() == [], "paused: no alert")
r2 = boss_ph.post(url + "/pause", json={"paused": True}, headers={"Idempotency-Key": "k-boss-00001"})
check(r2.headers.get("Idempotent-Replay") == "true", "the same key: replayed")
r = boss_ph.post(url + "/pause", json={"paused": False}, headers={"Idempotency-Key": "k-boss-00002"})
check(r.json()["data"]["paused"] is False and r.json()["data"]["status"] == "waiting", "resumed: waiting for its next check")
uptime.monitors[DB] = dict(uptime.monitors.get(DB), target=U.replace("http://", "") )
r = boss_ph.post(url + "/check", headers={"Idempotency-Key": "k-boss-00003"}); save("uptime_check_7942", r)
check(r.status_code == 200 and r.json()["data"]["status"] == "up" and r.json()["data"]["msg"].startswith("Port "), f"check now: {r.text[:200]}")
n = len(uptime.beats(DB, 999))
boss_ph.post(url + "/check", headers={"Idempotency-Key": "k-boss-00003"})
check(len(uptime.beats(DB, 999)) == n, "the same key: not checked twice")
with uptime._lock:
    uptime._state[DB]["running"] = True
check(boss_ph.post(url + "/check", headers={"Idempotency-Key": "k-boss-00004"}).status_code == 409, "already being checked: 409")
with uptime._lock:
    uptime._state[DB]["running"] = False
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event", "").startswith("uptime_")]
check([x["event"] for x in rows] == ["uptime_pause", "uptime_resume"] and all(x.get("phone") for x in rows), f"audited with the phone: {rows}")

# the alert center
check(mobileevents.classify({"kind": "uptime", "id": "uptime-down:" + DB}) == ("uptime_down", "monitor", DB, "uptime", {"id": DB}), "down: opens the uptime screen at it")
check(mobileevents.classify({"kind": "uptime", "id": "uptime-cert:" + WEB})[0] == "uptime_certificate", "a certificate: uptime_certificate")
doc = open("docs/mobile-api-v1.md").read()
check("GET /uptime" in doc and "`uptime_manage`" in doc and "`uptime_down`" in doc, "in the contract")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
srv.shutdown()
raise SystemExit(1 if fails else 0)
