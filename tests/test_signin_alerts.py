"""7.9.77: new sign-in alerts on the phone. A sign-in from an address or a browser the account has not used before is a
`signin_new` event in the phone's Activity (and a push), with "Not me", which ends that session. Others' sign-ins are
for administrators only. The email and chat notices count a new browser too."""
import json, os, sys, tempfile
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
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
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "ama": {"hash": ph.hash("Ama!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, mobile, signin_hooks as H, mobileevents as E, audit as A
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
SENT = []
H._background = lambda subject, text: SENT.append((subject, text))
from app import app

FF = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0"
CH = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
check(H.device_of(FF) == "Firefox on Windows" and H.device_of(CH) == "Chrome on Linux", "browsers by name and system, no versions")
check(H.device_of("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1") == "Safari on iPhone", "Safari on iPhone")
check(H.device_of("Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 Chrome/131.0 Safari/537.36 Edg/131.0") == "Edge on Windows", "Edge before Chrome")
check(H.device_of("curl/8.5.0") == "curl" and H.device_of("") == "", "a tool, or nothing")
check(H.device_of(FF.replace("133.0", "134.0")) == H.device_of(FF), "a browser update is not a new device")

def login(u, p, ip, ua):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444)); c.headers.update({"User-Agent": ua})
    r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text
    return c
def sign_events():
    return [r for r in E.q("SELECT seq, tname, title, detail, params FROM events WHERE type='signin_new' ORDER BY seq")]

boss = login("boss", "Boss!pass123", "203.0.113.7", FF)
check(sign_events() == [], "an account's first sign-in is learned without an alert")
login("boss", "Boss!pass123", "203.0.113.7", FF)
check(sign_events() == [], "the same address and browser: nothing")
b2 = login("boss", "Boss!pass123", "203.0.113.7", CH)
ev = sign_events()
check(len(ev) == 1 and ev[0][1] == "boss" and "Chrome on Linux" in ev[0][3] and "browser this account has not used before" in ev[0][3], f"a new browser: an alert: {ev}")
p = json.loads(ev[0][4]); sid = auth.sessions.stored_key(b2.cookies.get("session"))[:16]
check(p["session"] == sid and p["ip"] == "203.0.113.7" and p["device"] == "Chrome on Linux" and p["user"] == "boss", f"it carries the session's short id, never the session: {p}")
check(b2.cookies.get("session") not in json.dumps(ev), "the session token itself is nowhere in the event")
login("boss", "Boss!pass123", "198.51.100.20", FF)
ev = sign_events()
check(len(ev) == 2 and "198.51.100.20" in ev[1][3] and "address this account has not used before" in ev[1][3], "a new address: an alert")
check(SENT == [], "the email and chat notices stay off until switched on")
H.settings_store["cfg"] = {"enabled": True, "mode": "new", "lockout": True, "phone": True}
login("boss", "Boss!pass123", "203.0.113.7", "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_1) AppleWebKit/605.1.15 Version/17.1 Safari/605.1.15")
check(len(SENT) == 1 and "browser this account has not used before (Safari on macOS)" in SENT[0][1], f"the email notice names a new browser too: {SENT}")
H.settings_store["cfg"] = {"enabled": False, "mode": "new", "lockout": True, "phone": False}
login("boss", "Boss!pass123", "192.0.2.99", FF)
check(len(sign_events()) == 3, "phone alerts switched off: no new event")
H.settings_store["cfg"] = {"enabled": False, "mode": "new", "lockout": True, "phone": True}
ama = login("ama", "Ama!pass1234", "203.0.113.50", FF)
ama2 = login("ama", "Ama!pass1234", "203.0.113.51", FF)
ev = sign_events()
check(len(ev) == 4 and ev[-1][1] == "ama", "a viewer's own new sign-in is an event too")

# ---- phones
def phone(web, pw, ro=False):
    j = web.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": "P", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); c.headers.update({"Authorization": "Bearer " + t}); return c
pb, pbro, pa = phone(boss, "Boss!pass123"), phone(boss, "Boss!pass123", ro=True), phone(ama, "Ama!pass1234")
N = "/api/mobile/v1/notifications"
def signins(c):
    return [x for x in c.get(N).json()["data"]["items"] if x["type"] == "signin_new"]
sb, sa = signins(pb), signins(pa)
check(len(sb) == 4, f"an administrator's phone sees every account's new sign-ins: {len(sb)}")
check(len(sa) == 1 and sa[0]["target"]["name"] == "ama" and sa[0]["deep_link"]["screen"] == "signin", f"a viewer's phone sees only its own: {sa}")
check(pa.get(N, params={"type": "signin_new"}).json()["data"]["unread"] <= pb.get(N).json()["data"]["unread"]
      and pa.get(N + "/unread-count").json()["data"]["unread"] == len([x for x in pa.get(N).json()["data"]["items"] if not x["read"] and not x["muted"]]),
      "the viewer's badge counts only what it may see")
check(sa[0]["severity"] == "warning", "a warning")
caps = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]
check(caps(pb)["features"]["signin_alerts"] and caps(pb)["capabilities"]["signin_end_any"] and not caps(pbro)["capabilities"]["signin_end_any"]
      and not caps(pa)["capabilities"]["signin_end_any"], "ending another account's sign-in: administrators on a full phone")

NM = "/api/mobile/v1/signins/not-me"
K = [0]
def key():
    K[0] += 1; return {"Idempotency-Key": f"notme-{K[0]:05d}-x"}
boss_ev = next(x for x in sb if x["target"]["name"] == "boss" and "Chrome on Linux" in x["detail"])
check(pa.post(NM, json={"event": boss_ev["id"]}, headers=key()).status_code == 404, "a viewer cannot even find an administrator's sign-in")
check(pa.post(NM, json={"event": boss_ev["id"]}).status_code in (400, 404), "an Idempotency-Key is needed")
check(pa.post(NM, json={"event": "evt_999999"}, headers=key()).status_code == 404, "an unknown event: 404")
check(pa.post(NM, json={"event": "rm -rf"}, headers=key()).status_code == 422, "an odd id: 422")
check(b2.get("/api/me").status_code == 200, "the Chrome session works before")
h = key()
r = pbro.post(NM, json={"event": boss_ev["id"]}, headers=h)
check(r.status_code == 200 and r.json()["data"]["ended"] is True and r.json()["data"]["account"] == "boss" and "web panel" in r.json()["data"]["next"],
      f"the account's own look-only phone can end it (it only takes access away): {r.text[:300]}")
check(b2.get("/api/me").status_code == 401, "that session is signed out")
check(boss.get("/api/me").status_code == 200, "the account's other sessions are not")
r2 = pbro.post(NM, json={"event": boss_ev["id"]}, headers=h)
check(r2.status_code == 200 and r2.headers.get("Idempotent-Replay") == "true", "the same key replays")
r3 = pb.post(NM, json={"event": boss_ev["id"]}, headers=key())
check(r3.status_code == 200 and r3.json()["data"]["ended"] is False, "a second Not me: already signed out, says so")
ama_ev = next(x for x in sb if x["target"]["name"] == "ama")
check(pbro.post(NM, json={"event": ama_ev["id"]}, headers=key()).status_code == 403, "a look-only administrator phone cannot end another account's")
check(ama2.get("/api/me").status_code == 200, "so the viewer's session still works")
r = pb.post(NM, json={"event": ama_ev["id"]}, headers=key())
check(r.status_code == 200 and r.json()["data"]["ended"] is True and ama2.get("/api/me").status_code == 401, "an administrator on a full phone can")
check(ama.get("/api/me").status_code == 200, "only that one session ends")
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "session_revoked" and x.get("reason") == "not me"]
check(len(rows) == 3 and all(x.get("phone") for x in rows) and [x["account"] for x in rows] == ["boss", "boss", "ama"] and [x["ended"] for x in rows] == [1, 0, 1],
      f"the audit log: {rows}")

# ---- the web settings and the wake-up
r = boss.put("/api/signinnotice", json={"enabled": False, "mode": "new", "lockout": True, "phone": False})
check(r.status_code == 200 and r.json()["phone"] is False and H.get()["phone"] is False, "phone alerts can be switched off on the Alerts page")
check(r.json()["known_browsers"] >= 2, "the page says how many browsers the account knows")
boss.post("/api/signinnotice/forget")
check(H.known_devices.get("boss") is None, "Forget forgets the browsers too")
check("E.visible(owner)" in Path("mobilewake.py").read_text(), "a phone is never woken for another account's sign-in")
js = Path("static/page/alerts.js").read_text()
check('$("sphone")' in js and 'id="sphone"' in Path("static/alerts.html").read_text(), "the Alerts page has the switch")
doc = Path("docs/mobile-api-v1.md").read_text()
check("/signins/not-me" in doc and "signin_new" in doc, "the contract has it")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
