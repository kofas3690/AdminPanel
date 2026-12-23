"""7.9.84: who still uses the panel's old port. Requests that come in on the old port are noted by the roles middleware
(phones, browsers and their user, other AdminPanel servers), shown to administrators only (web and phone), kept on disk,
and forgotten when the old port closes or the panel moves again."""
import json, os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
ST = tempfile.mkdtemp(); os.environ["ADMINPANEL_STATE"] = ST
sys.path.insert(0, os.getcwd())
from pathlib import Path
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, mobile, panelport as PP, fixturesave
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
from app import app
FIX = os.environ.get("FIXDIR")
FF = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0"

def browser(u, p, ip="203.0.113.7"):
    w = TestClient(app, base_url="https://testserver", client=(ip, 4444)); w.headers.update({"User-Agent": FF})
    assert w.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return w
def phone(u, p, name):
    w = browser(u, p)
    j = w.post("/api/mobile/pair/start", json={"password": p, "code": "123456", "name": name, "read_only": False}).json()
    t = TestClient(app, base_url="https://testserver", client=("10.77.0.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=("10.77.0.9", 5555)); c.headers.update({"Authorization": "Bearer " + t}); return c

wb, wo = browser("boss", "Boss!pass123"), browser("ops", "Ops!pass1234", ip="198.51.100.20")
pb = phone("boss", "Boss!pass123", "Kofi's phone")
until = int(time.time()) + 14 * 86400
Path(ST, "port").write_text("9443\n"); Path(ST, "port-old").write_text(f"8443 {until}\n")
PP._oldcache[0] = 0.0
NEW, OLD = {"X-Panel-Port": "9443"}, {"X-Panel-Port": "8443"}

check(wb.get("/api/panelport", headers=NEW).json().get("old_users") == [], "nothing on the old port yet")
wo.get("/api/panelport", headers=OLD); wo.get("/api/panelport", headers=OLD)
pb.get("/api/mobile/v1/summary", headers=OLD)
TestClient(app, base_url="https://testserver", client=("10.77.0.5", 1)).get("/api/health", headers={**OLD, "User-Agent": "adminpanel-fleet"})
TestClient(app, base_url="https://testserver", client=("192.0.2.50", 1)).get("/api/me", headers={**OLD, "User-Agent": FF})
wb.get("/api/panelport", headers=NEW)                                        # the new port is not noted
us = wb.get("/api/panelport", headers=NEW).json()["old_users"]
by = {(u["kind"], u["user"]): u for u in us}
check(len(us) == 4, f"four things used the old port: {[(u['kind'], u['name'], u['user']) for u in us]}")
o = by.get(("browser", "ops"), {})
check(o.get("name") == "Firefox on Windows" and o.get("ip") == "198.51.100.20" and o.get("count") == 2 and not o.get("vpn"), f"a browser, whose, from where, how often: {o}")
p = by.get(("phone", "boss"), {})
check(p.get("name") == "Kofi's phone" and p.get("vpn") is True and p.get("ip") == "10.77.0.9", f"a phone by its name, over the VPN: {p}")
s = by.get(("server", ""), {})
check(s.get("name", "").startswith("Another AdminPanel server") and s.get("vpn"), f"another server's check: {s}")
check(("browser", "") in by, "a browser that is not signed in (a bookmark on the sign-in page)")
check(all(isinstance(u["last"], int) and u["first"] <= u["last"] for u in us) and us[0]["last"] >= us[-1]["last"], "times, most recent first")

check("old_users" not in wo.get("/api/panelport", headers=NEW).json(), "operators do not see who (addresses, other people)")
r = pb.get("/api/mobile/v1/panelport", headers=NEW)
check(len(r.json()["data"].get("old_users", [])) == 4, "an administrator's phone sees the list")
if FIX:
    fixturesave.save(FIX, "panelport_users_784", r)
po = phone("ops", "Ops!pass1234", "Ops phone")
check("old_users" not in po.get("/api/mobile/v1/panelport", headers=NEW).json()["data"], "an operator's phone does not")

PP._users["saved"] = 0
PP.old_users()
saved = json.loads(Path(d, "panelport-old-users.json").read_text())
check(saved["port"] == 8443 and len(saved["seen"]) == 4 and oct(Path(d, "panelport-old-users.json").stat().st_mode & 0o777) == "0o600", "kept on disk, readable by the panel only")
PP._users.update({"loaded": False, "seen": {}, "port": None})
check(len(PP.old_users()) == 4, "read back after a restart")

for i in range(60):
    PP.note({"headers": [(b"x-panel-port", b"8443"), (b"user-agent", f"tool{i}/1".encode())], "client": (f"192.0.2.{i}", 1)}, "", None)
check(len(PP._users["seen"]) == PP.MAX_USERS, f"at most {PP.MAX_USERS} kept: {len(PP._users['seen'])}")
PP.note({"headers": [(b"x-panel-port", b"x")], "client": None}, "", None)
PP.note({"headers": [], "client": ("1.2.3.4", 1)}, "", None)
check(True, "odd requests do not break anything")

Path(ST, "port-old").write_text(f"7443 {until}\n"); PP._oldcache[0] = 0.0
check(PP.old_users() == [], "another old port (a new move) starts empty")
Path(ST, "port-old").write_text(f"8443 {until}\n"); PP._oldcache[0] = 0.0
wo.get("/api/panelport", headers=OLD)
PP.helper = lambda *a, timeout=260: (Path(ST, "port-old").unlink(), {})[1]
r = pb.post("/api/mobile/v1/panelport/close-old", headers={**NEW, "Idempotency-Key": "pport-users-00001"})
check(r.status_code == 200 and r.json()["data"].get("old_users") == [], f"closed from the phone: the list is gone: {r.text[:160]}")
check(json.loads(Path(d, "panelport-old-users.json").read_text())["seen"] == {}, "and forgotten on disk")
html = Path("static/panel.html").read_text(); js = Path("static/page/panel.js").read_text()
check('id="portusers"' in html and "old_users" in js and "in the last 24 hours" in js, "the web page shows it, and the close question counts the last day")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
