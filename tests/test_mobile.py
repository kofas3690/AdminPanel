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
# ---- pairing
r = start(boss, "wrong"); assert r.status_code == 401
r = start(boss, "Boss!pass123", name="bad<name>"); assert r.status_code == 422
r = start(boss, "Boss!pass123"); assert r.status_code == 200, r.text; j = r.json()
assert re.fullmatch(r"[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}", j["code"]) and j["fingerprint"] == fp.upper() and len(j["qr"]) > 20
pl = json.loads(j["payload"]); assert pl["v"] == 1 and pl["host"] == "testserver" and pl["fp"] == fp.upper() and pl["code"] == j["code"]
assert pair("AAAA-BBBB-CCCC").status_code == 401
r = pair(j["code"].lower()); assert r.status_code == 200, r.text; tok = r.json()["token"]; assert r.json()["role"] == "admin" and r.json()["user"] == "boss"
assert pair(j["code"]).status_code == 401                                              # single use
assert tok not in open(os.path.join(d, "phones.json")).read() and "hash" in open(os.path.join(d, "phones.json")).read()
assert oct(os.stat(os.path.join(d, "phones.json")).st_mode & 0o777) == "0o600"
# ---- what the token can do
P = phone_client(tok)
assert P.get("/api/me").json()["user"] == "boss"
s = P.get("/api/mobile/summary"); assert s.status_code == 200, s.text; sj = s.json()
assert sj["role"] == "admin" and sj["phone"]["read_only"] is False and "cpu_percent" in sj and "alerts" in sj and sj["hostname"]
assert P.get("/api/alerts").status_code == 200 and P.get("/api/units").status_code in (200, 500, 502)
for path in ("/api/terminal/ws", "/api/fs/accounts", "/api/auditlog", "/api/ipallow", "/api/panel/admins", "/api/security/status"):
    r = P.get(path); assert r.status_code == 403 and "phone" in r.json()["detail"] or r.status_code == 403, (path, r.status_code)
for path in ("/api/users/create", "/api/power/reboot", "/api/firewall/enable", "/api/processes/signal", "/api/backup/delete", "/api/panel/password"):
    r = P.post(path, json={}); assert r.status_code == 403 and "phone app" in r.json()["detail"], (path, r.status_code, r.text)
assert P.post("/api/mobile/pair/start", json={}).status_code == 403                    # a phone cannot pair more phones
assert P.post("/api/units/action", json={"unit": "nginx.service", "action": "restart"}).status_code != 403      # allowed action (the helper may be absent)
assert P.post("/api/backup/start").status_code != 403
# ---- bad tokens, cookies and mixtures
assert phone_client("nonsense").get("/api/me").status_code == 401
assert TestClient(app, client=("198.51.100.9", 1)).get("/api/mobile/summary").status_code == 401
mix = phone_client("garbage"); mix.cookies.set("session", boss.cookies.get("session"))
assert mix.get("/api/auditlog").status_code == 200                                      # a valid browser session still behaves as one
# ---- read-only phone
j2 = start(boss, "Boss!pass123", name="Tablet", ro=True).json(); r = pair(j2["code"]); assert r.json()["role"] == "viewer"
R = phone_client(r.json()["token"]); assert R.get("/api/mobile/summary").json()["role"] == "viewer"
r = R.post("/api/units/action", json={"unit": "x.service", "action": "restart"}); assert r.status_code == 403 and "read-only" in r.json()["detail"], r.text
assert R.get("/api/alerts").status_code == 200
# ---- operator and viewer people can pair their own phones, and keep their own limits
jo = start(ops, "Ops!pass1234", name="Ops phone").json(); O = phone_client(pair(jo["code"]).json()["token"])
assert O.post("/api/units/action", json={"unit": "x.service", "action": "restart"}).status_code != 403
r = O.post("/api/firewall/enable"); assert r.status_code == 403
assert O.get("/api/mobile/phones").json()["phones"][0]["name"] == "Ops phone" and len(O.get("/api/mobile/phones").json()["phones"]) == 1
jv = start(eye, "Eye!pass1234", name="Eye phone").json(); V = phone_client(pair(jv["code"]).json()["token"])
assert V.post("/api/units/action", json={"unit": "x.service", "action": "restart"}).status_code == 403
# ---- listing and revoking
lst = boss.get("/api/mobile/phones").json(); assert lst["all"] is True and {p["name"] for p in lst["phones"]} >= {"Pixel", "Tablet", "Ops phone", "Eye phone"}
pid = [p for p in lst["phones"] if p["name"] == "Tablet"][0]["id"]
assert ops.delete(f"/api/mobile/phones/{pid}").status_code == 404                       # not theirs
assert boss.delete(f"/api/mobile/phones/{pid}").status_code == 200 and R.get("/api/me").status_code == 401   # dead at once
me = P.get("/api/mobile/phones").json(); assert me["all"] is False and [p["name"] for p in me["phones"]] == ["Pixel"] and me["phones"][0]["current"]
assert P.post("/api/mobile/unpair").status_code == 200 and P.get("/api/me").status_code == 401
assert boss.post("/api/mobile/unpair").status_code == 400
# ---- limits on pairing
for i in range(5):
    jj = start(boss, "Boss!pass123", name=f"p{i}").json(); assert pair(jj["code"]).status_code == 200
assert start(boss, "Boss!pass123", name="one too many").status_code == 400
# ---- rate limit on wrong codes
for i in range(5): assert pair(f"ZZZZ-ZZZZ-ZZ{i}2", ip="192.0.2.50").status_code == 401
assert pair(jv["code"], ip="192.0.2.50").status_code == 429
# ---- expiry of a code, idle expiry of a phone
auth.failures.clear() if hasattr(auth.failures, "clear") else None
for ph_ in list(boss.get("/api/mobile/phones").json()["phones"]): boss.delete(f"/api/mobile/phones/{ph_['id']}")
jx = start(boss, "Boss!pass123", name="Late").json()
for v in mobile.codes.values(): v["exp"] = time.time() - 1
assert pair(jx["code"], ip="192.0.2.60").status_code == 401
jy = start(boss, "Boss!pass123", name="Idle").json(); ty = pair(jy["code"], ip="192.0.2.61").json()["token"]
data = json.load(open(mobile.FILE)); pid = list(data["phones"])[0]
data["phones"][pid]["created"] = data["phones"][pid]["last_seen"] = int(time.time() - 91 * 86400); mobile.seen.clear(); json.dump(data, open(mobile.FILE, "w"))
assert phone_client(ty).get("/api/me").status_code == 401
# ---- removing or demoting a person acts on their phones at once
jo = start(ops, "Ops!pass1234", name="Ops2").json(); O = phone_client(pair(jo["code"], ip="192.0.2.62").json()["token"])
S = {"password": "Boss!pass123", "code": "123456"}
assert O.get("/api/me").status_code == 200
assert boss.post("/api/panel/admins/role", json={**S, "name": "ops", "role": "viewer"}).status_code == 200
assert O.post("/api/units/action", json={"unit": "x.service", "action": "restart"}).status_code == 403                 # demoted phone, immediately
assert boss.post("/api/panel/admins/remove", json={**S, "name": "ops"}).status_code == 200
assert O.get("/api/me").status_code == 401 and not any(p["user"] == "ops" for p in json.load(open(mobile.FILE))["phones"].values())
# ---- the address allow-list covers phones too
jz = start(boss, "Boss!pass123", name="Z").json(); Z = phone_client(pair(jz["code"], ip="192.0.2.63").json()["token"], ip="192.0.2.63")
assert Z.get("/api/me").status_code == 200
assert boss.put("/api/ipallow", json={**S, "enabled": True, "entries": ["203.0.113.0/24"]}).status_code == 200
assert Z.get("/api/me").status_code == 403
os.remove(ipallow.FILE)
# ---- secrets never reach the audit log
log = open(os.path.join(d, "audit.log")).read()
for w in (tok, ty, j["code"], j2["code"], jz["code"], j["code"].replace("-", "")): assert w not in log, w
ev = {json.loads(l)["event"] for l in log.splitlines()}
for e in ("phone_pair_started", "phone_paired", "phone_pair_failed", "phone_revoked", "role_denied"): assert e in ev, e
# ---- 6.3.1: https-only QR, phone address override, no inline handlers (CSP)
auth.failures.clear() if hasattr(auth.failures, "clear") else None
for ph_ in list(boss.get("/api/mobile/phones").json()["phones"]): boss.delete(f"/api/mobile/phones/{ph_['id']}")
plain = TestClient(app, base_url="http://testserver", client=("203.0.113.7", 4444)); plain.headers.update({"Cookie": "session=" + boss.cookies.get("session")})
assert plain.get("/api/me").status_code == 200
r = plain.post("/api/mobile/pair/start", json={**S, "name": "Plain"}); assert r.status_code == 400 and "https" in r.json()["detail"], r.text
r = plain.post("/api/mobile/pair/start", json={**S, "name": "Plain", "address": "localhost:8443"}); assert r.status_code == 200, r.text
assert json.loads(r.json()["payload"])["host"] == "localhost:8443" and r.json()["host"] == "localhost:8443"
r = start(boss, "Boss!pass123", name="Addr"); assert json.loads(r.json()["payload"])["host"] == "testserver"
for bad in ("https://x", "a/b", "x y", "a;b", "é"):
    r = plain.post("/api/mobile/pair/start", json={**S, "name": "B", "address": bad}); assert r.status_code == 400, (bad, r.status_code)
import glob
for f in glob.glob("static/*.html"):
    src = open(f).read()
    assert not re.search(r"<[^>]+\son[a-z]+\s*=", src, re.I), f + " has an inline event handler, which the panel's CSP blocks"
    assert "javascript:" not in src.lower(), f
print("MOBILE OK")
