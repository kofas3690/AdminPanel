"""7.9.75: a joined server's own panel port on the Quick VPN hub. Its link on the hub's page and on phones used the hub's
own port, so a server whose panel moved (adminpanel-setup tls --port N) had a link that went nowhere. Now the hub keeps
each server's port (Panel port, administrators), checks in the background that an AdminPanel answers there, and says
when nothing does; the joined server's setup says to set it there."""
import json, os, subprocess, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import fleet, vpnpanels as V, network, mobilevpn as MV, audit as A
from auth import current_user

# ---- the check, with fleet.ask in place of the network
ASKED = []
ANSWER = {"https://10.77.0.129:9443/": "up", "https://10.77.0.130:8443/": "not_adminpanel"}
SLOW = {"https://10.77.0.129:8443/"}
def ask(url, pin=None):
    ASKED.append(url)
    if url in SLOW:
        time.sleep(0.3)             # a panel that takes a moment: the page must not wait for it
    return {"status": ANSWER.get(url, "down")}
fleet.ask = ask
K1, K2, KD = "A" * 43 + "=", "B" * 43 + "=", "C" * 43 + "="
check(V.port_of(K1, 8443) == 8443, "a server without its own port uses this panel's")
V.set_port(K1, 9443)
check(V.port_of(K1, 8443) == 9443, "its own port once set, kept by its public key")
V.ports[K2] = "x"
check(V.port_of(K2, 8443) == 8443, "an odd stored value is ignored")
check(V.status("10.77.0.129", 9443, online=False) is None and not ASKED, "a server that is not connected is not checked")
check(V.status("10.77.0.129", 9443, wait=True) == "up" and ASKED == ["https://10.77.0.129:9443/"], "an AdminPanel answers: up")
check(V.status("10.77.0.129", 9443) == "up" and len(ASKED) == 1, "checked at most once a minute")
st = V.status("10.77.0.129", 8443)
check(st == "checking", f"the first check of a new port runs in the background, the page does not wait: {st}")
for _ in range(50):
    if V.status("10.77.0.129", 8443) != "checking":
        break
    time.sleep(0.05)
check(V.status("10.77.0.129", 8443) == "down", "nothing answers on the old port: down")
check(V.status("10.77.0.130", 8443, wait=True) == "not_adminpanel", "something else answers: not_adminpanel")
V._seen[("10.77.0.129", 9443)] = (time.time() - V.CHECK_EVERY - 1, "down")
check(V.status("10.77.0.129", 9443, wait=True) == "up", "an old result is checked again")
ANSWER["https://10.77.0.129:9443/"] = "cert_changed"
check(V.recheck("10.77.0.129", 9443) == "up", "a panel with a new certificate still answers (the hub keeps no pin for it)")

# ---- the hub's page: each server's own port and what answers there
STATE = {"state": {"wireguard": {"adminvpn": {
    "addresses": ["10.77.0.1/24"], "listen_port": 51820, "isolate": True, "key_id": "k",
    "peers": [{"label": "debian", "public_key": K1, "allowed_ips": ["10.77.0.129/32"]},
              {"label": "web2", "public_key": K2, "allowed_ips": ["10.77.0.130/32"]},
              {"label": "phone", "public_key": KD, "allowed_ips": ["10.77.0.3/32"]}]}}},
    "wg": {"available": True, "public": {"k": "HUBKEY"}}, "pending": None}
WG = {"now": 1000, "interfaces": [{"name": "adminvpn", "peers": [{"public_key": k, "latest_handshake": 990, "rx": 1, "tx": 2} for k in (K1, K2, KD)]}]}
def run(cmd, stdin=None, timeout=60):
    if cmd == "state":
        return subprocess.CompletedProcess(cmd, 0, json.dumps(STATE), "")
    if cmd == "wg-status":
        return subprocess.CompletedProcess(cmd, 0, json.dumps(WG), "")
    return subprocess.CompletedProcess(cmd, 1, "", "not in this test")
network.run = run
network.firewall_view = lambda *a: {}
network.rules_view = lambda it: True
network.signin_view = lambda net: None
network.vpnonly_view = lambda net: None
network.my_role = lambda u: "admin"
class Req:
    class url:
        hostname = "hub.example"
    class client:
        host = "198.51.100.9"
ANSWER["https://10.77.0.129:9443/"] = "up"
V._seen.clear()
for _ in range(2):
    v = network.easy_view(Req, "boss", 8443)
    time.sleep(0.2)
v = network.easy_view(Req, "boss", 8443)
srv = {s["label"]: s for s in v["servers"]}
check(set(srv) == {"debian", "web2"} and [x["label"] for x in v["devices"]] == ["phone"], "servers and devices as before")
check(srv["debian"]["panel_port"] == 9443 and srv["web2"]["panel_port"] == 8443, f"each server's own port, else this panel's: {srv}")
check(srv["debian"]["panel"] == "up" and srv["web2"]["panel"] == "not_adminpanel", f"what answers there: {srv}")
check("panel_port" not in v["devices"][0], "devices get no panel port")

# ---- the phone's VPN screen
j = MV.shape(v, 8443)
ps = {s["name"]: s for s in j["servers"]}
check(ps["debian"]["panel_url"] == "https://10.77.0.129:9443/" and ps["debian"]["panel"] == "up", f"the phone's link uses the server's own port: {ps['debian']}")
check(ps["web2"]["panel_url"] == "https://10.77.0.130:8443/" and ps["web2"]["panel"] == "not_adminpanel", "else this panel's, with what answers")
check(MV._peer({"address": "10.77.0.131", "panel_port": True, "panel": "rm -rf"}, "server", 8443) ["panel_url"] == "https://10.77.0.131:8443/"
      and MV._peer({"address": "10.77.0.131", "panel": "rm -rf"}, "server", 8443)["panel"] is None, "odd values are not passed on")
check("panel" not in j["devices"][0], "devices get no panel field")

# ---- setting a server's port
app = FastAPI(); app.include_router(network.router); app.dependency_overrides[current_user] = lambda: "boss"
c = TestClient(app, client=("198.51.100.9", 4444))
P = "/api/network/vpn/easy/server-port"
r = c.post(P, json={"public_key": K2, "port": 9443})
check(r.status_code == 200 and r.json()["panel_port"] == 9443 and r.json()["panel"] == "down" and V.port_of(K2, 8443) == 9443,
      f"set, checked at once, and the answer says what it found: {r.text}")
check(c.post(P, json={"public_key": KD, "port": 9443}).status_code == 400, "a device has no panel")
check(c.post(P, json={"public_key": "D" * 43 + "=", "port": 9443}).status_code == 404, "a key not in this VPN: 404")
check(c.post(P, json={"public_key": K1, "port": 70000}).status_code == 422 and c.post(P, json={"public_key": K1, "port": 0}).status_code == 422, "1 to 65535 only")
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "vpn_easy_server_port"]
check(len(rows) == 1 and rows[0]["label"] == "web2" and rows[0]["port"] == 9443, f"recorded in the audit log: {rows}")
STATE["state"]["wireguard"]["adminvpn"]["quick"] = "member"
check(c.post(P, json={"public_key": K1, "port": 9443}).status_code == 400, "a server that joined another VPN has nothing to set")
del STATE["state"]["wireguard"]["adminvpn"]["quick"]
import roles
check(any("/api/network/vpn/easy/server-port".startswith(x) for x in roles.ADMIN_WRITE), "administrators only, as the rest of the VPN page")

# ---- the web page and the joined server's setup
js = Path("static/page/vpneasy.js").read_text()
check("x.panel_port || PANEL_PORT" in js and "/api/network/vpn/easy/server-port" in js and "Nothing answers on port " in js,
      "the page links each server at its own port, warns when nothing answers, and has Panel port")
sh = Path("packaging/files/usr/sbin/adminpanel-setup").read_text()
check("set this server's Panel port to $port" in sh and "dev adminvpn" in sh, "the joined server's setup says to set the port on the VPN server")
check("change the address to the new port; no new code is needed" in sh, "and how a phone follows the new port")
r = subprocess.run(["bash", "-n", "packaging/files/usr/sbin/adminpanel-setup"], capture_output=True, text=True)
check(r.returncode == 0, f"the setup script parses: {r.stderr}")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
