"""VPN alerts (6.41.0): what raises an alert, the waiting times, never inventing one, and the phone's events (writes the app's fixtures)."""
import os, sys, tempfile, json, copy
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import vpnhealth as V, network
ORIG_READ = V._read

fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

FW = {"active": True, "udp_open": True, "panel_open": True, "relay_rule": True}
HUB = {"available": True, "enabled": True, "pending": None, "role": "hub", "up": True, "isolated": True, "rules_ok": True, "relay": True,
       "forwarding": True, "port": 51819, "firewall": FW, "subnet": "10.77.0.0/24", "address": "10.77.0.1",
       "devices": [{"label": "phone", "address": "10.77.0.2", "handshake_ago": None, "online": False},
                   {"label": "laptop", "address": "10.77.0.4", "handshake_ago": 90000, "online": False}],
       "servers": [{"label": "debian", "address": "10.77.0.129", "handshake_ago": 40, "online": True}], "hub": None}
MEMBER = {"available": True, "enabled": True, "pending": None, "role": "member", "up": True, "isolated": True, "rules_ok": True, "relay": False,
          "forwarding": None, "port": None, "firewall": FW, "devices": [], "servers": [], "hub": {"endpoint": "16.192.106.140:51819", "online": True, "handshake_ago": 30}}
ids = lambda v: [a["id"] for a in V.problems(v)]

# ---- what is a problem
check(ids(HUB) == [], f"a healthy hub: nothing (offline phones and laptops are normal) {ids(HUB)}")
check(ids(MEMBER) == [], "a healthy member: nothing")
check(ids({"available": True, "enabled": False}) == [] and ids({"available": False}) == [], "VPN off or not installed: nothing")
check(ids({**HUB, "up": False, "rules_ok": False, "forwarding": False}) == ["vpn-down"], "a tunnel that is not running is the one alert")
p = V.problems({**HUB, "up": False})[0]
check(p["severity"] == "critical" and p["kind"] == "vpn" and p["link"] == "/vpn.html", f"down is critical and links to the VPN page: {p}")
check(ids({**HUB, "rules_ok": False}) == ["vpn-unprotected"] and V.problems({**HUB, "rules_ok": False})[0]["severity"] == "critical", "missing protection rules are critical")
check(ids({**HUB, "isolated": False, "rules_ok": None}) == [], "an old unprotected VPN is the page's business, not an alarm every two minutes")
check(ids({**HUB, "rules_ok": None}) == [], "rules that cannot be read are not reported")
srv = copy.deepcopy(HUB); srv["servers"][0]["handshake_ago"] = 700
a = V.problems(srv)
check([x["id"] for x in a] == ["vpn-server:10.77.0.129"] and a[0]["severity"] == "warning" and "debian" in a[0]["title"] and "11 minutes" in a[0]["detail"], f"a server silent for 10+ minutes: {a}")
srv["servers"][0]["handshake_ago"] = 599
check(ids(srv) == [], "9 minutes is still fine")
srv["servers"][0]["handshake_ago"] = None
check(ids(srv) == [], "a server that never joined (only a code was made) is not an alert")
check(ids({**HUB, "forwarding": False}) == ["vpn-forwarding"] and ids({**HUB, "firewall": {**FW, "relay_rule": False}}) == ["vpn-relay-rule"], "relay problems")
check(ids({**HUB, "relay": False, "forwarding": None, "firewall": {**FW, "relay_rule": False}}) == [], "no servers: no relay alerts")
check(ids({**HUB, "firewall": {**FW, "udp_open": False}}) == ["vpn-udp"], "the UDP port blocked")
check(ids({**HUB, "firewall": {**FW, "active": False, "udp_open": False, "relay_rule": False}}) == [], "ufw off: nothing it could block")
check(ids({**HUB, "firewall": None}) == [], "a firewall that cannot be read: nothing invented")
check(ids({**MEMBER, "hub": {"endpoint": "x:1", "online": False, "handshake_ago": None}}) == ["vpn-never"], "a member that never connected")
check(ids({**MEMBER, "hub": {"endpoint": "x:1", "online": False, "handshake_ago": 900}}) == ["vpn-link"], "a member that lost its link")
check(ids({**MEMBER, "hub": {"endpoint": "x:1", "online": False, "handshake_ago": 300}}) == [], "5 minutes without contact is not yet lost")
check(ids({**MEMBER, "firewall": {**FW, "udp_open": False}}) == [], "a member has no UDP port to open")
for a in V.problems({**HUB, "up": False}) + V.problems({**HUB, "rules_ok": False}) + V.problems(srv) + V.problems({**MEMBER, "hub": None}):
    check("KEY" not in json.dumps(a) and "public_key" not in json.dumps(a), "no keys in alerts")

# 6.44.0: the panel's port open to everyone again, after VPN-only was kept
VO = {"on": False, "pending": False, "outside": ["ufw allow 8443/tcp"], "port": 8443, "closed_by_default": True, "wanted": True}
a = V.problems({**HUB, "vpn_only": VO})
check([x["id"] for x in a] == ["vpn-panel-open"] and a[0]["severity"] == "warning" and "ufw allow 8443/tcp" in a[0]["detail"] and "8443" in a[0]["detail"],
      f"reopened behind the panel's back: {a}")
check(ids({**MEMBER, "vpn_only": VO}) == ["vpn-panel-open"], "on a joined server too")
check(ids({**HUB, "vpn_only": {**VO, "wanted": False}}) == [], "never set to VPN-only (or opened on purpose): nothing")
check(ids({**HUB, "vpn_only": {**VO, "on": True, "outside": []}}) == [], "still VPN-only: nothing")
check(ids({**HUB, "vpn_only": {**VO, "pending": True}}) == [], "a change waiting to be kept: nothing")
check(ids({**HUB, "vpn_only": None}) == [], "a firewall that cannot be read: nothing")
check(V.DELAY["vpn-panel-open"] == 180, "it must last 3 minutes first")

# ---- waiting times, pending changes, unreadable status
S = {"v": HUB, "n": 0}
def fake_read():
    S["n"] += 1
    if isinstance(S["v"], Exception): raise S["v"]
    return S["v"]
V._read = fake_read
V.reset(); S["v"] = {**HUB, "up": False}
check(V.alerts(now=1000) == [], "a tunnel down for a moment (a change being applied) is not reported")
check(V.alerts(now=1050) == [], "...nor after 50 s")
check([a["id"] for a in V.alerts(now=1121)] == ["vpn-down"], "after 2 minutes it is")
check(S["n"] == 2, f"the status is read at most once a minute ({S['n']} reads)")
check(V.alerts(now=1130) and S["n"] == 2, "a reading is reused within a minute")
S["v"] = HUB; V.reset()
check(V.alerts(now=2000) == [], "back to normal: cleared")
S["v"] = {**HUB, "up": False}; V.reset(); V.alerts(now=3000); S["v"] = HUB; V._cache["t"] = 0; V.alerts(now=3061); S["v"] = {**HUB, "up": False}; V._cache["t"] = 0
check(V.alerts(now=3122) == [], "a problem that went away and came back waits again")
V.reset(); S["v"] = {**HUB, "up": False, "pending": {"seconds_left": 90}}
check(V.alerts(now=4000) == [] and V.alerts(now=9000) == [], "nothing while a change waits to be kept")
V.reset(); S["v"] = RuntimeError("helper failed")
check(V.alerts(now=5000) == [], "a status that cannot be read gives no alerts")
V.reset(); S["v"] = srv = copy.deepcopy(HUB); srv["servers"][0]["handshake_ago"] = 700
check([a["id"] for a in V.alerts(now=6000)] == ["vpn-server:10.77.0.129"], "a lost server is reported at once (it is already 10 minutes old)")

# the reading itself: the VPN page's own status, with no person behind it
seen = []
orig = network.easy_view
network.easy_view = lambda req, user, port: seen.append((req.client.host, req.url.hostname, user, port)) or {"enabled": False}
check(ORIG_READ() == {"enabled": False} and seen == [("127.0.0.1", "", None, None)], f"reads network.easy_view without a person: {seen}")
network.easy_view = orig

# ---- the Alerts page, email and chat see them; a crash in here never hides the others
import alerts
# every source but the VPN's is switched off, so a real alert on the machine running the tests cannot get in (7.9.8)
for name in [n for n in dir(alerts) if n.endswith("_alerts") and n != "vpn_alerts" and callable(getattr(alerts, n))]:
    setattr(alerts, name, lambda cfg: [])
V.alerts = lambda now=None: [{"id": "vpn-down", "severity": "critical", "kind": "vpn", "title": "The VPN is not running", "detail": "x", "link": "/vpn.html"}]
check([a["id"] for a in alerts.scan()[1]] == ["vpn-down"], "alerts.scan includes VPN alerts")
def boom(now=None): raise RuntimeError("x")
V.alerts = boom
alerts.disk_alerts = lambda cfg: [{"id": "disk:/", "severity": "warning", "kind": "disk", "title": "/ is 90% full", "detail": "", "link": "/"}]
check([a["id"] for a in alerts.scan()[1]] == ["disk:/"], "a failing VPN check never hides the other alerts")

# ---- the phone's alert list: events, deep link to the VPN screen, and a calm event when it clears
import mobileevents as E
import fixturesave                 # 6.67.1: writes new fixtures only, never over a recorded one
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
M = {"alerts": []}
alerts.scan = lambda: ({}, list(M["alerts"]), [])
import reboot
reboot.info = lambda now=None: {"required": False, "days": None, "packages": []}
E.security_names = lambda: []
def events():
    rows = E.q("SELECT type, severity, title, detail, tkind, tname, screen FROM events ORDER BY seq")
    return [dict(zip(("type", "severity", "title", "detail", "tkind", "tname", "screen"), r)) for r in rows]
LOST = {"id": "vpn-server:10.77.0.129", "severity": "warning", "kind": "vpn", "title": "Server debian lost its VPN link", "detail": "d", "link": "/vpn.html"}
DOWN = {"id": "vpn-down", "severity": "critical", "kind": "vpn", "title": "The VPN is not running", "detail": "d", "link": "/vpn.html"}
UNP = {"id": "vpn-unprotected", "severity": "critical", "kind": "vpn", "title": "The VPN's protection rules are not active", "detail": "d", "link": "/vpn.html"}
M["alerts"] = [LOST, DOWN, UNP]; E.sweep(force=True)
ev = events()
check([(e["type"], e["screen"]) for e in ev] == [("vpn_server_lost", "vpn"), ("vpn_down", "vpn"), ("vpn_unprotected", "vpn")], f"events: {ev}")
check(ev[0]["tkind"] == "vpn_server" and ev[0]["tname"] == "10.77.0.129", "a lost server names its VPN address")
E.sweep(force=True)
check(len(events()) == 3, "the same problems again: no new events")
M["alerts"] = [UNP]; E.sweep(force=True)
ev = events()[3:]
check([(e["type"], e["severity"], e["title"]) for e in ev] == [("vpn_recovered", "ok", "Server debian is back on the VPN"), ("vpn_recovered", "ok", "The VPN is running again")],
      f"cleared problems give calm events: {ev}")
check(all(e["screen"] == "vpn" for e in ev) and ev[0]["detail"] == "Cleared: Server debian lost its VPN link", "they open the VPN screen and say what cleared")
M["alerts"] = [{**UNP, "severity": "warning"}]; E.sweep(force=True)
check(not any(e["type"] == "vpn_recovered" and "protection" in e["detail"] for e in events()), "the same alert at another severity is not a recovery")
check(E.classify({"kind": "vpn", "id": "vpn-something-new"})[0] == "vpn_problem", "an unknown VPN alert still opens the VPN screen")
OPEN = {"id": "vpn-panel-open", "severity": "warning", "kind": "vpn", "title": "The panel is open to everyone again", "detail": "d", "link": "/vpn.html"}
n0 = len(events()); M["alerts"] = [OPEN]; E.sweep(force=True)
new = events()[n0:]
check(any(e["type"] == "vpn_panel_open" and e["screen"] == "vpn" and e["severity"] == "warning" for e in new), f"6.44.0: its own event type: {new}")
M["alerts"] = []; E.sweep(force=True)
check(events()[-1]["type"] == "vpn_recovered" and events()[-1]["title"] == "The panel is reachable only through the VPN again", f"and a calm one when it is closed again: {events()[-1]}")

# fixtures for the app: the phone's own answer
from fastapi import FastAPI
from fastapi.testclient import TestClient
import mobileapi, auth, roles
from auth import current_user
auth.load_users = lambda: {"boss": {"role": "admin"}}
roles.role_of = lambda u: (u or {}).get("role")
app = FastAPI(); app.include_router(mobileapi.router); app.dependency_overrides[current_user] = lambda: "boss"
@app.middleware("http")
async def rid(request, call_next):
    request.state.request_id = "r1"; request.state.phone = None; return await call_next(request)
c = TestClient(app)
r = c.get("/api/mobile/v1/notifications?limit=10")
check(r.status_code == 200, r.text[:200])
items = r.json()["data"]["items"]
check(any(i["type"] == "vpn_server_lost" and i["deep_link"]["screen"] == "vpn" and i["target"] == {"kind": "vpn_server", "name": "10.77.0.129"} for i in items),
      f"the phone sees the VPN events with their deep link: {items[:2]}")
fixturesave.save(FIX, "notifications_vpn_641", r)

print("\n".join(fails) if fails else "vpn alerts ok")
sys.exit(1 if fails else 0)
