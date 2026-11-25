"""Quick VPN status for the phone (6.39.0): GET /api/mobile/v1/vpn. Writes the app's fixtures when FIXDIR is set."""
import os, sys, tempfile, json
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import network, mobilevpn as MV, mobileapi, roles, auth
from auth import current_user

FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r):
    open(f"{FIX}/{name}.json", "w").write(json.dumps({"status": r.status_code, "request_id_header": r.headers.get("x-request-id"), "body": r.json()}, indent=1, sort_keys=True))

FW_OK = {"active": True, "udp_open": True, "panel_open": True, "relay_rule": True}
HUB = {"available": True, "kernel": True, "pending": None, "enabled": True, "name": "adminvpn", "host": "16.192.106.140", "your_ip": "10.77.0.3",
       "max_devices": 120, "max_servers": 120, "role": "hub", "address": "10.77.0.1", "subnet": "10.77.0.0/24", "port": 51819,
       "public_key": "SERVERPUBKEYSERVERPUBKEYSERVERPUBKEYSERVE=", "up": True, "via_vpn": True, "firewall": FW_OK, "isolated": True,
       "rules_ok": True, "relay": True, "forwarding": True, "signin": {"enabled": False, "covered": True},
       "vpn_only": {"on": True, "pending": False, "outside": [], "port": 8443, "closed_by_default": True, "wanted": True},
       "devices": [{"label": "Kofi's phone", "public_key": "PHONEKEYPHONEKEYPHONEKEYPHONEKEYPHONEKEY12=", "address": "10.77.0.3", "handshake_ago": 12,
                    "online": True, "rx": 52000, "tx": 310000, "you": True},
                   {"label": "My-Laptop", "public_key": "LAPTOPKEYLAPTOPKEYLAPTOPKEYLAPTOPKEYLAPTO=", "address": "10.77.0.4", "handshake_ago": 4000,
                    "online": False, "rx": 9, "tx": 10, "you": False},
                   {"label": "", "public_key": "NEWKEYNEWKEYNEWKEYNEWKEYNEWKEYNEWKEYNEWKE=", "address": "10.77.0.5", "handshake_ago": None,
                    "online": False, "rx": 0, "tx": 0, "you": False}],
       "servers": [{"label": "debian", "public_key": "DEBKEYDEBKEYDEBKEYDEBKEYDEBKEYDEBKEYDEBKE=", "address": "10.77.0.129", "handshake_ago": 30,
                    "online": True, "rx": 7, "tx": 8, "you": False}],
       "hub": None}
MEMBER = {"available": True, "kernel": True, "pending": None, "enabled": True, "name": "adminvpn", "host": "13.62.146.169", "your_ip": "198.51.100.9",
          "max_devices": 120, "max_servers": 120, "role": "member", "address": "10.77.0.129", "subnet": "10.77.0.0/24", "port": None,
          "public_key": "DEBKEYDEBKEYDEBKEYDEBKEYDEBKEYDEBKEYDEBKE=", "up": True, "via_vpn": False, "firewall": FW_OK, "isolated": True,
          "rules_ok": True, "relay": False, "forwarding": None, "signin": None, "devices": [], "servers": [],
          "hub": {"endpoint": "16.192.106.140:51819", "online": True, "handshake_ago": 40}}
OFF = {"available": True, "kernel": True, "pending": None, "enabled": False, "name": "adminvpn", "host": "x", "your_ip": "198.51.100.9",
       "max_devices": 120, "max_servers": 120}
VIEW = {"v": HUB}
seen = []
def fake(request, user, panel_port=None):
    seen.append(panel_port)
    if isinstance(VIEW["v"], Exception): raise VIEW["v"]
    return VIEW["v"]
network.easy_view = fake
auth.load_users = lambda: {"viewer1": {"role": "viewer"}, "boss": {"role": "admin"}, "ghost": {"role": "nobody"}}
roles.role_of = lambda u: (u or {}).get("role") if u and u.get("role") in roles.ROLES else None
who = {"u": "viewer1"}
app = FastAPI(); app.include_router(mobileapi.router); app.dependency_overrides[current_user] = lambda: who["u"]
@app.middleware("http")
async def rid(request, call_next):
    request.state.request_id = "r1"; request.state.phone = None; return await call_next(request)
c = TestClient(app, base_url="https://testserver:8443"); U = "/api/mobile/v1/vpn"

assert c.get("/api/mobile/v1/capabilities").json()["data"]["features"]["vpn"] is True

# the hub, as the viewer sees it
r = c.get(U); assert r.status_code == 200, r.text; save("vpn_hub_639", r)
j = r.json()["data"]
assert seen[-1] == 8443, seen                        # the panel's own port, for the "open its panel" links
assert j["state"] == "hub" and j["up"] and j["address"] == "10.77.0.1" and j["subnet"] == "10.77.0.0/24" and j["port"] == 51819
assert j["panel_url"] == "https://10.77.0.1:8443/" and j["via_vpn"] is True and j["hub"] is None
assert [p["name"] for p in j["devices"]] == ["Kofi's phone", "My-Laptop", "device"]        # an unnamed one gets a word, not ""
p0, p1, p2 = j["devices"]
assert p0["online"] and p0["seen_ago"] == 12 and p0["this_phone"] and p0["panel_url"] is None
assert not p1["online"] and p1["seen_ago"] == 4000 and not p1["this_phone"]
assert p2["seen_ago"] is None                       # never connected
assert j["servers"][0]["panel_url"] == "https://10.77.0.129:8443/" and j["servers"][0]["online"]
assert j["counts"] == {"devices": 3, "devices_online": 1, "servers": 1, "servers_online": 1, "max_devices": 120, "max_servers": 120}, j["counts"]
assert j["problems"] == [] and j["where"] == "Networking, Configuration, VPN"
assert j["panel_access"] == {"vpn_only": True, "pending": False, "port": 8443}, j["panel_access"]       # 6.44.0
# nothing secret or administrator-only leaves the server
text = json.dumps(j)
VIEW["v"] = {**HUB, "vpn_only": {"on": False, "pending": False, "outside": ["ufw allow 8443/tcp"], "port": 8443, "closed_by_default": True, "wanted": False}}
r = c.get(U); save("vpn_open_644", r); jo = r.json()["data"]
assert jo["panel_access"] == {"vpn_only": False, "pending": False, "port": 8443} and "ufw allow" not in json.dumps(jo), jo["panel_access"]     # never the rule text
VIEW["v"] = HUB
for bad in ("KEY", "public_key", "signin", "your_ip", "firewall", "16.192.106.140", "ufw", "outside"):
    assert bad not in text, bad

# a member
VIEW["v"] = MEMBER
r = c.get(U); save("vpn_member_639", r); j = r.json()["data"]
assert j["state"] == "member" and j["hub"] == {"endpoint": "16.192.106.140:51819", "online": True, "seen_ago": 40}
assert j["devices"] == [] and j["servers"] == [] and j["problems"] == [] and j["port"] is None
assert j["panel_access"] == {"vpn_only": None, "pending": False, "port": None}, j["panel_access"]       # firewall not read: unknown, not "open"
# off, and WireGuard missing
VIEW["v"] = OFF
r = c.get(U); save("vpn_off_639", r); j = r.json()["data"]
assert j["panel_access"] is None
assert j["state"] == "off" and j["address"] is None and j["panel_url"] is None and j["devices"] == [] and j["problems"] == [] and not j["up"]
VIEW["v"] = {**OFF, "available": False, "kernel": False}
j = c.get(U).json()["data"]; assert j["state"] == "unavailable" and j["kernel"] is False

# every problem the web page warns about, in its order
bad = {**HUB, "pending": {"until": 1}, "up": False, "firewall": {"active": True, "udp_open": False, "panel_open": False, "relay_rule": False},
       "rules_ok": False, "forwarding": False, "signin": {"enabled": True, "covered": False}}
VIEW["v"] = bad
r = c.get(U); save("vpn_problems_639", r); j = r.json()["data"]
assert [p["id"] for p in j["problems"]] == ["pending", "tunnel_down", "udp_closed", "rules_missing", "forwarding_off", "relay_rule_missing", "signin_blocks"], j["problems"]
assert all(p["where"] and p["text"] for p in j["problems"]) and "51819" in j["problems"][2]["text"] and "10.77.0.0/24" in j["problems"][-1]["text"]
VIEW["v"] = {**HUB, "isolated": False, "rules_ok": None}
assert [p["id"] for p in c.get(U).json()["data"]["problems"]] == ["unprotected"]
VIEW["v"] = {**HUB, "relay": False, "forwarding": None, "firewall": {**FW_OK, "relay_rule": False}}
assert c.get(U).json()["data"]["problems"] == []          # no servers joined: no relay, so no relay warnings
VIEW["v"] = {**HUB, "firewall": {"active": False, "udp_open": False, "panel_open": False, "relay_rule": False}}
assert c.get(U).json()["data"]["problems"] == []          # ufw off: nothing it could block
VIEW["v"] = {**MEMBER, "hub": {"endpoint": "1.2.3.4:51819", "online": False, "handshake_ago": None}}
assert [p["id"] for p in c.get(U).json()["data"]["problems"]] == ["never_connected"]
VIEW["v"] = {**MEMBER, "hub": {"endpoint": "1.2.3.4:51819", "online": False, "handshake_ago": 900}}
j = c.get(U).json()["data"]; assert j["problems"] == [] and j["hub"]["seen_ago"] == 900 and not j["hub"]["online"]

# odd values are tolerated, not invented
VIEW["v"] = {**HUB, "devices": [{"label": "x" * 200, "address": 5, "handshake_ago": -3, "rx": "lots", "online": "yes"}, "junk"], "servers": None, "max_devices": True}
j = c.get(U).json()["data"]
assert len(j["devices"]) == 1 and len(j["devices"][0]["name"]) == 64 and j["devices"][0]["address"] == "" and j["devices"][0]["seen_ago"] is None
assert j["devices"][0]["rx"] == 0 and j["servers"] == [] and j["counts"]["max_devices"] == 0
VIEW["v"] = {**HUB, "devices": [{"label": str(i), "address": f"10.77.0.{i}"} for i in range(400)]}
assert len(c.get(U).json()["data"]["devices"]) == MV.MAX_LIST

# a failing status read: the reason in the envelope, never a crash page
VIEW["v"] = HTTPException(502, "wg-status failed")
r = c.get(U); assert r.status_code == 502 and r.json()["ok"] is False and "wg-status failed" in r.json()["error"]["message"]
VIEW["v"] = RuntimeError("boom")
r = c.get(U); assert r.status_code == 502 and "could not read the VPN status" in r.json()["error"]["message"]

# an account without a valid role is refused; nothing can be changed from here
VIEW["v"] = HUB; who["u"] = "ghost"
assert c.get(U).status_code == 403
who["u"] = "boss"
for m in ("post", "put", "delete"):
    assert getattr(c, m)(U).status_code in (404, 405), m
print("vpn v1 ok")
