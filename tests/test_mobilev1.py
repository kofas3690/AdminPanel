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
import fixturesave                 # 6.67.1: writes new fixtures only, never over a recorded one
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    fixturesave.save(FIX, name, r)
def mk(c, pw, ro=False, name="Pixel"):
    j = start(c, pw, name=name, ro=ro).json(); return phone_client(pair(j["code"]).json()["token"])
V = "/api/mobile/v1/capabilities"
# ---- envelope, request id, shape
adm = mk(boss, "Boss!pass123")
r = adm.get(V); assert r.status_code == 200, r.text; j = r.json()
assert j["ok"] is True and re.fullmatch(r"[0-9a-f]{32}", j["request_id"]) and j["request_id"] == r.headers["x-request-id"]
assert abs(j["server_time"]["epoch"] - time.time()) < 5 and j["server_time"]["iso"].endswith("Z") and r.headers["cache-control"] == "no-store"
D = j["data"]; assert D["api_version"] == 1 and D["min_api_version"] == 1 and D["min_app_version"] == "0.6.0"
assert D["identity"] == {"user": "boss", "role": "admin", "effective_role": "admin", "via": "phone", "phone": {"id": D["identity"]["phone"]["id"], "read_only": False}}
assert D["features"]["notifications"] is True and D["features"]["metrics_history"] is True and not any(v for k, v in D["features"].items() if k not in ("notifications", "metrics_history", "backups", "maintenance", "service_dependents", "audit", "timeline", "approvals", "presets", "temp_access", "push", "distro", "presets_edit", "freespace", "restore", "backup_check", "backup_delete", "vpn", "packages", "instant_alerts", "panel_update", "snippets", "disk_health", "apt_busy", "release_notes", "panel_update_run", "fleet_schedule", "clock", "containers", "stacks", "templates", "power", "container_backups", "offsite", "container_history", "container_schedule", "container_recreate", "container_runs", "container_update_all", "clock_servers", "container_joblimits", "uptime", "metrics_dashboard", "journal", "uptime_maintenance", "metrics_containers", "hangguard", "maintenance_auto", "setup", "clock_set", "panel_moved", "signin_alerts", "cert_proof", "freespace_clean", "panel_port", "service_memory", "signin_known", "freespace_forecast", "weekly_report", "signin_history", "weekly_report_parts", "signin_end_session", "signin_failed", "signin_password_known", "app_store", "container_versions", "store_installed", "store_update_all", "files")) and D["limits"]["page_max"] == 100
c = D["capabilities"]
assert c["view"] and c["service_actions"] and c["updates_run"] and c["restart_schedule"] and c["backup_run"]
assert c["reboot_now"] is False and c["audit_view"] is True          # reboot never; audit_view since 6.9.0 for an admin phone (redacted /audit)
save("capabilities_admin_phone", r)
r = adm.get(V, headers={"X-Request-ID": "my-own-id-12345"}); assert r.json()["request_id"] == "my-own-id-12345" and r.headers["x-request-id"] == "my-own-id-12345"
r = adm.get(V, headers={"X-Request-ID": "bad id with spaces"}); assert re.fullmatch(r"[0-9a-f]{32}", r.json()["request_id"])
# ---- operator, read-only, viewer
r = mk(ops, "Ops!pass1234").get(V); c = r.json()["data"]["capabilities"]; assert c["service_actions"] and c["backup_run"] and not c["audit_view"]; assert r.json()["data"]["identity"]["role"] == "operator"; save("capabilities_operator_phone", r)
r = mk(boss, "Boss!pass123", ro=True, name="Read only").get(V); D = r.json()["data"]
assert D["identity"]["role"] == "admin" and D["identity"]["effective_role"] == "viewer" and D["identity"]["phone"]["read_only"] is True
assert not any(v for k, v in D["capabilities"].items() if k not in ("view", "notifications")) and D["capabilities"]["view"] and D["capabilities"]["notifications"]; save("capabilities_readonly_phone", r)
r = mk(eye, "Eye!pass1234").get(V); assert not r.json()["data"]["capabilities"]["service_actions"]; save("capabilities_viewer_phone", r)
# ---- browser sign-in works too
r = boss.get(V); assert r.status_code == 200 and r.json()["data"]["identity"]["via"] == "browser" and r.json()["data"]["identity"]["phone"] is None
# ---- errors use the envelope
r = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).get(V); assert r.status_code == 401
j = r.json(); assert j["ok"] is False and j["error"]["code"] == "unauthorized" and j["request_id"] == r.headers["x-request-id"]; save("error_401", r)
r = adm.post(V); assert r.status_code == 405 and r.json() == {"detail": "Method Not Allowed"}; save("legacy_405", r)   # routing-level answers keep the plain shape
r = adm.get("/api/mobile/v1/nope"); assert r.status_code == 404 and r.json() == {"detail": "Not Found"}; save("legacy_404", r)   # what a pre-6.4.0 server answers too
# ---- a person removed while the phone stays paired: refused with the envelope, never a crash
gone = mk(boss, "Boss!pass123", name="Gone"); users = auth.load_users(); users2 = dict(users); 
tmp = auth.load_users(); tmp.pop("eye"); eyephone = mk(eye, "Eye!pass1234", name="Eye2"); auth.save_users(tmp)
import time as _t; roles_mw = None
r = eyephone.get(V); assert r.status_code in (401, 403), r.status_code; j = r.json(); assert j["ok"] is False and j["request_id"]; save("error_account_removed", r)
# ---- require() helper refuses without the capability
import mobileapi
class Rq: pass
rq = Rq(); rq.state = Rq(); rq.state.phone = {"id": "x", "ro": True}
try: mobileapi.require(rq, "boss", "backup_run"); raise SystemExit("require should refuse")
except Exception as e: assert getattr(e, "status_code", 0) == 403
rq.state.phone = {"id": "x", "ro": False}; assert mobileapi.require(rq, "boss", "backup_run") == "admin"
# ---- the old summary is untouched (a partial answer on a bare test machine is the real thing to fixture)
r = adm.get("/api/mobile/summary"); assert r.status_code == 200 and "hostname" in r.json(); save("summary_partial", r)
# ---- roles: no new write paths for phones
assert roles.decide("viewer", "GET", "/api/mobile/v1/capabilities", phone=True) is None
print("v1 tests ok; fixtures in", FIX)
