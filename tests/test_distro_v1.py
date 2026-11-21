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

import distrologo, pathlib, base64
FIXD = os.environ.get("FIXDIR", d + "/fix")
svg = pathlib.Path(d + "/ubuntu-logo.svg"); svg.write_bytes(b"<svg xmlns='http://www.w3.org/2000/svg' width='4' height='4'/>")
distrologo._cache["t"] = 1e18; distrologo._cache["v"] = {"name": "Ubuntu", "path": svg}
PH = mk(boss, "Boss!pass123")
for nm, c in (("boss", PH), ("viewer", mk(eye, "Eye!pass1234")), ("ro", mk(boss, "Boss!pass123", ro=True))):
    r = c.get("/api/mobile/v1/distro"); assert r.status_code == 200, (nm, r.status_code, r.text)
    j = r.json(); data = j.get("data", j)
    assert data["name"] == "Ubuntu" and data["logo"]["type"] == "image/svg+xml" and base64.b64decode(data["logo"]["data"]).startswith(b"<svg"), j
    if nm == "boss": save("distro", r)
# no logo -> null; too big -> null
distrologo._cache["v"] = {"name": "Debian GNU/Linux", "path": None}
r = PH.get("/api/mobile/v1/distro"); j = r.json(); data = j.get("data", j); assert data["logo"] is None and data["name"].startswith("Debian"); save("distro_none", r)
big = pathlib.Path(d + "/big.png"); big.write_bytes(b"0" * (121 * 1024)); distrologo._cache["v"] = {"name": "Mint", "path": big}
j = PH.get("/api/mobile/v1/distro").json(); assert (j.get("data", j))["logo"] is None
# needs a token: a plain request without one is refused
assert TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).get("/api/mobile/v1/distro").status_code == 401
# the capabilities say the feature exists
caps = PH.get("/api/mobile/v1/capabilities").json(); cd = caps.get("data", caps); assert cd["features"]["distro"] is True
# a logo that colours its shapes with a <style> block is rewritten, so the phone does not draw it black
svg2 = pathlib.Path(d + "/styled.svg"); svg2.write_bytes(b'<svg id="Layer_2" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><defs><style>.cls-1{fill:#e95420;}.cls-2{fill:#fff;}</style></defs><rect class="cls-1" width="32" height="32"/><circle class="cls-2" cx="7" cy="15" r="3"/><circle class="cls-2" cx="21" cy="8" r="3"/><circle class="cls-2" cx="20" cy="24" r="3"/><circle class="cls-2" cx="5" cy="5" r="1"/><circle class="cls-2" cx="9" cy="5" r="1"/><circle class="cls-2" cx="13" cy="5" r="1"/></svg>')
distrologo._cache["v"] = {"name": "Ubuntu", "path": svg2}
j = PH.get("/api/mobile/v1/distro").json(); got = base64.b64decode((j.get("data", j))["logo"]["data"]).decode()
assert "<style" not in got and 'style="fill:#e95420;"' in got and got.count('style="fill:#fff;"') == 6
# CSS it cannot translate: no logo rather than a black square
svg3 = pathlib.Path(d + "/hover.svg"); svg3.write_text("<svg><style>.a:hover{fill:red}</style><rect class='a'/></svg>")
distrologo._cache["v"] = {"name": "X", "path": svg3}
j = PH.get("/api/mobile/v1/distro").json(); assert (j.get("data", j))["logo"] is None
print("mobiledistro ok")
