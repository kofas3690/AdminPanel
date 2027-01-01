"""7.9.98: what an account that is not an administrator can reach, checked on every release, after 7.9.97 found that any
account could sign out an administrator. Three checks:

  1. As a viewer and as an operator, every readable route (GET) answers without a secret: the mail password, the chat
     tokens, an administrator's two-step secret, password hash or recovery codes, another account's session, a phone's
     token, or an administrator's sign-in address.
  2. The changes a viewer can make are exactly the list below. Each was looked at in 7.9.98 and keeps to the person's own
     account, or asks for a capability. A new one fails this test until it has been looked at and added here.
  3. Every change under /api/mobile/v1 asks for a capability (require, or a gate built on it), or is in the short list
     of those that only touch the asking phone or account."""
import inspect, os, re, sys, tempfile
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from pathlib import Path
import pyotp
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import auth
ph = PasswordHasher()
SEC_ADMIN = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": SEC_ADMIN, "recovery": ["rcv-hash-boss-0001"]},
                 "viv": {"hash": ph.hash("Viv!pass1234"), "totp": pyotp.random_base32(), "role": "viewer"},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": pyotp.random_base32(), "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, mobile, mailer, chatalerts, signin_hooks, roles
paneladmin.check_totp = auth.check_totp
SECRETS = {"smtp": "SmtpSecretPW-91x", "telegram": "123456789:AAFakeTelegramTokenSecretXYZ1234567", "whatsapp": "WAsecretTokenEAAG9",
           "ntfy": "tk_ntfysecretabc123"}
mailer.PASSWORD_FILE.write_text(SECRETS["smtp"])
for k, f in chatalerts.TOKEN_FILES.items():
    f.write_text(SECRETS[k])
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
signin_hooks._background = lambda s, t: None
# 7.9.100: the journal holds the panel's audit copy and its web server's lines, both with the administrator's address.
# On a real server they are there (7.9.98's check found them on one); here a stand-in has them, so it is the same anywhere.
import json as _json, journal, units
_jl = [{"__CURSOR": "s=r;i=1", "__REALTIME_TIMESTAMP": "1700000000000000", "PRIORITY": "6", "SYSLOG_IDENTIFIER": "adminpanel-audit",
        "MESSAGE": '{"user": "boss", "ip": "198.51.100.77", "event": "login_ok"}'},
       {"__CURSOR": "s=r;i=2", "__REALTIME_TIMESTAMP": "1700000001000000", "PRIORITY": "6", "SYSLOG_IDENTIFIER": "uvicorn",
        "_SYSTEMD_UNIT": "adminpanel.service", "MESSAGE": 'INFO: 198.51.100.77:0 - "GET /api/summary HTTP/1.1" 200 OK'}]
_fj = d + "/journalctl"
Path(_fj).write_text(f"#!{sys.executable}\nimport sys\nL = {[_json.dumps(e) for e in _jl]!r}\n"
                     "a = sys.argv[1:]\n"
                     "print('adminpanel-audit') if '-F' in a else print('\\n'.join(__import__('json').loads(x)['MESSAGE'] for x in L) if 'short-iso' in a else '\\n'.join(L))\n")
os.chmod(_fj, 0o755)
journal.JOURNALCTL = units.JOURNALCTL = _fj
from app import app

def login(u, p, ip="203.0.113.7"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss = login("boss", "Boss!pass123", "198.51.100.77")
j = boss.post("/api/mobile/pair/start", json={"password": "Boss!pass123", "code": "123456", "name": "BossPhone", "read_only": False}).json()
ptok = TestClient(app, base_url="https://testserver").post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
bcookie = boss.cookies.get("session")
viv, ops = login("viv", "Viv!pass1234"), login("ops", "Ops!pass1234")
NEEDLES = {**SECRETS, "an administrator's two-step secret": SEC_ADMIN, "an administrator's password hash": auth.load_users()["boss"]["hash"][:40],
           "an administrator's recovery codes": "rcv-hash-boss-0001", "an administrator's session cookie": bcookie,
           "an administrator's session id": auth.sessions.stored_key(bcookie)[:16], "a phone's token": ptok,
           "an administrator's sign-in address": "198.51.100.77"}

ROUTES = []      # (method, path, endpoint)
def walk(rs, prefix=""):
    for r in rs:
        if hasattr(r, "original_router"):
            walk(r.original_router.routes, prefix + (getattr(r.original_router, "prefix", "") or ""))
            continue
        p = getattr(r, "path", "")
        p = p if p.startswith("/api/") else prefix + p
        for m in getattr(r, "methods", set()) or set():
            if p.startswith("/api/"):
                ROUTES.append((m, p, getattr(r, "endpoint", None)))
walk(app.routes)
check(len(ROUTES) > 300, f"the routes were found: {len(ROUTES)}")

# 1. no secret in any readable answer
SKIP = ("/api/terminal", "/api/logs/stream", "/api/events")
gets = sorted({p for m, p, _ in ROUTES if m == "GET" and "{" not in p and not p.startswith(SKIP)})
answered, leaks = 0, []
for who, c in (("viewer", viv), ("operator", ops)):
    for p in gets:
        try:
            r = c.get(p)
        except Exception:
            continue
        if r.status_code != 200:
            continue
        answered += 1
        leaks += [f"{who} {p}: {k}" for k, v in NEEDLES.items() if v and v in r.text]
check(answered > 150 and not leaks, f"{answered} readable answers to a viewer and an operator hold no secret" + (f": {leaks}" if leaks else ""))

# 2. the changes a viewer can make are known
REVIEWED = {
    ("POST", "/api/share/open"), ("POST", "/api/share/start"),       # 7.9.132: for whoever has a shared link, signed in or not
    ("POST", "/api/backup/contents"),
    ("PUT", "/api/firstrun"),
    ("POST", "/api/firstrun/asked"),
    ("POST", "/api/firstrun/reset"),
    ("POST", "/api/firstrun/seen"),
    ("PUT", "/api/firstrun/setup"),
    ("POST", "/api/login"),
    ("POST", "/api/logout"),
    ("POST", "/api/mobile/pair"),
    ("POST", "/api/mobile/pair/start"),
    ("DELETE", "/api/mobile/phones/{pid}"),
    ("POST", "/api/mobile/unpair"),
    ("POST", "/api/mobile/v1/approvals"),
    ("PUT", "/api/mobile/v1/approvals/policy"),
    ("POST", "/api/mobile/v1/approvals/{aid}/approve"),
    ("POST", "/api/mobile/v1/approvals/{aid}/cancel"),
    ("POST", "/api/mobile/v1/approvals/{aid}/reject"),
    ("POST", "/api/mobile/v1/backups/cancel"),
    ("POST", "/api/mobile/v1/backups/run"),
    ("POST", "/api/mobile/v1/backups/{name}/check"),
    ("POST", "/api/mobile/v1/backups/{name}/delete"),
    ("POST", "/api/mobile/v1/backups/{name}/restore"),
    ("POST", "/api/mobile/v1/cert/proof"),
    ("POST", "/api/mobile/v1/clock/fix"),
    ("POST", "/api/mobile/v1/clock/servers"),
    ("POST", "/api/mobile/v1/clock/set"),
    ("POST", "/api/mobile/v1/container-backups/restore"),
    ("POST", "/api/mobile/v1/container-backups/run"),
    ("POST", "/api/mobile/v1/containers/update-all"),
    ("POST", "/api/mobile/v1/containers/{cid}/action"),
    ("POST", "/api/mobile/v1/containers/{cid}/joblimits"),
    ("POST", "/api/mobile/v1/containers/{cid}/recreate"),
    ("POST", "/api/mobile/v1/containers/{cid}/version"),     # 7.9.107: require(container_recreate), as Recreate
    *[("POST", "/api/mobile/v1/files/" + x) for x in ("connect", "disconnect", "sudo", "reload", "new", "rename", "bin/put", "bin/restore")],   # 7.9.129: _as_phone, which is require(files)
    ("PUT", "/api/mobile/v1/files/write"),
    ("POST", "/api/mobile/v1/templates/update-all"),          # 7.9.109: require(templates) and require(container_recreate)
    ("POST", "/api/mobile/v1/containers/{cid}/schedule"),
    ("PUT", "/api/mobile/v1/fleet-schedule"),
    ("POST", "/api/mobile/v1/freespace/clean"),
    ("POST", "/api/mobile/v1/hub/pull"),             # 7.9.105: require(templates), administrators on a full phone
    ("POST", "/api/mobile/v1/hub/run"),
    ("POST", "/api/mobile/v1/hangguard/recommended"),
    ("POST", "/api/mobile/v1/hangguard/{item}"),
    ("POST", "/api/mobile/v1/maintenance"),
    ("POST", "/api/mobile/v1/maintenance/auto"),
    ("POST", "/api/mobile/v1/maintenance/{wid}/end"),
    ("POST", "/api/mobile/v1/notifications/devices"),
    ("DELETE", "/api/mobile/v1/notifications/devices/me"),
    ("PUT", "/api/mobile/v1/notifications/preferences"),
    ("POST", "/api/mobile/v1/notifications/read"),
    ("POST", "/api/mobile/v1/offsite/run"),
    ("POST", "/api/mobile/v1/packages/run"),
    ("POST", "/api/mobile/v1/panel-update/run"),
    ("POST", "/api/mobile/v1/panelport/close-old"),
    ("POST", "/api/mobile/v1/power/{action}"),
    ("PUT", "/api/mobile/v1/presets/manage"),
    ("POST", "/api/mobile/v1/presets/{pid}/run"),
    ("POST", "/api/mobile/v1/push/test"),
    ("POST", "/api/mobile/v1/restores/{folder}/delete"),
    ("POST", "/api/mobile/v1/signins/end"),
    ("POST", "/api/mobile/v1/signins/known/forget"),
    ("POST", "/api/mobile/v1/signins/not-me"),
    ("POST", "/api/mobile/v1/stacks/{name}/action"),
    ("POST", "/api/mobile/v1/templates/{tid}/run"),
    ("POST", "/api/mobile/v1/templates/{tid}/stack"),
    ("POST", "/api/mobile/v1/temporary"),
    ("POST", "/api/mobile/v1/temporary/{pid}/revoke"),
    ("POST", "/api/mobile/v1/uptime/maintenance"),
    ("POST", "/api/mobile/v1/uptime/maintenance/{wid}/end"),
    ("POST", "/api/mobile/v1/uptime/{mid}/check"),
    ("POST", "/api/mobile/v1/uptime/{mid}/pause"),
    ("PUT", "/api/mobile/v1/weeklyreport"),
    ("POST", "/api/mobile/v1/weeklyreport/send"),
    ("POST", "/api/nettools"),
    ("POST", "/api/panel/2fa/confirm"),
    ("POST", "/api/panel/2fa/start"),
    ("POST", "/api/panel/password"),
    ("POST", "/api/security/recovery"),
    ("POST", "/api/security/sessions/revoke"),
    ("POST", "/api/security/sessions/revoke-others"),
    ("POST", "/api/signinnotice/known/end"),
    ("POST", "/api/signinnotice/known/forget"),
    ("POST", "/api/weblogs/tail"),
}
reach = {(m, p) for m, p, _ in ROUTES if m not in ("GET", "HEAD") and roles.decide("viewer", m, p) is None}
new, gone = sorted(reach - REVIEWED), sorted(REVIEWED - reach)
check(not new, "every change a viewer can reach has been looked at" + (f"; new, look at it and add it here: {new}" if new else ""))
check(not gone, "(and the list is current)" + (f"; no longer reachable, remove: {gone}" if gone else ""))

# 3. every change for the phone asks for a capability, or only touches the asking phone or account
OWN = {"/api/mobile/v1/notifications/preferences", "/api/mobile/v1/notifications/devices", "/api/mobile/v1/notifications/devices/me",
       "/api/mobile/v1/notifications/read", "/api/mobile/v1/cert/proof"}
GUARD = re.compile(r"\brequire\(|_as_phone\(|\bgate\(|whose_known\(|E\.visible\(|capabilities_for\(")
bare = []
for m, p, ep in ROUTES:
    if m in ("GET", "HEAD") or not p.startswith("/api/mobile/v1/") or p in OWN or ep is None:
        continue
    if not GUARD.search(inspect.getsource(ep)):
        bare.append(f"{m} {p}")
check(not bare, "every phone change asks for a capability" + (f": not these: {bare}" if bare else ""))

# the 7.9.97 fix, once more from here
bid = [s["id"] for s in boss.get("/api/security/status").json()["sessions"] if s["user"] == "boss"][0]
check(viv.post("/api/security/sessions/revoke", json={"id": bid}).status_code == 404 and boss.get("/api/me").status_code == 200,
      "a viewer still cannot sign out an administrator")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
