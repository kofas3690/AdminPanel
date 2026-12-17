"""7.9.41: uptime monitors (Uptime page), in the manner of Uptime Kuma: a website (status, keyword, certificate), a TCP port,
ping, a container or a service, checked every so often, each check a heartbeat kept 30 days; up, failing (within its
retries), down; uptime over 24 hours, 7 and 30 days; response-time history; a monitor that is down is a critical alert.
Real checks against a small web server here, stand-ins for ping, Docker and systemctl."""
import http.server, json, os, socket, subprocess, sys, tempfile, threading, time, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import uptime, store
from fastapi import HTTPException

# ---- a small web server
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/ok":
            self.send_response(200); self.end_headers(); self.wfile.write(b"<h1>hello world</h1>")
        elif self.path == "/fail":
            self.send_response(503); self.end_headers(); self.wfile.write(b"down for maintenance")
        elif self.path == "/to-ok":
            self.send_response(302); self.send_header("Location", "/ok"); self.end_headers()
        elif self.path == "/to-ftp":
            self.send_response(302); self.send_header("Location", "ftp://127.0.0.1/x"); self.end_headers()
        elif self.path == "/slow":
            time.sleep(2.5); self.send_response(200); self.end_headers()
        else:
            self.send_response(404); self.end_headers()
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
s = socket.socket(); s.bind(("127.0.0.1", 0)); CLOSED = s.getsockname()[1]; s.close()
U = f"http://127.0.0.1:{PORT}"

def M(**k):
    base = dict(name="Test", kind="http", target=U + "/ok", interval=60, timeout=2, retries=1, keyword="", ignore_tls=False, cert_days=14)
    base.update(k)
    return uptime.clean(uptime.Monitor(**base))

# ---- what a monitor may be
for k, bad, why in (("http", "ftp://x/y", "starts with http"), ("http", "https://user:pw@example.com/", "no user name or password"),
                    ("http", "https://exa mple.com/", "space"), ("http", "https://-x.com/", "host"), ("http", "http://example.com:99999/", "port"),
                    ("tcp", "example.com", "host:port"), ("tcp", "example.com:0", "host:port"), ("tcp", "-o:22", "host:port"),
                    ("ping", "-c", "host name"), ("ping", "a;b", "host name"), ("container", "../x", "container's name"),
                    ("service", "x y", "space"), ("service", "../../x", "unit name")):
    try:
        M(kind=k, target=bad); check(False, f"refused: {k} {bad}")
    except HTTPException as e:
        check(e.status_code == 400 and why in e.detail, f"refused: {k} {bad}: {e.detail}")
try:
    M(kind="tcp", target="db:5432", keyword="x"); check(False, "keyword on tcp")
except HTTPException as e:
    check("web address only" in e.detail, "a keyword is for a web address only")
check(M(kind="service", target="nginx")["target"] == "nginx.service", "a service without .service gets it")
check(M(kind="tcp", target="[2001:db8::1]:22")["target"] == "[2001:db8::1]:22" and M(kind="ping", target="2001:db8::1")["target"] == "2001:db8::1", "IPv6")
x = M(kind="tcp", target="db:5432", ignore_tls=True, cert_days=30)
check(x["ignore_tls"] is False and x["cert_days"] == 0, "certificate settings only for a website")
check(M(name="  My   site ")["name"] == "My site", "the name is tidied")

# ---- the checks, for real against the web server
ok, ms, msg = uptime.check_http(M())[:3]
check(ok and ms is not None and msg == "Status 200", f"200: up, with its time: {ok} {ms} {msg}")
ok, _, msg = uptime.check_http(M(target=U + "/fail"))[:3]
check(not ok and msg == "It answered with status 503", f"503: down: {msg}")
check(uptime.check_http(M(target=U + "/to-ok"))[0], "a redirect is followed")
ok, _, msg = uptime.check_http(M(target=U + "/to-ftp"))[:3]
check(not ok and "not http or https" in msg, f"a redirect to ftp is not followed, and counts as down: {msg}")
check(uptime.check_http(M(keyword="hello"))[0], "the keyword is there")
ok, _, msg = uptime.check_http(M(keyword="goodbye"))[:3]
check(not ok and 'does not contain "goodbye"' in msg, f"the keyword is missing: {msg}")
ok, _, msg = uptime.check_http(M(target=U + "/slow", timeout=1))[:3]
check(not ok and ("in time" in msg or "within" in msg), f"too slow: {msg}")
ok, _, msg = uptime.check_http(M(target=f"http://127.0.0.1:{CLOSED}/"))[:3]
check(not ok and "refused" in msg, f"nothing listening: {msg}")
ok, _, msg = uptime.check_http(M(target="http://no-such-host.invalid/"))[:3]
check(not ok and ("DNS" in msg or "resolve" in msg or msg), f"a name that does not resolve: {msg}")
ok, ms, msg = uptime.check_tcp(M(kind="tcp", target=f"127.0.0.1:{PORT}"))[:3]
check(ok and ms is not None and msg == f"Port {PORT} is open", "tcp: open")
ok, _, msg = uptime.check_tcp(M(kind="tcp", target=f"127.0.0.1:{CLOSED}"))[:3]
check(not ok and msg == "Connection refused", f"tcp: refused: {msg}")

# ping: a stand-in for the ping program
fake = os.path.join(d, "ping")
open(fake, "w").write('#!/bin/sh\nfor a; do h="$a"; done\nif [ "$h" = "192.0.2.1" ]; then echo "PING 192.0.2.1"; echo "64 bytes from 192.0.2.1: icmp_seq=1 ttl=64 time=12.3 ms"; exit 0; fi\n'
                     'echo "PING $h"; echo "1 packets transmitted, 0 received, 100% packet loss" >&2; exit 1\n')
os.chmod(fake, 0o755); uptime.PING = fake
check(uptime.check_ping(M(kind="ping", target="192.0.2.1"))[:2] == (True, 12.3), "ping: answers, 12.3 ms")
ok, _, msg = uptime.check_ping(M(kind="ping", target="192.0.2.9"))[:3]
check(not ok and "packet loss" in msg, f"ping: no answer: {msg}")
uptime.PING = "/no/such/ping"
check("not installed" in uptime.check_ping(M(kind="ping", target="192.0.2.1"))[2], "ping missing: says which package")

# container: a stand-in for the Docker helper
import containers
CTRS = [{"name": "jellyfin", "state": "running", "health": "healthy"}, {"name": "web", "state": "exited", "status": "Exited (1) 3 minutes ago"},
        {"name": "db", "state": "running", "health": "unhealthy"}]
containers.run = lambda *a, timeout=60: types.SimpleNamespace(stdout=json.dumps({"containers": CTRS}))
check(uptime.check_container(M(kind="container", target="jellyfin"))[:3] == (True, None, "Running, healthy"), "a running container")
check(uptime.check_container(M(kind="container", target="web"))[2] == "It is exited (Exited (1) 3 minutes ago)", "a stopped one")
check("unhealthy" in uptime.check_container(M(kind="container", target="db"))[2], "an unhealthy one")
check(uptime.check_container(M(kind="container", target="nope"))[2] == "There is no container of that name", "none of that name")

# service: a stand-in for systemctl
real_run = uptime.subprocess.run
def sysctl(args, **k):
    return types.SimpleNamespace(returncode=0 if args[-1] == "nginx.service" else 3, stdout="active\n" if args[-1] == "nginx.service" else "failed\n", stderr="")
uptime.subprocess.run = sysctl
check(uptime.check_service(M(kind="service", target="nginx"))[:3] == (True, None, "Active"), "an active service")
check(uptime.check_service(M(kind="service", target="x.service"))[:3] == (False, None, "It is failed"), "a failed one")
uptime.subprocess.run = real_run

# ---- heartbeats, states, retries
t = 1_800_000_000
m = M(target=f"http://127.0.0.1:{CLOSED}/", retries=1)
uptime.monitors["aaaaaaaaaaaa"] = dict(m, paused=False)
st = uptime.run_check("aaaaaaaaaaaa", m, now=t)
check(st["status"] == "pending" and st["since"] == t, "the first failure: failing, not down yet (retries 1)")
st = uptime.run_check("aaaaaaaaaaaa", m, now=t + 60)
check(st["status"] == "down" and st["since"] == t, "the second: down, since the first failure")
check([a["id"] for a in uptime.alerts()] == ["uptime-down:aaaaaaaaaaaa"] and uptime.alerts()[0]["severity"] == "critical", "down is a critical alert")
m2 = dict(m, target=U + "/ok")
st = uptime.run_check("aaaaaaaaaaaa", m2, now=t + 120)
check(st["status"] == "up" and st["since"] == t + 120 and st["fails"] == 0, "up again")
check(uptime.alerts() == [], "the alert clears")
for i in range(7):
    uptime.run_check("aaaaaaaaaaaa", m2, now=t + 180 + 60 * i)
v = uptime.view("aaaaaaaaaaaa", uptime.monitors.get("aaaaaaaaaaaa"), now=t + 600)
check(v["up24"] == 80.0 and v["avg24"] is not None and len(v["beats"]) == 10 and v["beats"][0]["ok"] is False, f"uptime 8 of 10: {v['up24']}")
h = uptime.history("aaaaaaaaaaaa", 3600, now=t + 600)
check(h["step"] == 60 and sum(p["n"] for p in h["points"]) == 10 and h["points"][0]["ok"] == 0 and h["points"][-1]["ok"] == 1, "the history, by minute")
st = uptime.run_check("aaaaaaaaaaaa", dict(m, retries=0), now=t + 700)
check(st["status"] == "down", "retries 0: down at once")

# a check that breaks does not stop the others
uptime.CHECKS["ping"], keep = (lambda m: 1 / 0), uptime.CHECKS["ping"]
st = uptime.run_check("bbbbbbbbbbbb", M(kind="ping", target="192.0.2.1", retries=0), now=t)
check(st["status"] == "down" and "The check failed" in st["msg"], "a broken check: down, with why")
uptime.CHECKS["ping"] = keep

# certificate: expires soon is a warning, expired critical
with uptime._lock:
    uptime._state["aaaaaaaaaaaa"].update(status="up", cert_days=5)
uptime.monitors["aaaaaaaaaaaa"] = dict(m2, target="https://example.com/", paused=False)
a = uptime.alerts()
check([x["id"] for x in a] == ["uptime-cert:aaaaaaaaaaaa"] and a[0]["severity"] == "warning" and "expires in 5 days" in a[0]["title"], f"5 days: a warning: {a}")
with uptime._lock:
    uptime._state["aaaaaaaaaaaa"]["cert_days"] = -1
check(uptime.alerts()[0]["severity"] == "critical" and "has expired" in uptime.alerts()[0]["title"], "expired: critical")
uptime.monitors["aaaaaaaaaaaa"] = dict(uptime.monitors.get("aaaaaaaaaaaa"), paused=True)
check(uptime.alerts() == [], "paused: no alerts")

# due: paused, not yet, already running
uptime.monitors["aaaaaaaaaaaa"] = dict(m2, paused=False)
with uptime._lock:
    uptime._state["aaaaaaaaaaaa"].update(last=t, running=False)
check([i for i, _ in uptime.due(now=t + 30) if i == "aaaaaaaaaaaa"] == [] and [i for i, _ in uptime.due(now=t + 61) if i == "aaaaaaaaaaaa"] == ["aaaaaaaaaaaa"], "due after its interval")
check([i for i, _ in uptime.due(now=t + 200) if i == "aaaaaaaaaaaa"] == [], "not twice while it runs")

# keeping 30 days, and the beats of removed monitors go
uptime.clean_old(now=t + 31 * 86400)
with store._lock:
    n = store._conn.execute("SELECT COUNT(*) FROM uptime_beats").fetchone()[0]
check(n == 0, f"older than 30 days: gone ({n})")
uptime.monitors.pop("aaaaaaaaaaaa"); uptime._state.clear()

# ---- the API and who may use it
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth, roles
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
def login(u, p, ip):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, op, eye = login("boss", "Boss!pass123", "203.0.113.7"), login("op", "Op!pass12345", "203.0.113.8"), login("eye", "Eye!pass1234", "203.0.113.9")
body = {"name": "Panel web", "kind": "http", "target": U + "/ok", "interval": 30, "timeout": 2, "retries": 1, "keyword": "hello", "ignore_tls": False, "cert_days": 14}
check(op.post("/api/uptime", json=body).status_code == 403 and eye.post("/api/uptime", json=body).status_code == 403, "operators and viewers cannot add")
r = boss.post("/api/uptime", json=body); mid = r.json().get("id", "")
check(r.status_code == 200 and r.json()["status"] == "waiting" and len(mid) == 12, f"added: {r.text[:200]}")
check(boss.post("/api/uptime", json=dict(body, interval=5)).status_code == 422, "an interval under 20 s: 422")
r = boss.post(f"/api/uptime/{mid}/check"); v = r.json()
check(r.status_code == 200 and v["status"] == "up" and v["msg"] == "Status 200" and v["up24"] == 100.0 and len(v["beats"]) == 1, f"check now: {r.text[:300]}")
check(op.post(f"/api/uptime/{mid}/check").status_code == 403, "an operator cannot check now")
j = eye.get("/api/uptime").json()
check(j["count"]["up"] == 1 and j["monitors"][0]["name"] == "Panel web" and j["keep_days"] == 30, "a viewer sees the list")
check(eye.get(f"/api/uptime/{mid}/history?rng=24h").status_code == 200 and eye.get(f"/api/uptime/{mid}/history?rng=2y").status_code == 400, "the history; a bad range: 400")
r = boss.put(f"/api/uptime/{mid}", json=dict(body, keyword="goodbye"))
check(r.status_code == 200 and r.json()["keyword"] == "goodbye", "changed")
check(boss.post(f"/api/uptime/{mid}/check").json()["status"] == "pending", "now the keyword is missing: failing")
r = boss.post(f"/api/uptime/{mid}/pause", json={"paused": True})
check(r.json()["status"] == "paused" and r.json()["paused"] is True and [i for i, _ in uptime.due(now=time.time() + 9999)] == [], "paused: not due")
check(boss.post(f"/api/uptime/{mid}/pause", json={"paused": False}).json()["paused"] is False, "resumed")
check(boss.get("/api/uptime/zzz/history").status_code == 400 and boss.delete("/api/uptime/" + "f" * 12).status_code == 404, "unknown monitor: 400 or 404")
check(op.delete(f"/api/uptime/{mid}").status_code == 403, "an operator cannot remove")
check(boss.delete(f"/api/uptime/{mid}").status_code == 200 and eye.get("/api/uptime").json()["monitors"] == [], "removed")
with store._lock:
    check(store._conn.execute("SELECT COUNT(*) FROM uptime_beats WHERE mid=?", (mid,)).fetchone()[0] == 0, "its heartbeats went with it")
import audit as A
ev = [x["event"] for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event", "").startswith("uptime_")]
check(ev == ["uptime_add", "uptime_change", "uptime_pause", "uptime_resume", "uptime_remove"], f"audited: {ev}")

# ---- wired in
src = {f: open(f).read() for f in ("app.py", "alerts.py", "static/shell.js", "static/uptime.html", "static/page/uptime.js", "roles.py")}
check("uptime.start()" in src["app.py"] and "app.include_router(uptime.router)" in src["app.py"], "the panel starts it")
check("+ uptime_alerts(cfg)" in src["alerts.py"], "its alerts reach the Alerts page, email and chat")
check('["Uptime", "/uptime.html"' in src["static/shell.js"], "in the menu")
check('<script src="/page/uptime.js"></script>' in src["static/uptime.html"] and "function beatsBar" in src["static/page/uptime.js"], "the page")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
srv.shutdown()
raise SystemExit(1 if fails else 0)
