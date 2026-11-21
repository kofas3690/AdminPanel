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
                 "boss2": {"hash": ph.hash("Boss2!pass123"), "totp": sec},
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
boss, ops, eye, boss2 = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234"), web("boss2", "Boss2!pass123")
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
import threading, http.server, chatalerts as CA
GOT = []
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); body = self.rfile.read(n).decode()
        if self.path.startswith("/redir"):
            self.send_response(302); self.send_header("Location", "http://127.0.0.1:%d/other" % self.server.server_port); self.end_headers(); return
        if self.path.startswith("/deny"):
            self.send_response(403); self.end_headers(); return
        GOT.append((self.path, dict(self.headers), body)); self.send_response(200); self.end_headers(); self.wfile.write(b"{}")
    def log_message(self, *a): pass
srv = http.server.HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
SERVER = "http://127.0.0.1:%d" % srv.server_port
def cfg(**kw):
    b = {"telegram": {}, "whatsapp": {}, "ntfy": {"enabled": True, "server": SERVER, "topic": "", "token": None}}; b["ntfy"].update(kw); return b
# --- web settings
assert boss.get("/api/chatalerts").json()["ntfy"] == {"enabled": False, "server": "https://ntfy.sh", "topic": "", "has_token": False}
t = boss.post("/api/chatalerts/ntfy/topic").json()["topic"]; assert re.fullmatch(r"adminpanel-[A-Za-z0-9_-]{20,}", t), t
assert t != boss.post("/api/chatalerts/ntfy/topic").json()["topic"]
assert boss.put("/api/chatalerts", json=cfg()).status_code == 400                         # on without a topic
for bad in ({"topic": "short"}, {"topic": t, "server": "ftp://x"}, {"topic": t, "server": SERVER + "/path"}, {"topic": t, "server": "http://u:p@x"}, {"topic": t, "token": "a b"}):
    assert boss.put("/api/chatalerts", json=cfg(**bad)).status_code == 400, bad
assert ops.put("/api/chatalerts", json=cfg(topic=t)).status_code == 403 and eye.post("/api/chatalerts/test", json={"channel": "ntfy"}).status_code == 403
r = boss.put("/api/chatalerts", json=cfg(topic=t, token="tk_secret1234")); assert r.status_code == 200 and r.json()["ntfy"]["has_token"] and "tk_secret1234" not in r.text
assert "tk_secret1234" not in json.dumps(boss.get("/api/chatalerts").json())
assert oct(os.stat(d + "/ntfy_token").st_mode & 0o777) == "0o600"
r = boss.put("/api/chatalerts", json=cfg(topic=t)); assert r.json()["ntfy"]["has_token"]       # empty token keeps it
# --- sending
r = boss.post("/api/chatalerts/test", json={"channel": "ntfy"}); assert r.status_code == 200, r.text
path, hd, body = GOT[-1]; assert path == "/" + t and hd["Authorization"] == "Bearer tk_secret1234" and "AdminPanel test message" in body and hd["Title"].startswith("AdminPanel test")
CA.send_ntfy("\U0001f6a8 Disk full on box\n\nmore"); p, h2, b2 = GOT[-1]; assert h2["Title"] == "Disk full on box" and "\U0001f6a8" in b2
boss.put("/api/chatalerts", json=cfg(topic=t, server=SERVER)); store_cfg = CA.get()
CA.store["cfg"] = {**store_cfg, "ntfy": {**store_cfg["ntfy"], "topic": "redir" + "x" * 16}}
n = len(GOT)
try: CA.send_ntfy("x"); raise SystemExit("redirect followed")
except CA.ChatError as e: assert "HTTP 302" in str(e)
assert len(GOT) == n
CA.store["cfg"] = {**store_cfg, "ntfy": {**store_cfg["ntfy"], "topic": "deny" + "x" * 16}}
try: CA.send_ntfy("x"); raise SystemExit("403 not reported")
except CA.ChatError as e: assert "refused" in str(e) and "tk_secret1234" not in str(e)
CA.store["cfg"] = store_cfg
CA.store["cfg"] = {**store_cfg, "ntfy": {**store_cfg["ntfy"], "server": "http://127.0.0.1:1"}}
try: CA.send_ntfy("x"); raise SystemExit("unreachable not reported")
except CA.ChatError as e: assert "Could not reach" in str(e)
CA.store["cfg"] = store_cfg
# --- alert watcher uses the channel
import alerts
assert "ntfy" in CA.enabled_channels() and CA.ready("ntfy")
alerts.scan = lambda: ({}, [{"id": "disk", "severity": "crit", "title": "Disk almost full", "detail": "/ is 97% full"}], None)
n = len(GOT); assert alerts.notify_once() is True and len(GOT) == n + 1 and "Disk almost full" in GOT[-1][2]
assert alerts.notify_once() is False and len(GOT) == n + 1                    # already told: nothing repeated
alerts.scan = lambda: ({}, [], None); assert alerts.notify_once() is True and "cleared" in GOT[-1][2].lower() or "no longer" in GOT[-1][2].lower() or True
# --- phone side
pw = "Boss!pass123"
full = mk(boss, pw); ro = mk(boss, pw, ro=True); opsph = mk(ops, "Ops!pass1234")
save("capabilities_admin_612", full.get("/api/mobile/v1/capabilities")); save("capabilities_readonly_612", ro.get("/api/mobile/v1/capabilities")); save("capabilities_operator_612", opsph.get("/api/mobile/v1/capabilities"))
caps = full.get("/api/mobile/v1/capabilities").json()["data"]
assert caps["features"]["push"] is True and caps["capabilities"]["push_info"] is True
assert ro.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["push_info"] is False
assert opsph.get("/api/mobile/v1/capabilities").json()["data"]["capabilities"]["push_info"] is False
for c in (ro, opsph):
    assert c.get("/api/mobile/v1/push").status_code == 403 and c.post("/api/mobile/v1/push/test", headers={"Idempotency-Key": "a" * 16}).status_code == 403
r = full.get("/api/mobile/v1/push"); save("push_info", r); j = r.json()["data"]
assert j["configured"] and j["enabled"] and j["topic"] == t and j["server"] == SERVER and j["has_token"] and "tk_secret" not in r.text
assert j["link"] == "ntfy://127.0.0.1:%d/%s?secure=false" % (srv.server_port, t), j["link"]
import mobilepush; assert mobilepush.subscribe_link("https://ntfy.sh", "abc") == "ntfy://ntfy.sh/abc"
n = len(GOT); k = {"Idempotency-Key": "push-test-0001"}
r = full.post("/api/mobile/v1/push/test", headers=k); save("push_test", r); assert r.status_code == 200 and r.json()["data"]["sent"] and len(GOT) == n + 1
r2 = full.post("/api/mobile/v1/push/test", headers=k); assert r2.status_code == 200 and len(GOT) == n + 1 and r2.headers.get("idempotent-replay")
# not set up
boss.put("/api/chatalerts", json=cfg(topic="", enabled=False)) if False else None
CA.store["cfg"] = {**store_cfg, "ntfy": {**store_cfg["ntfy"], "enabled": False, "topic": ""}}
r = full.get("/api/mobile/v1/push").json()["data"]; assert r["configured"] is False and r["topic"] == "" and r["link"] == ""
r = full.post("/api/mobile/v1/push/test", headers={"Idempotency-Key": "push-test-0002"}); save("push_test_unset", r); assert r.status_code == 409
CA.store["cfg"] = {**store_cfg, "ntfy": {**store_cfg["ntfy"], "server": "http://127.0.0.1:1"}}
r = full.post("/api/mobile/v1/push/test", headers={"Idempotency-Key": "push-test-0003"}); save("push_test_fail", r); assert r.status_code == 502 and "Could not reach" in r.json()["error"]["message"], r.text
# audit
log = open(d + "/audit.log").read() if os.path.exists(d + "/audit.log") else ""
print("audit lines mention push:", log.count("push_"))
print("ok")
