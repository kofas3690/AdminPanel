"""Quick VPN (6.37.0): the helper's wg-peer command, the honest errors for options that are not available yet,
the /api/network/vpn/easy/* routes (against a fake helper), and the page wiring.

Nothing here touches the real network: the helper runs against a fake `wg` program and a temporary key folder,
and the API runs against an in-memory stand-in for the helper."""
import base64, contextlib, hashlib, io, json, os, re, stat, subprocess, sys, tempfile, types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, str(ROOT))
fails = []


def check(cond, msg):
    if not cond:
        fails.append(msg)
        print("FAIL", msg)


def raises(fn, text, label):
    try:
        fn()
    except Exception as e:
        check(text in str(e), f"{label}: expected {text!r}, got {str(e)!r}")
        return
    check(False, f"{label}: expected an error containing {text!r}")


# ---------------------------------------------------------------- the helper
src = (ROOT / "packaging/live/sbin/adminpanel-net").read_text()
check(src.rstrip().endswith("\nmain()"), "the helper should end with main()")
ns = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-net", "exec"), ns)
check('"wg-peer": cmd_wg_peer' in src, "wg-peer is in the helper's command table")
check("adminpanel-net wg-peer" in (ROOT / "packaging/files/usr/share/adminpanel/sudoers/adminpanel-net").read_text(),
      "sudoers allows wg-peer")

tmp = Path(tempfile.mkdtemp())
fake = tmp / "fakewg"
fake.write_text(f"""#!{sys.executable}
import base64, hashlib, os, sys
a = sys.argv[1] if len(sys.argv) > 1 else ""
if a in ("genkey", "genpsk"):
    print(base64.b64encode(os.urandom(32)).decode())
elif a == "pubkey":
    s = sys.stdin.read().strip()
    print(base64.b64encode(hashlib.sha256(s.encode()).digest()).decode())
else:
    sys.exit(1)
""")
fake.chmod(0o755)
pub_of = lambda s: base64.b64encode(hashlib.sha256(s.strip().encode()).digest()).decode()
ns["WG"] = str(fake)
ns["WG_DIR"] = tmp / "wg"
ns["STATE_DIR"] = tmp
ns["LOCK_FILE"] = tmp / "net.lock"
ns["grp"] = types.SimpleNamespace(getgrnam=lambda n: types.SimpleNamespace(gr_gid=os.getgid()))
Bad = ns["Bad"]
ns["local_networks"] = lambda: []          # this machine may have no `ip` program; the checks that use it are not what is tested here
ns["route_dev"] = lambda ip: ""


def call(fn, req):
    old = sys.stdin
    sys.stdin = io.StringIO(json.dumps(req))
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            ns[fn]()
    finally:
        sys.stdin = old
    return json.loads(out.getvalue())


k = call("cmd_wg_key", {"op": "generate", "name": "adminvpn"})
kf = ns["WG_DIR"] / f"adminvpn.{k['id']}.key"
check(kf.is_file() and stat.S_IMODE(kf.stat().st_mode) == 0o640, "wg-key still stores a key, mode 640")
check(k["public"] == pub_of(kf.read_text()), "wg-key returns the matching public key")
imp = call("cmd_wg_key", {"op": "import-psk", "name": "adminvpn", "value": base64.b64encode(b"p" * 32).decode()})
check((ns["WG_DIR"] / f"adminvpn.{imp['id']}.psk").is_file() and imp["public"] == "", "wg-key import-psk still works")
raises(lambda: call("cmd_wg_key", {"op": "import-private", "name": "adminvpn", "value": "junk"}), "valid WireGuard key", "bad import")

spec = {"name": "adminvpn", "key_id": k["id"], "address": "10.77.0.2/32", "allowed": ["10.77.0.0/24"], "dns": ["1.1.1.1"],
        "endpoint": "203.0.113.10:51820", "keepalive": 25, "psk": True}
before = set(p.name for p in ns["WG_DIR"].iterdir())
r = call("cmd_wg_peer", spec)
conf = r["conf"]
secret = re.search(r"^PrivateKey = (\S+)$", conf, re.M)[1]
check(len(base64.b64decode(secret)) == 32, "the config has a real private key")
check(r["public_key"] == pub_of(secret), "the returned public key belongs to the config's private key")
check("Address = 10.77.0.2/32" in conf and "DNS = 1.1.1.1" in conf, "address and DNS are in the config")
check(f"PublicKey = {k['public']}" in conf, "the config trusts this server's public key")
check("AllowedIPs = 10.77.0.0/24" in conf and "Endpoint = 203.0.113.10:51820" in conf and "PersistentKeepalive = 25" in conf,
      "allowed networks, endpoint and keepalive are in the config")
psk = re.search(r"^PresharedKey = (\S+)$", conf, re.M)[1]
check(r["psk_id"] and (ns["WG_DIR"] / f"adminvpn.{r['psk_id']}.psk").read_text().strip() == psk, "the preshared key is stored under its id")
check(r["address"] == "10.77.0.2/32", "the address comes back")
for p in ns["WG_DIR"].iterdir():
    check(secret not in p.read_text(), f"the device's private key must not be stored ({p.name})")
check(set(p.name for p in ns["WG_DIR"].iterdir()) - before == {f"adminvpn.{r['psk_id']}.psk"}, "only the preshared key was stored")
r2 = call("cmd_wg_peer", {**spec, "psk": False, "dns": [], "keepalive": None, "address": "10.77.0.3"})
check("PresharedKey" not in r2["conf"] and "DNS" not in r2["conf"] and "PersistentKeepalive" not in r2["conf"] and r2["psk_id"] == ""
      and r2["address"] == "10.77.0.3/32", "optional lines are left out, a bare address becomes /32")
check(r2["public_key"] != r["public_key"], "every device gets its own key")

bad = [({"address": "10.77.0.2/24"}, "single address"), ({"address": ""}, "address"), ({"address": "nonsense"}, "invalid device address"),
       ({"address": "127.0.0.1"}, "not a usable"), ({"allowed": ["0.0.0.0/0"]}, "not available yet"), ({"allowed": ["::/0"]}, "not available yet"),
       ({"allowed": ["8.0.0.0/4"]}, "too broad"), ({"allowed": []}, "at least one network"), ({"allowed": ["bogus"]}, "invalid network"),
       ({"endpoint": ""}, "public address and port"), ({"endpoint": "no-port"}, "host:port"), ({"keepalive": 70000}, "keepalive"),
       ({"keepalive": True}, "keepalive"), ({"dns": ["not-an-ip"]}, "invalid IP"), ({"key_id": "ffffffff"}, "private key is missing"),
       ({"key_id": "../../etc"}, "private key is missing"), ({"name": "Bad Name"}, "invalid interface name"), ({"name": "lo"}, "invalid interface name")]
for change, text in bad:
    raises(lambda change=change: call("cmd_wg_peer", {**spec, **change}), text, f"wg-peer {change}")
raises(lambda: call("cmd_wg_peer", ["not", "a", "dict"]), "invalid request", "wg-peer list body")
ns["WG"] = str(tmp / "missing")
raises(lambda: call("cmd_wg_peer", spec), "not installed", "wg-peer without wireguard-tools")
ns["WG"] = str(fake)

# options the helper cannot carry out are refused, not silently dropped
item = {"key_id": k["id"], "listen_port": 51820, "addresses": ["198.18.77.1/24"], "dns": [], "mtu": None, "peers": []}
old = {"version": 1, "items": {}, "wireguard": {}}
ok = ns["validate_wg"]({"adminvpn": item}, {}, old, None)
check("adminvpn" in ok, "a plain interface still validates")
raises(lambda: ns["validate_wg"]({"adminvpn": {**item, "gateway": {"forward": True, "nat": False, "forward_in": False}}}, {}, old, None),
       "not available yet", "gateway forward")
raises(lambda: ns["validate_wg"]({"adminvpn": {**item, "gateway": {"nat": True}}}, {}, old, None), "not available yet", "gateway nat")
ok = ns["validate_wg"]({"adminvpn": {**item, "gateway": {"forward": False, "nat": False, "forward_in": False}, "bypass": []}}, {}, old, None)
check("adminvpn" in ok, "all-false gateway settings (what the page sends by default) still validate")
peer = {"label": "p", "public_key": r["public_key"], "psk_id": r["psk_id"], "endpoint": "", "allowed_ips": ["198.18.77.2/32"], "keepalive": None}
ok = ns["validate_wg"]({"adminvpn": {**item, "peers": [peer]}}, {}, old, None)
check(ok["adminvpn"]["peers"][0]["allowed_ips"] == ["198.18.77.2/32"], "a peer made by wg-peer validates")
raises(lambda: ns["validate_wg"]({"adminvpn": {**item, "peers": [{**peer, "full_tunnel": "ipv4"}]}}, {}, old, None),
       "not available yet", "full tunnel")

# ---------------------------------------------------------------- the API, against a stand-in for the helper
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth, ipallow, network
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app


def cli(ip): return TestClient(app, base_url="https://testserver", client=(ip, 5555))


def login(c, u, p):
    r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text; return c


class Fake:
    def __init__(self):
        self.reset()

    def reset(self):
        self.wg, self.pending, self.calls, self.fail_apply, self.n = {}, False, [], None, 0
        self.fwrules, self.fwactive, self.local = [], True, []
        self.live = {}                     # public key -> latest handshake (seconds ago)

    def pubs(self):
        return {it["key_id"]: "P" * 43 + "=" for it in self.wg.values()}

    def run(self, cmd, stdin=None, timeout=60):
        self.calls.append((cmd, json.loads(stdin) if stdin else None))
        out = lambda o, rc=0, err="": subprocess.CompletedProcess([cmd], rc, json.dumps(o) if not isinstance(o, str) else o, err)
        if cmd == "state":
            return out({"state": {"version": 1, "items": {}, "wireguard": self.wg},
                        "pending": {"seconds_left": 30} if self.pending else None, "physical": [], "wg": {"available": True, "public": self.pubs()}})
        if cmd == "wg-key":
            self.n += 1
            return out({"id": f"{self.n:08x}", "public": "K" * 43 + "="})
        if cmd == "wg-peer":
            self.n += 1
            s = json.loads(stdin)
            pk = base64.b64encode(hashlib.sha256(str(self.n).encode()).digest()).decode()
            return out({"conf": f"[Interface]\nPrivateKey = SECRET{self.n}\nAddress = {s['address']}\n[Peer]\nEndpoint = {s['endpoint']}\n",
                        "public_key": pk, "psk_id": f"{self.n + 100:08x}", "address": s["address"]})
        if cmd == "apply":
            if self.fail_apply:
                return out("", 2, self.fail_apply)
            self.wg = json.loads(stdin)["state"]["wireguard"]
            self.pending = True
            return out({"ok": True, "seconds": 60})
        if cmd == "confirm":
            if not self.pending:
                return out("", 2, "Nothing is waiting for confirmation")
            self.pending = False
            return out({"ok": True})
        if cmd == "wg-status":
            ifs = []
            for name, it in self.wg.items():
                ifs.append({"name": name, "public_key": "x", "listen_port": it["listen_port"],
                            "peers": [{"public_key": p["public_key"], "endpoint": "", "allowed_ips": p["allowed_ips"],
                                       "latest_handshake": 1000 - self.live[p["public_key"]] if p["public_key"] in self.live else 0,
                                       "rx": 2048, "tx": 4096, "keepalive": "25"} for p in it["peers"]]})
            return out({"available": True, "now": 1000, "interfaces": ifs})
        raise AssertionError("unexpected helper command " + cmd)

    def ufw(self, *args):
        self.calls.append(("ufw", list(args)))
        ok = lambda t="": subprocess.CompletedProcess(args, 0, t, "")
        if args[0] == "status":
            return ok("Status: active\n" if self.fwactive else "Status: inactive\n")
        if args[0] == "added":
            return ok("\n".join(self.fwrules) + "\n")
        port, proto = args[1], args[2]
        rule = f"ufw allow from {args[3]} to any port {port} proto {proto}" if len(args) > 3 else f"ufw allow {port}/{proto}"
        if args[0] == "allow":
            if rule not in self.fwrules:
                self.fwrules.append(rule)
        elif args[0] == "delete" and rule in self.fwrules:
            self.fwrules.remove(rule)
        return ok()

    def ipj(self, *a):
        if a[0] == "addr":
            return [{"ifname": "eth0", "addr_info": [{"local": x.split("/")[0], "prefixlen": int(x.split("/")[1])} for x in self.local]}]
        return []


F = Fake()
network.run = F.run
network.ipj = F.ipj
network.fw.run = F.ufw
network.kernel_has_wg = lambda: True

A = cli("203.0.113.7"); login(A, "boss", "Boss!pass123")
O = cli("203.0.113.8"); login(O, "ops", "Ops!pass1234")
BASE = "/api/network/vpn/easy"
post = lambda c, path, **b: c.post(BASE + path, json=b)

# off
r = A.get(BASE); j = r.json()
check(r.status_code == 200 and j["enabled"] is False and j["available"] is True, "status while off")
check("no-store" in r.headers.get("cache-control", ""), "status is not cached")
check(post(A, "/device", label="x", endpoint="1.2.3.4").status_code == 400, "no device before the VPN is on")
check(post(A, "/revoke", public_key="A" * 44).status_code == 400, "no revoke while off")
check(post(A, "/disable").status_code == 400, "no disable while off")
check(O.get(BASE).status_code == 200, "an operator can look")
for path, body in (("/enable", {}), ("/device", {"label": "x", "endpoint": "1.2.3.4"}), ("/revoke", {"public_key": "A" * 44}), ("/disable", {})):
    check(O.post(BASE + path, json=body).status_code == 403, f"an operator cannot change {path}")
check(len(F.wg) == 0, "nothing changed yet")

# turn on
check(post(A, "/enable", port=80).status_code == 422, "ports below 1024 are refused")
F.pending = True
check(post(A, "/enable").status_code == 400 and not F.wg, "refused while another change is waiting")
F.pending = False
F.local = ["10.77.0.55/24"]                        # the first choice is taken by a real network
r = post(A, "/enable", panel_port=8443); j = r.json()
check(r.status_code == 200 and j["subnet"] == "10.78.0.0/24" and j["address"] == "10.78.0.1", f"a free private network is picked: {r.text}")
it = F.wg["adminvpn"]
check(it["addresses"] == ["10.78.0.1/24"] and it["listen_port"] == 51820 and it["peers"] == [] and it["key_id"] == "00000001", f"interface settings: {it}")
names = [c[0] for c in F.calls if c[0] in ("wg-key", "apply", "confirm")]
check(names == ["wg-key", "apply", "confirm"] and not F.pending, f"key, apply, then keep: {names}")
ap = next(c[1] for c in F.calls if c[0] == "apply")
check(ap["scope"] == "vpn" and ap["admin_ip"] == "203.0.113.7" and 30 <= ap["timeout"] <= 600, "apply uses the VPN scope and the admin's address")
check("ufw allow 51820/udp" in F.fwrules and "ufw allow from 10.78.0.0/24 to any port 8443 proto tcp" in F.fwrules, f"firewall rules: {F.fwrules}")
check(j["firewall"] == {"udp": "ok", "panel": "ok"}, "firewall results are reported")
check(post(A, "/enable").status_code == 400, "turning on twice is refused")
audit = [json.loads(l) for l in open(os.path.join(d, "audit.log"))]
check(any(a["event"] == "vpn_easy_enable" and a["ok"] for a in audit), "turning on is audited")

# a failed apply is reported and nothing is kept
F.reset(); F.fail_apply = "the change failed and was rolled back: boom"
r = post(A, "/enable")
check(r.status_code == 400 and "rolled back: boom" in r.json()["detail"] and not F.wg, f"failure is shown: {r.text}")
check("confirm" not in [c[0] for c in F.calls], "nothing is confirmed after a failed apply")
check(F.fwrules == [], "no firewall rule is added after a failed apply")
F.fail_apply = None
F.reset(); post(A, "/enable", panel_port=8443)

# devices
bad_labels = ["", " ", "-lead", "a" * 41, "semi;colon", "new\nline", "<b>x</b>"]
for lab in bad_labels:
    r = post(A, "/device", label=lab, endpoint="203.0.113.10")
    check(r.status_code in (400, 422), f"bad label {lab!r} refused ({r.status_code})")
check(post(A, "/device", label="Phone", endpoint="").status_code == 422, "an empty address is refused")
r = post(A, "/device", label="Kofis phone", endpoint="203.0.113.10"); j = r.json()
check(r.status_code == 200 and j["address"] == "10.77.0.2" and "SECRET" in j["conf"], f"first device: {r.text[:200]}")
check("no-store" in r.headers.get("cache-control", ""), "the config is never cached")
check(isinstance(j["qr"], list) and j["qr"] and all(set(x) <= {"0", "1"} and len(x) == len(j["qr"]) for x in j["qr"]), "a square QR code comes back")
spec = next(c[1] for c in F.calls if c[0] == "wg-peer")
check(spec["address"] == "10.77.0.2/32" and spec["allowed"] == ["10.77.0.0/24"] and spec["endpoint"] == "203.0.113.10:51820"
      and spec["keepalive"] == 25 and spec["psk"] is True and spec["dns"] == [] and spec["name"] == "adminvpn", f"wg-peer request: {spec}")
peers = F.wg["adminvpn"]["peers"]
check(len(peers) == 1 and peers[0]["label"] == "Kofis phone", "the device name is stored")
check(peers[0]["allowed_ips"] == ["10.77.0.2/32"] and peers[0]["psk_id"] and peers[0]["keepalive"] is None and not F.pending, f"peer stored and kept: {peers}")
r = post(A, "/device", label="Laptop", endpoint="vpn.example.com:4000"); j2 = r.json()
check(j2["address"] == "10.77.0.3", "second device gets the next address")
check(next(c[1] for c in F.calls[::-1] if c[0] == "wg-peer")["endpoint"] == "vpn.example.com:4000", "an explicit port is kept")
check(post(A, "/device", label="laptop", endpoint="1.2.3.4").status_code == 400, "a duplicate name (any case) is refused")
post(A, "/device", label="V6", endpoint="2001:db8::1")
check(next(c[1] for c in F.calls[::-1] if c[0] == "wg-peer")["endpoint"] == "[2001:db8::1]:51820", "a bare IPv6 address gets brackets and a port")
check(network.with_port("[2001:db8::1]:99", 51820) == "[2001:db8::1]:99" and network.with_port("1.2.3.4", 5) == "1.2.3.4:5"
      and network.with_port("host.example:8", 5) == "host.example:8" and network.with_port(" host ", 5) == "host:5", "with_port cases")
audit = open(os.path.join(d, "audit.log")).read()
check("SECRET" not in audit and "PrivateKey" not in audit, "the audit log never holds a config or key")
check(any(json.loads(l)["event"] == "vpn_easy_device_added" for l in audit.splitlines()), "adding a device is audited")

# a full list
F.wg["adminvpn"]["peers"] = [{"label": f"d{i}", "public_key": "A" * 43 + "=", "psk_id": "", "endpoint": "", "allowed_ips": [f"10.77.0.{i + 2}/32"], "keepalive": None}
                             for i in range(network.EASY_DEVICES)]
check(post(A, "/device", label="one-too-many", endpoint="1.2.3.4").status_code == 400, "the device limit is enforced")
F.wg["adminvpn"]["peers"] = F.wg["adminvpn"]["peers"][:0] + peers + [
    {"label": "Laptop", "public_key": base64.b64encode(hashlib.sha256(b"laptop").digest()).decode(), "psk_id": "", "endpoint": "", "allowed_ips": ["10.77.0.3/32"], "keepalive": None}]

# status with devices
F.live = {peers[0]["public_key"]: 20}
j = A.get(BASE + "?panel_port=8443").json()
check(j["enabled"] and j["address"] == "10.77.0.1" and j["subnet"] == "10.77.0.0/24" and j["port"] == 51820 and j["up"] is True, f"status when on: {j}")
dv = {x["label"]: x for x in j["devices"]}
check(dv["Kofis phone"]["online"] is True and dv["Kofis phone"]["handshake_ago"] == 20, "a recent handshake shows as connected")
check(dv["Laptop"]["online"] is False and dv["Laptop"]["handshake_ago"] is None, "no handshake shows as never connected")
check(j["firewall"] == {"active": True, "udp_open": True, "panel_open": True}, f"firewall view: {j['firewall']}")
F.fwrules.clear()
j = A.get(BASE + "?panel_port=8443").json()
check(j["firewall"]["udp_open"] is False and j["firewall"]["panel_open"] is False, "a missing firewall rule is noticed")
j = A.get(BASE).json()
check(j["firewall"]["panel_open"] is False, "without a panel port nothing is claimed about it")
F.fwactive = False
check(A.get(BASE).json()["firewall"]["active"] is False, "an inactive firewall is reported")
F.fwactive = True

# sign-in list
ipallow.FILE.write_text(json.dumps({"enabled": True, "entries": ["203.0.113.0/24"]}))
j = A.get(BASE).json()
check(j["signin"] == {"enabled": True, "covered": False}, f"sign-in list without the VPN: {j['signin']}")
ipallow.FILE.write_text(json.dumps({"enabled": True, "entries": ["203.0.113.0/24", "10.77.0.0/16"]}))
check(A.get(BASE).json()["signin"] == {"enabled": True, "covered": True}, "sign-in list that covers the VPN")
os.remove(ipallow.FILE)
check(A.get(BASE).json()["signin"] == {"enabled": False, "covered": True}, "sign-in list off")

# revoke
key = peers[0]["public_key"]
check(post(A, "/revoke", public_key="B" * 44).status_code == 404, "an unknown device is a 404")
check(post(A, "/revoke", public_key="short").status_code == 422, "a malformed key is refused")
me = cli("10.77.0.2"); login(me, "boss", "Boss!pass123")
r = post(me, "/revoke", public_key=key)
check(r.status_code == 400 and "device you are using" in r.json()["detail"] and len(F.wg["adminvpn"]["peers"]) == 2, "you cannot remove the device you are on")
check(me.get(BASE).json()["devices"][0]["you"] is True and me.get(BASE).json()["via_vpn"] is True, "the page is told which device is yours")
r = post(A, "/revoke", public_key=key)
check(r.status_code == 200 and all(p["public_key"] != key for p in F.wg["adminvpn"]["peers"]) and not F.pending, "a device is removed and the change kept")
check(post(A, "/revoke", public_key=key).status_code == 404, "removing twice is a 404")

# turn off
r = post(me, "/disable")
check(r.status_code == 400 and "connected through the VPN" in r.json()["detail"] and "adminvpn" in F.wg, "you cannot turn it off from inside it")
F.fwrules[:] = ["ufw allow 51820/udp", "ufw allow from 10.77.0.0/24 to any port 8443 proto tcp"]
r = post(A, "/disable", panel_port=8443)
check(r.status_code == 200 and F.wg == {} and not F.pending, "turning off removes the interface")
check(F.fwrules == [], f"the firewall rules go with it: {F.fwrules}")
check(A.get(BASE).json()["enabled"] is False, "status is off again")
check(not [a for a in map(json.loads, open(os.path.join(d, "audit.log"))) if a["event"] == "vpn_easy_disable" and not a["ok"]], "turning off is audited as ok")

# other VPN interfaces are left alone
F.reset()
F.wg = {"other": {"key_id": "0000aaaa", "listen_port": 51821, "addresses": ["10.9.0.1/24"], "dns": [], "mtu": None, "peers": []}}
post(A, "/enable")
check("other" in F.wg and "adminvpn" in F.wg, "an existing VPN interface is kept")
F.local = []
check(F.wg["adminvpn"]["addresses"] == ["10.77.0.1/24"], "and its network is not reused")
post(A, "/disable")
check(list(F.wg) == ["other"], "turning off removes only the quick VPN")

# ---------------------------------------------------------------- the page
html = (ROOT / "static/vpn.html").read_text()
js = (ROOT / "static/page/vpneasy.js").read_text()
check('id="qv"' in html and 'id="devdlg"' in html, "vpn.html has the Quick VPN card and the device window")
check(html.index('/page/vpn.js"') < html.index('/page/vpneasy.js"'), "vpneasy.js loads after vpn.js")
check(not re.search(r"#devdlg\s*\{[^}]*display\s*:", html), "the device window has no display of its own (a closed dialog must stay closed)")
check("innerHTML" not in js, "device names are shown as text, never as markup")
check("/api/network/vpn/easy" in js and "wipe()" in js and 'addEventListener("close"' in js, "the page calls the API and wipes the config on close")
check('value="all"' not in html and 'reach === "all"' not in (ROOT / "static/page/vpn.js").read_text(), "the peer generator no longer offers 'everything'")
check("page/vpneasy.js" in (ROOT / "packaging/build.sh").read_text(), "the build checks the new script is there")
r = subprocess.run(["node", "--check", str(ROOT / "static/page/vpneasy.js")], capture_output=True, text=True)
check(r.returncode == 0, "vpneasy.js has a syntax error: " + r.stderr[:200])
check("wireguard-tools" in (ROOT / "packaging/build.sh").read_text() and "wg:WireGuard" in (ROOT / "packaging/files/usr/sbin/adminpanel-selfcheck").read_text(),
      "wireguard-tools is in the package's dependencies and the self-check")

if fails:
    print(len(fails), "FAILED")
    sys.exit(1)
print("VPN EASY OK")
