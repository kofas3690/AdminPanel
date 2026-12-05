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
# The helper makes its key folder and keys owned by root. Only root may do that, and the test runs as a normal user too
# (tools/release-check.sh). So the helper gets an `os` whose chown keeps the owner and still sets the group (one of the
# test user's own, which is allowed), and every owner it asked for is recorded and checked to be root.
owners = []
_os = types.ModuleType("os")
_os.__dict__.update({k: v for k, v in vars(os).items() if not k.startswith("__")})
def _chown(path, uid, gid, *a, **k):
    owners.append(uid); return os.chown(path, -1 if os.geteuid() else uid, gid, *a, **k)
def _fchown(fd, uid, gid):
    owners.append(uid); return os.fchown(fd, -1 if os.geteuid() else uid, gid)
_os.chown, _os.fchown = _chown, _fchown
ns["os"] = _os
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
_old_umask = os.umask(0o077)                     # what the panel's service runs with (UMask=0077)
try:
    k_um = call("cmd_wg_key", {"op": "generate", "name": "umasktest"})
finally:
    os.umask(_old_umask)
kum = ns["WG_DIR"] / f"umasktest.{k_um['id']}.key"
check(stat.S_IMODE(kum.stat().st_mode) == 0o640, f"with the service's umask 077 a key is still 0640, not {oct(stat.S_IMODE(kum.stat().st_mode))}")
kum.chmod(0o600)                                  # a key stored by 6.38.1 or older
ns["fix_key_modes"]()
check(stat.S_IMODE(kum.stat().st_mode) == 0o640, "fix_key_modes repairs a 0600 key")
check(owners and set(owners) == {0}, f"the helper asks for root as the owner of the key folder and keys, got {sorted(set(owners))}")
_h = (ROOT / "packaging/live/sbin/adminpanel-net").read_text()
check(_h.count("fix_key_modes()\n") >= 2 and _h.index("fix_key_modes()\n            reload_and_reconfigure") > 0, "apply and rollback repair key modes before networkd reads them")
kum.unlink()
check(k["public"] == pub_of(kf.read_text()), "wg-key returns the matching public key")
imp = call("cmd_wg_key", {"op": "import-psk", "name": "adminvpn", "value": base64.b64encode(b"p" * 32).decode()})
check((ns["WG_DIR"] / f"adminvpn.{imp['id']}.psk").is_file() and imp["public"] == "", "wg-key import-psk still works")
raises(lambda: call("cmd_wg_key", {"op": "import-private", "name": "adminvpn", "value": "junk"}), "valid WireGuard key", "bad import")
# 7.9.2: a key made for a change that failed is deleted at once, but never one in use
spare = call("cmd_wg_key", {"op": "generate", "name": "adminvpn"})
sf = ns["WG_DIR"] / f"adminvpn.{spare['id']}.key"
f = call("cmd_wg_key", {"op": "forget", "name": "adminvpn", "value": spare["id"]})
check(not sf.exists() and f["deleted"] == [sf.name], f"forget deletes an unused key {f}")
used = call("cmd_wg_key", {"op": "generate", "name": "adminvpn"})
real_load = ns["load_state"]                 # the state, without writing the real /var/lib/adminpanel
ns["load_state"] = lambda path=None: {"version": 1, "items": {}, "wireguard": {"adminvpn": {"key_id": used["id"], "addresses": ["10.77.0.1/24"], "peers": []}}}
f = call("cmd_wg_key", {"op": "forget", "name": "adminvpn", "value": used["id"]})
check((ns["WG_DIR"] / f"adminvpn.{used['id']}.key").exists() and f["deleted"] == [], "a key the state uses is kept")
ns["load_state"] = real_load
(ns["WG_DIR"] / f"adminvpn.{used['id']}.key").unlink()
raises(lambda: call("cmd_wg_key", {"op": "forget", "name": "adminvpn", "value": "../../etc"}), "invalid key id", "only a key id is accepted")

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
raises(lambda: call("cmd_wg_peer", {**spec, "endpoint": "10.77.0.1:51820"}), "inside the VPN", "the helper refuses an endpoint inside the allowed networks")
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


# ---------------------------------------------------------------- 6.37.1: isolation, key limits, key cleanup, port digits
plain = ns["validate_wg"]({"adminvpn": item}, {}, old, None)["adminvpn"]
iso = ns["validate_wg"]({"adminvpn": {**item, "isolate": True}}, {}, old, None)["adminvpn"]
check(plain["isolate"] is False and iso["isolate"] is True, "isolate defaults to off and is kept when on")
raises(lambda: ns["validate_wg"]({"adminvpn": {**item, "isolate": "yes"}}, {}, old, None), "invalid isolate", "isolate must be true or false")
k1 = call("cmd_wg_key", {"op": "generate", "name": "wg1"})
other = {**item, "key_id": k1["id"], "addresses": ["198.18.78.1/24"], "listen_port": 51821, "isolate": True}
raises(lambda: ns["validate_wg"]({"adminvpn": {**item, "isolate": True}, "wg1": other}, {}, old, None), "only one", "two isolated interfaces")
net_iso, net_plain = ns["render_wg_network"]("adminvpn", iso), ns["render_wg_network"]("adminvpn", plain)
check("\n[RoutingPolicyRule]\nIncomingInterface=adminvpn\nTable=7077\nPriority=77\n" in net_iso
      and "\n[Route]\nType=unreachable\nDestination=0.0.0.0/0\nTable=7077\n" in net_iso, "an isolated VPN gets the routing rule and the unreachable route")
check("RoutingPolicyRule" not in net_plain and "unreachable" not in net_plain, "a VPN without isolate gets neither")
check(all(l == "" or l.startswith(("#", "[")) or re.fullmatch(r"[A-Za-z]+=\S+", l) for l in net_iso.splitlines()), "the .network file has only plain Key=value lines")
check(ns["norm_endpoint"]("203.0.113.10:51820")[0] == "203.0.113.10:51820", "a normal endpoint is unchanged")
for bad in ("203.0.113.10:²", "203.0.113.10:٥١", "[2001:db8::1]:٥", "h.example:١٢"):
    raises(lambda bad=bad: ns["norm_endpoint"](bad), "host:port", f"a port with non-ASCII digits {bad!r} is refused cleanly")

# 60 devices fit: keys in use do not count towards the limit, unused ones still do
st_file = tmp / "state.json"
orig_load = ns["load_state"]
ns["load_state"] = lambda path=None: orig_load(path or st_file)       # load_state's default path is fixed when the helper loads
ns["WG_DIR"] = tmp / "wg3"
k3 = call("cmd_wg_key", {"op": "generate", "name": "adminvpn"})
state = {"version": 1, "items": {}, "wireguard": {"adminvpn": {"key_id": k3["id"], "listen_port": 51820, "addresses": ["10.77.0.1/24"],
                                                               "dns": [], "mtu": None, "peers": []}}}
st_file.write_text(json.dumps(state))
made = 0
try:
    for i in range(2, 62):
        rr = call("cmd_wg_peer", {**spec, "key_id": k3["id"], "address": f"10.77.0.{i}/32"})
        state["wireguard"]["adminvpn"]["peers"].append({"label": f"d{i}", "public_key": rr["public_key"], "psk_id": rr["psk_id"],
                                                        "endpoint": "", "allowed_ips": [rr["address"]], "keepalive": None})
        st_file.write_text(json.dumps(state))             # applied: its preshared key is now in use
        made += 1
except Bad as e:
    print("stopped:", e)
check(made == 60, f"60 devices fit (made {made})")
spare = 0
try:
    for _ in range(45):
        call("cmd_wg_peer", {**spec, "key_id": k3["id"], "address": "10.77.0.200/32"})     # made but never applied
        spare += 1
except Bad as e:
    check("not in use" in str(e), "the limit message says it is about unused keys")
check(spare == ns["SPARE_KEYS"], f"unused keys are still capped at {ns['SPARE_KEYS']} (made {spare})")
for f in ns["WG_DIR"].glob("adminvpn.*.psk"):           # tidy up the unused ones before the next part
    if f.name not in ns["referenced_keys"](state):
        f.unlink()

# keeping a change deletes the keys it stopped using; drafts and keys in use stay
snap = tmp / "snap"
snap.mkdir()
(snap / "network.json").write_text(json.dumps(state))
removed = state["wireguard"]["adminvpn"]["peers"][:5]
state["wireguard"]["adminvpn"]["peers"] = state["wireguard"]["adminvpn"]["peers"][5:]
st_file.write_text(json.dumps(state))
draft = call("cmd_wg_key", {"op": "import-psk", "name": "adminvpn", "value": base64.b64encode(b"d" * 32).decode()})
ns["PENDING"] = tmp / "net-pending"
ns["PENDING"].write_text(json.dumps({"drop": []}))
ns["SNAP_DIR"] = snap
orig_run = ns["run"]
ns["run"] = lambda *a: subprocess.CompletedProcess(a, 0, "", "")   # systemctl stop
try:
    call("cmd_confirm", {})
finally:
    ns["run"] = orig_run
gone = [ns["WG_DIR"] / f"adminvpn.{q['psk_id']}.psk" for q in removed]
kept = [ns["WG_DIR"] / f"adminvpn.{q['psk_id']}.psk" for q in state["wireguard"]["adminvpn"]["peers"]]
check(not any(g.exists() for g in gone), "removed devices' preshared keys are deleted when the change is kept")
check(all(x.exists() for x in kept) and (ns["WG_DIR"] / f"adminvpn.{k3['id']}.key").exists(), "keys still in use are kept")
check((ns["WG_DIR"] / f"adminvpn.{draft['id']}.psk").exists(), "a recent draft key is kept")
check(not ns["PENDING"].exists() and not snap.exists(), "confirm clears the pending change and the snapshot")
ns["load_state"] = orig_load

# ---------------------------------------------------------------- 6.38.4: peers change in place (no drop for the others)
ns["WG_DIR"] = tmp / "wg"                       # where the keys of `item` and `peer` live
nd1 = ns["render_wg_netdev"]("adminvpn", {**item, "peers": [peer]})
nd2 = ns["render_wg_netdev"]("adminvpn", {**item, "peers": []})
nd3 = ns["render_wg_netdev"]("adminvpn", {**item, "listen_port": 51999, "peers": [peer]})
check(ns["netdev_head"](nd1) == ns["netdev_head"](nd2) and ns["netdev_head"](nd1) != ns["netdev_head"](nd3),
      "a peer change leaves the interface part alone; a port change does not")
conf = ns["wg_conf_from_netdev"](nd1)
check(conf.startswith("[Interface]\nPrivateKey = ") and "ListenPort = 51820" in conf and f"PublicKey = {peer['public_key']}" in conf
      and "PresharedKey = " in conf and "AllowedIPs = 198.18.77.2/32" in conf and "File" not in conf, "the in-place config has the keys read in")
check(all(re.fullmatch(r"\[(Interface|Peer)\]|[A-Za-z]+ = [A-Za-z0-9+/=.:,\[\]/ ]+|", l) for l in conf.splitlines()), "and only plain key = value lines")
texts = {"old": {"wgx": nd1, "wgy": nd1, "wgz": None}, "new": {"wgx": nd2, "wgy": nd3, "wgz": nd1}}
real_exists = Path.exists
try:
    Path.exists = lambda self: True if str(self).startswith("/sys/class/net/") or str(self) == ns["WG"] else real_exists(self)
    rb, live = ns["split_changes"](["wgx", "wgy", "wgz"], lambda n: texts["old"][n], lambda n: texts["new"][n])
finally:
    Path.exists = real_exists
check(live == ["wgx"] and rb == ["wgy", "wgz"], f"peers only: in place; port changed or new: recreated ({rb}, {live})")
rb, live = ns["split_changes"](["wgx"], lambda n: texts["old"][n], lambda n: texts["new"][n])
check(rb == ["wgx"] and live == [], "an interface that is not running is recreated, never patched")
_h = (ROOT / "packaging/live/sbin/adminpanel-net").read_text()
check("live_sync(peers_only)" in _h and "for n in rebuild:" in _h and "live_sync([n for n in peers_back" in _h,
      "apply and rollback both update peers in place and recreate only what must be")

# ---------------------------------------------------------------- 6.38.0: roles, relay, the rule set, forwarding
ns["WG_DIR"] = tmp / "wg"                       # where the interface key in `item` lives
v = lambda extra: ns["validate_wg"]({"adminvpn": {**item, "addresses": ["10.77.0.1/24"], **extra}}, {}, old, None)["adminvpn"]
check(v({})["quick"] == "" and v({})["relay"] is None, "role and relay default to none")
check(v({"quick": "member", "isolate": True})["quick"] == "member", "a member role is kept")
raises(lambda: v({"quick": "boss"}), "role", "an unknown role is refused")
hubv = v({"isolate": True, "quick": "hub", "relay": {"servers": "10.77.0.128/25"}})
check(hubv["relay"] == {"servers": "10.77.0.128/25"}, "a relay is kept")
for bad, text in (({"relay": {"servers": "10.77.0.128/25"}}, "isolated"), ({"isolate": True, "relay": {"servers": "10.88.0.128/25"}}, "part of"),
                  ({"isolate": True, "relay": {"servers": "10.77.0.0/24"}}, "/25 to /30"), ({"isolate": True, "relay": {"servers": "10.77.0.0/23"}}, "/25 to /30"),
                  ({"isolate": True, "relay": {"servers": "10.77.0.129/25"}}, "invalid relay network"), ({"isolate": True, "relay": "x"}, "invalid relay")):
    raises(lambda bad=bad: v(bad), text, f"a bad relay {bad} is refused")
check(ns["MAX_PEERS"] >= 240, "a VPN can hold 120 devices and 120 servers")
iso_txt = ns["render_wg_network"]("adminvpn", v({"isolate": True}))
relay_txt = ns["render_wg_network"]("adminvpn", hubv)


def rules_of(text):
    out, sec, cur = [], None, {}
    for line in text.splitlines() + ["[End]"]:
        if line.startswith("["):
            if sec in ("RoutingPolicyRule", "Route") and cur:
                out.append((sec, cur))
            sec, cur = line.strip("[]"), {}
        elif "=" in line and not line.startswith("#"):
            k, val = line.split("=", 1)
            cur[k] = val
    return out


ri = rules_of(iso_txt)
check([(r[1].get("Priority"), r[1].get("IncomingInterface"), r[1].get("Table")) for r in ri if r[0] == "RoutingPolicyRule"]
      == [("74", "lo", "main"), ("77", "adminvpn", "7077"), ("78", None, "7079")], f"without a relay: rules 74, 77, 78 ({ri})")
check([r[1] for r in ri if r[0] == "Route" and r[1].get("Table") in ("7077", "7079")]
      == [{"Type": "unreachable", "Destination": "0.0.0.0/0", "Table": "7077"}, {"Type": "unreachable", "Destination": "0.0.0.0/0", "Table": "7079"}],
      "without a relay: tables 7077 and 7079 only refuse")
rr = rules_of(relay_txt)
check([(r[1].get("Priority"), r[1].get("From"), r[1].get("Table")) for r in rr if r[0] == "RoutingPolicyRule"]
      == [("74", None, "main"), ("76", "10.77.0.128/25", "7078"), ("77", None, "7077"), ("78", None, "7079")], f"with a relay: rules 74, 76, 77, 78 ({rr})")
routes = [r[1] for r in rr if r[0] == "Route" and r[1].get("Table")]
check({"Destination": "10.77.0.0/24", "Table": "7078"} in routes and {"Destination": "10.77.0.128/25", "Table": "7077"} in routes
      and not any(r.get("Table") == "7077" and r.get("Destination") == "10.77.0.0/24" for r in routes),
      "with a relay: servers may reach the VPN, anyone may reach the servers, devices never each other")
check(all(r.get("Type") == "unreachable" for r in routes if r.get("Destination") == "0.0.0.0/0") and
      sum(1 for r in routes if r.get("Destination") == "0.0.0.0/0") == 3, "every rule table ends in 'unreachable'")
check("Forwarding" not in relay_txt and "IPForward" not in relay_txt, "the .network sets no forwarding key (per-interface forwarding comes from sysctl)")

# sync_relay: the sysctl file and the firewall rule, against a fake ufw
fake_ufw = tmp / "fakeufw"
ufw_log = tmp / "ufw.log"
fake_ufw.write_text(f"""#!{sys.executable}
import sys
args = sys.argv[1:]
open({str(ufw_log)!r}, "a").write(" ".join(args) + "\\n")
if args == ["show", "added"]:
    print(open({str(tmp / 'ufw.rules')!r}).read() if __import__("os").path.exists({str(tmp / 'ufw.rules')!r}) else "")
""")
fake_ufw.chmod(0o755)
ns["UFW"] = str(fake_ufw)
ns["SYSCTL_FILE"] = tmp / "60-adminpanel-vpn.conf"
w = ns["sync_relay"]({"wireguard": {"adminvpn": hubv, "wg0": {**item, "isolate": False}}})
check(w == [], f"sync_relay reports no problems: {w}")
check(ns["SYSCTL_FILE"].read_text().splitlines()[-1] == "net.ipv4.conf.adminvpn.forwarding = 1", "forwarding is switched on for adminvpn only, at boot too")
check(oct(ns["SYSCTL_FILE"].stat().st_mode & 0o777) == "0o644", "the sysctl file is 0644")
log = ufw_log.read_text().splitlines()
check("route allow in on adminvpn out on adminvpn comment adminpanel vpn relay" in log, f"the firewall gets the relay rule: {log}")
ufw_log.unlink()
(tmp / "ufw.rules").write_text("ufw allow 51820/udp\nufw route allow in on adminvpn out on adminvpn comment 'adminpanel vpn relay'\n")
ns["sync_relay"]({"wireguard": {"adminvpn": hubv}})
check(ufw_log.read_text().splitlines() == ["show added"], "an existing relay rule is not added twice")
ufw_log.unlink()
ns["sync_relay"]({"wireguard": {"adminvpn": v({"isolate": True})}})
check(not ns["SYSCTL_FILE"].exists(), "without a relay the sysctl file goes")
check("--force route delete allow in on adminvpn out on adminvpn" in ufw_log.read_text(), "and the relay rule is removed")
ufw_log.unlink()
(tmp / "ufw.rules").write_text("ufw route allow in on eth0 out on eth1 comment 'adminpanel vpn relay'\nufw route allow in on adminvpn out on adminvpn\n")
ns["sync_relay"]({"wireguard": {}})
check(ufw_log.read_text().splitlines() == ["show added"], "rules that are not exactly ours (other interfaces, no comment) are left alone")
ns["UFW"] = str(tmp / "no-ufw-here")
check(ns["sync_relay"]({"wireguard": {"adminvpn": hubv}}) == [], "no ufw installed: forwarding is still set, no error")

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
        self.vo_pending = False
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
            priv = base64.b64encode(hashlib.sha256(f"priv{self.n}".encode()).digest()).decode()
            psk = base64.b64encode(hashlib.sha256(f"psk{self.n}".encode()).digest()).decode()
            conf = (f"[Interface]\nPrivateKey = {priv}\nAddress = {s['address']}\n# SECRET{self.n}\n\n[Peer]\nPublicKey = {'H' * 43}=\n"
                    f"PresharedKey = {psk}\nAllowedIPs = {', '.join(s['allowed'])}\nEndpoint = {s['endpoint']}\nPersistentKeepalive = 25\n")
            return out({"conf": conf, "public_key": pk, "psk_id": f"{self.n + 100:08x}", "address": s["address"]})
        if cmd == "apply":
            if self.fail_apply:
                return out("", 2, self.fail_apply)
            if self.pending:
                return out("", 2, "A previous change is still waiting to be kept or reverted")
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
        if args[0].startswith("vpnonly-"):                 # 6.42.0: the helper's own logic is tested in test_vpn_only.py
            net = args[1] if len(args) > 1 else None
            outside = [r for r in self.fwrules if " 8443" in r and (net is None or f"from {net} " not in r)]
            vpn = any(net and f"from {net} " in r and " 8443 " in r + " " for r in self.fwrules)
            if args[0] == "vpnonly-status":
                return ok(json.dumps({"port": 8443, "pending": self.vo_pending, "outside": outside, "vpn_rule": vpn, "closed_by_default": True}))
            if args[0] == "vpnonly-on":
                self.vo_pending = True
                for r in outside:
                    self.fwrules.remove(r)
                if not vpn:
                    self.fwrules.append(f"ufw allow from {net} to any port 8443 proto tcp")
                return ok(json.dumps({"changed": True, "removed": outside, "port": 8443, "seconds": 120}))
            if args[0] == "vpnonly-keep":
                if not self.vo_pending:
                    return subprocess.CompletedProcess(args, 2, "", "Nothing is waiting to be kept: the change was already undone.")
                self.vo_pending = False
                return ok(json.dumps({"kept": True, "closed": 1}))
            if args[0] == "vpnonly-off":
                self.vo_pending = False
                if "ufw allow 8443/tcp" not in self.fwrules:
                    self.fwrules.append("ufw allow 8443/tcp")
                return ok(json.dumps({"open": True, "port": 8443}))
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
check(network.kernel_has_wg() in (True, None), "the WireGuard check never claims a missing module it cannot see")
network.kernel_has_wg = lambda: True

A = cli("203.0.113.7"); login(A, "boss", "Boss!pass123")
O = cli("203.0.113.8"); login(O, "ops", "Ops!pass1234")
BASE = "/api/network/vpn/easy"
S = {"password": "Boss!pass123", "code": "123456"}
post = lambda c, path, **b: c.post(BASE + path, json=b)
posts = lambda c, path, **b: c.post(BASE + path, json={**S, **b})          # with the password and code again
keep = lambda c=A: c.post("/api/network/confirm")                          # what the page does once it has the answer

# off
r = A.get(BASE); j = r.json()
check(r.status_code == 200 and j["enabled"] is False and j["available"] is True, "status while off")
check("no-store" in r.headers.get("cache-control", ""), "status is not cached")
check(posts(A, "/device", label="x", endpoint="1.2.3.4").status_code == 400, "no device before the VPN is on")
check(post(A, "/revoke", public_key="A" * 44).status_code == 400, "no revoke while off")
check(post(A, "/disable").status_code == 400, "no disable while off")
check(post(A, "/protect").status_code == 400, "no protect while off")
check(O.get(BASE).status_code == 200, "an operator can look")
for path, body in (("/enable", S), ("/device", {**S, "label": "x", "endpoint": "1.2.3.4"}), ("/revoke", {"public_key": "A" * 44}), ("/disable", {}), ("/protect", {}),
                   ("/server", {**S, "label": "x", "endpoint": "1.2.3.4"}), ("/join", {**S, "join": "apvpn1.xxxxxxxx"})):
    check(O.post(BASE + path, json=body).status_code == 403, f"an operator cannot change {path}")
check(len(F.wg) == 0, "nothing changed yet")

# turn on: password and code again
check(post(A, "/enable").status_code == 422, "turning on without the password and code is refused")
r = A.post(BASE + "/enable", json={"password": "wrong", "code": "123456"})
check(r.status_code == 401 and not F.wg and not any(c[0] == "wg-key" for c in F.calls), "a wrong password changes nothing")
r = A.post(BASE + "/enable", json={"password": "Boss!pass123", "code": "abcdef"})
check(r.status_code == 401 and not F.wg, "a wrong code changes nothing")
check(posts(A, "/enable", port=80).status_code == 422, "ports below 1024 are refused")
F.pending = True
check(posts(A, "/enable").status_code == 400 and not F.wg, "refused while another change is waiting")
F.pending = False
F.local = ["10.77.0.55/24"]                        # the first choice is taken by a real network
r = posts(A, "/enable", panel_port=8443); j = r.json()
check(r.status_code == 200 and j["subnet"] == "10.78.0.0/24" and j["address"] == "10.78.0.1", f"a free private network is picked: {r.text}")
check(j["pending"] is True and j["seconds"] == network.EASY_TIMEOUT and F.pending, "the change waits for the browser to keep it")
it = F.wg["adminvpn"]
check(it["addresses"] == ["10.78.0.1/24"] and it["listen_port"] == 51820 and it["peers"] == [] and it["key_id"] == "00000001"
      and it["isolate"] is True, f"interface settings, isolated: {it}")
names = [c[0] for c in F.calls if c[0] in ("wg-key", "apply", "confirm")]
check(names == ["wg-key", "apply"], f"the server does not keep its own change: {names}")
ap = next(c[1] for c in F.calls if c[0] == "apply")
check(ap["scope"] == "vpn" and ap["admin_ip"] == "203.0.113.7" and ap["timeout"] == network.EASY_TIMEOUT, "apply uses the VPN scope, the admin's address and the safety timer")
check(keep().status_code == 200 and not F.pending, "the page keeps it")
check("ufw allow 51820/udp" in F.fwrules and "ufw allow from 10.78.0.0/24 to any port 8443 proto tcp" in F.fwrules, f"firewall rules: {F.fwrules}")
check(j["firewall"] == {"udp": "ok", "panel": "ok"}, "firewall results are reported")
check(posts(A, "/enable").status_code == 400, "turning on twice is refused")
audit = [json.loads(l) for l in open(os.path.join(d, "audit.log"))]
check(any(a["event"] == "vpn_easy_enable" and a["ok"] for a in audit), "turning on is audited")
check(any(a["event"] == "panel_stepup_failed" for a in audit), "a failed password or code check is audited")

# a failed apply is reported and nothing is kept
F.reset(); F.fail_apply = "the change failed and was rolled back: boom"
r = posts(A, "/enable")
check(r.status_code == 400 and "rolled back: boom" in r.json()["detail"] and not F.wg, f"failure is shown: {r.text}")
check("confirm" not in [c[0] for c in F.calls], "nothing is confirmed after a failed apply")
check(F.fwrules == [], "no firewall rule is added after a failed apply")
fg = [c[1] for c in F.calls if c[0] == "wg-key" and c[1]["op"] == "forget"]
made = [c for c in F.calls if c[0] == "wg-key" and c[1]["op"] == "generate"]
check(len(made) == 1 and fg == [{"op": "forget", "name": "adminvpn", "value": "00000001"}], f"7.9.2: and the key made for it is forgotten {fg}")
F.fail_apply = None
F.reset(); posts(A, "/enable", panel_port=8443); keep()

# devices
bad_labels = ["", " ", "-lead", "a" * 41, "semi;colon", "new\nline", "<b>x</b>"]
for lab in bad_labels:
    r = posts(A, "/device", label=lab, endpoint="203.0.113.10")
    check(r.status_code in (400, 422), f"bad label {lab!r} refused ({r.status_code})")
check(posts(A, "/device", label="Phone", endpoint="").status_code == 422, "an empty address is refused")
check(post(A, "/device", label="Phone", endpoint="203.0.113.10").status_code == 422, "adding a device without the password and code is refused")
r = A.post(BASE + "/device", json={"label": "Phone", "endpoint": "203.0.113.10", "password": "nope", "code": "123456"})
check(r.status_code == 401 and not F.wg["adminvpn"]["peers"] and not any(c[0] == "wg-peer" for c in F.calls), "a wrong password makes no device and no keys")
r = posts(A, "/device", label="Kofis phone", endpoint="203.0.113.10"); j = r.json()
check(r.status_code == 200 and j["address"] == "10.77.0.2" and "SECRET" in j["conf"] and j["pending"] is True, f"first device: {r.text[:200]}")
check("no-store" in r.headers.get("cache-control", ""), "the config is never cached")
check(isinstance(j["qr"], list) and j["qr"] and all(set(x) <= {"0", "1"} and len(x) == len(j["qr"]) for x in j["qr"]), "a square QR code comes back")
check(posts(A, "/device", label="Second", endpoint="203.0.113.10").status_code == 400, "a second device waits until the first is kept")
check(keep().status_code == 200, "the page keeps the new device")
spec = next(c[1] for c in F.calls if c[0] == "wg-peer")
check(spec["address"] == "10.77.0.2/32" and spec["allowed"] == ["10.77.0.0/24"] and spec["endpoint"] == "203.0.113.10:51820"
      and spec["keepalive"] == 25 and spec["psk"] is True and spec["dns"] == [] and spec["name"] == "adminvpn", f"wg-peer request: {spec}")
peers = F.wg["adminvpn"]["peers"]
check(len(peers) == 1 and peers[0]["label"] == "Kofis phone", "the device name is stored")
check(peers[0]["allowed_ips"] == ["10.77.0.2/32"] and peers[0]["psk_id"] and peers[0]["keepalive"] is None and not F.pending, f"peer stored and kept: {peers}")
r = posts(A, "/device", label="Laptop", endpoint="vpn.example.com:4000"); j2 = r.json(); keep()
check(j2["address"] == "10.77.0.3", "second device gets the next address")
check(next(c[1] for c in F.calls[::-1] if c[0] == "wg-peer")["endpoint"] == "vpn.example.com:4000", "an explicit port is kept")
check(posts(A, "/device", label="laptop", endpoint="1.2.3.4").status_code == 400, "a duplicate name (any case) is refused")
n_peer_calls = sum(1 for c in F.calls if c[0] == "wg-peer")
for ep in ("10.77.0.1", "10.77.0.1:51820", "10.77.0.200"):
    r = posts(A, "/device", label="InsideTry", endpoint=ep)
    check(r.status_code == 400 and "inside the VPN" in r.json()["detail"], f"a VPN address as the server address is refused: {ep}")
check(sum(1 for c in F.calls if c[0] == "wg-peer") == n_peer_calls, "no keys are made for it")
posts(A, "/device", label="V6", endpoint="2001:db8::1"); keep()
check(next(c[1] for c in F.calls[::-1] if c[0] == "wg-peer")["endpoint"] == "[2001:db8::1]:51820", "a bare IPv6 address gets brackets and a port")
check(network.with_port("[2001:db8::1]:99", 51820) == "[2001:db8::1]:99" and network.with_port("1.2.3.4", 5) == "1.2.3.4:5"
      and network.with_port("host.example:8", 5) == "host.example:8" and network.with_port(" host ", 5) == "host:5", "with_port cases")
audit = open(os.path.join(d, "audit.log")).read()
check("SECRET" not in audit and "PrivateKey" not in audit and "Boss!pass123" not in audit, "the audit log never holds a config, a key or a password")
check(any(json.loads(l)["event"] == "vpn_easy_device_added" for l in audit.splitlines()), "adding a device is audited")

# a full list
F.wg["adminvpn"]["peers"] = [{"label": f"d{i}", "public_key": "A" * 43 + "=", "psk_id": "", "endpoint": "", "allowed_ips": [f"10.77.0.{i + 2}/32"], "keepalive": None}
                             for i in range(network.EASY_DEVICES)]
check(posts(A, "/device", label="one-too-many", endpoint="1.2.3.4").status_code == 400, "the device limit is enforced")
F.wg["adminvpn"]["peers"] = peers + [
    {"label": "Laptop", "public_key": base64.b64encode(hashlib.sha256(b"laptop").digest()).decode(), "psk_id": "", "endpoint": "", "allowed_ips": ["10.77.0.3/32"], "keepalive": None}]

# status with devices
F.live = {peers[0]["public_key"]: 20}
j = A.get(BASE + "?panel_port=8443").json()
check(j["enabled"] and j["address"] == "10.77.0.1" and j["subnet"] == "10.77.0.0/24" and j["port"] == 51820 and j["up"] is True
      and j["isolated"] is True, f"status when on: {j}")
dv = {x["label"]: x for x in j["devices"]}
check(dv["Kofis phone"]["online"] is True and dv["Kofis phone"]["handshake_ago"] == 20, "a recent handshake shows as connected")
check(dv["Laptop"]["online"] is False and dv["Laptop"]["handshake_ago"] is None, "no handshake shows as never connected")
check(j["firewall"] == {"active": True, "udp_open": True, "panel_open": True, "relay_rule": False}, f"firewall view: {j['firewall']}")
F.fwrules.clear()
j = A.get(BASE + "?panel_port=8443").json()
check(j["firewall"]["udp_open"] is False and j["firewall"]["panel_open"] is False, "a missing firewall rule is noticed")
j = A.get(BASE).json()
check(j["firewall"]["panel_open"] is False, "without a panel port nothing is claimed about it")
F.fwactive = False
check(A.get(BASE).json()["firewall"]["active"] is False, "an inactive firewall is reported")
F.fwactive = True

# sign-in list: administrators only
ipallow.FILE.write_text(json.dumps({"enabled": True, "entries": ["203.0.113.0/24"]}))
j = A.get(BASE).json()
check(j["signin"] == {"enabled": True, "covered": False}, f"sign-in list without the VPN: {j['signin']}")
check(O.get(BASE).json().get("signin") is None, "an operator is not told about the admin-only sign-in list")
ipallow.FILE.write_text(json.dumps({"enabled": True, "entries": ["203.0.113.0/24", "10.77.0.0/16"]}))
check(A.get(BASE).json()["signin"] == {"enabled": True, "covered": True}, "sign-in list that covers the VPN")
os.remove(ipallow.FILE)
check(A.get(BASE).json()["signin"] == {"enabled": False, "covered": True}, "sign-in list off")

# a VPN made by 6.37.0 (no isolate) gets the protection
F.wg["adminvpn"].pop("isolate")
check(A.get(BASE).json()["isolated"] is False, "a VPN without the rule is reported")
r = post(A, "/protect")
check(r.status_code == 200 and r.json()["pending"] is True and F.wg["adminvpn"]["isolate"] is True, "protect adds it")
keep()
r = post(A, "/protect")
check(r.status_code == 200 and r.json()["pending"] is False and not F.pending, "protecting twice changes nothing")

# revoke
key = peers[0]["public_key"]
check(post(A, "/revoke", public_key="B" * 44).status_code == 404, "an unknown device is a 404")
check(post(A, "/revoke", public_key="short").status_code == 422, "a malformed key is refused")
me = cli("10.77.0.2"); login(me, "boss", "Boss!pass123")
r = post(me, "/revoke", public_key=key)
check(r.status_code == 400 and "device you are using" in r.json()["detail"] and len(F.wg["adminvpn"]["peers"]) == 2, "you cannot remove the device you are on")
check(me.get(BASE).json()["devices"][0]["you"] is True and me.get(BASE).json()["via_vpn"] is True, "the page is told which device is yours")
r = post(A, "/revoke", public_key=key)
check(r.status_code == 200 and r.json()["pending"] is True and all(p["public_key"] != key for p in F.wg["adminvpn"]["peers"]), "a device is removed")
keep()
check(post(A, "/revoke", public_key=key).status_code == 404, "removing twice is a 404")

# the advanced editor can never change, remove, bring back or create Quick VPN's interface
current = json.loads(json.dumps(F.wg["adminvpn"]))
stale = json.loads(json.dumps(current)); stale["peers"].append({**peers[0]})            # an older draft that still has the removed device
wg9 = {"key_id": "0000abcd", "listen_port": 51829, "addresses": ["10.9.9.1/24"], "dns": [], "mtu": None, "peers": []}
r = A.post("/api/network/apply", json={"scope": "vpn", "timeout": 90, "state": {"version": 1, "items": {}, "wireguard": {"adminvpn": stale, "wg9": wg9}}})
check(r.status_code == 200 and F.wg["adminvpn"] == current and "wg9" in F.wg, "a stale draft cannot bring back a removed device")
keep()
r = A.post("/api/network/apply", json={"scope": "vpn", "timeout": 90, "state": {"version": 1, "items": {}, "wireguard": {"wg9": wg9}}})
check(r.status_code == 200 and F.wg.get("adminvpn") == current, "a draft without Quick VPN's interface cannot remove it")
keep()

# turn off
r = post(me, "/disable")
check(r.status_code == 400 and "connected through the VPN" in r.json()["detail"] and "adminvpn" in F.wg, "you cannot turn it off from inside it")
F.fwrules[:] = ["ufw allow 51820/udp", "ufw allow from 10.77.0.0/24 to any port 8443 proto tcp"]
r = post(A, "/disable", panel_port=8443)
check(r.status_code == 200 and r.json()["pending"] is True and "adminvpn" not in F.wg, "turning off removes the interface")
keep()
check(F.fwrules == [], f"the firewall rules go with it: {F.fwrules}")
check(A.get(BASE).json()["enabled"] is False, "status is off again")
check(not [a for a in map(json.loads, open(os.path.join(d, "audit.log"))) if a["event"] == "vpn_easy_disable" and not a["ok"]], "turning off is audited as ok")
r = A.post("/api/network/apply", json={"scope": "vpn", "timeout": 90, "state": {"version": 1, "items": {}, "wireguard": {"adminvpn": wg9}}})
check(r.status_code == 400 and "reserved for Quick VPN" in r.json()["detail"], "the advanced editor cannot create an interface called adminvpn")

# ---------------------------------------------------------------- 6.38.0: servers join with a code
F.reset(); F.fwrules = []
posts(A, "/enable", panel_port=8443); keep()
check(post(A, "/server", label="srv1", endpoint="203.0.113.10").status_code == 422, "adding a server without the password and code is refused")
r = A.post(BASE + "/server", json={"label": "srv1", "endpoint": "203.0.113.10", "password": "nope", "code": "123456"})
check(r.status_code == 401 and not F.wg["adminvpn"]["peers"], "a wrong password adds no server")
r = posts(A, "/server", label="testserver1", endpoint="203.0.113.10"); j = r.json()
check(r.status_code == 200 and j["address"] == "10.77.0.129" and j["pending"] is True and j["join"].startswith("apvpn1."), f"first server: {r.text[:300]}")
check("no-store" in r.headers.get("cache-control", ""), "the join code is never cached")
spec = next(c[1] for c in F.calls[::-1] if c[0] == "wg-peer")
check(spec["address"] == "10.77.0.129/32" and spec["allowed"] == ["10.77.0.0/24"] and spec["endpoint"] == "203.0.113.10:51820" and spec["psk"] is True,
      f"the server's keys are made like a device's: {spec}")
hub = F.wg["adminvpn"]
check(hub["relay"] == {"servers": "10.77.0.128/25"} and hub["isolate"] is True and hub["quick"] == "hub", f"the hub starts relaying: {hub}")
keep()
body = j["join"][len("apvpn1."):]
code = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
check(code["v"] == 1 and code["a"] == "10.77.0.129/24" and code["n"] == "10.77.0.0/24" and code["e"] == "203.0.113.10:51820", f"the join code: {code}")
check(code["k"] == "H" * 43 + "=" and len(code["s"]) == 44 and len(code["p"]) == 44, "the code carries the hub's public key and the server's two keys")
audit = open(os.path.join(d, "audit.log")).read()
check(j["join"] not in audit and "apvpn1." not in audit, "the audit log never holds a join code")
r = posts(A, "/device", label="Phone", endpoint="203.0.113.10"); keep()
check(r.json()["address"] == "10.77.0.2", "devices still start at .2")
r = posts(A, "/server", label="srv2", endpoint="203.0.113.10:4000"); keep()
check(r.json()["address"] == "10.77.0.130", "servers fill the upper half")
check(posts(A, "/server", label="PHONE", endpoint="1.2.3.4").status_code == 400, "a server cannot take a device's name")
st = A.get(BASE).json()
check([x["label"] for x in st["devices"]] == ["Phone"] and [x["label"] for x in st["servers"]] == ["testserver1", "srv2"]
      and st["role"] == "hub" and st["relay"] is True and st["hub"] is None, f"status splits devices and servers: {st}")
# 6.41.0: the VPN alerts read this same status, without a signed-in person behind it
import vpnhealth
fw_keep = list(F.fwrules)
F.fwrules = fw_keep + ["ufw route allow in on adminvpn out on adminvpn comment 'adminpanel vpn relay'"]
vstat = vpnhealth._read()
check(vstat["role"] == "hub" and vstat["signin"] is None and [x["label"] for x in vstat["servers"]] == ["testserver1", "srv2"], f"the alerts read the page's status: {vstat}")
check(vpnhealth.problems(vstat) == [], f"servers that never joined yet raise no alert: {vpnhealth.problems(vstat)}")
srv_key = next(p["public_key"] for p in F.wg["adminvpn"]["peers"] if p["label"] == "testserver1")
F.live = {srv_key: 900}
lost = vpnhealth.problems(vpnhealth._read())
check([x["id"] for x in lost] == ["vpn-server:10.77.0.129"] and "testserver1" in lost[0]["title"], f"a server silent for 15 minutes is reported: {lost}")
F.live = {}
F.fwrules = [r for r in fw_keep if "route allow" not in r]
check([x["id"] for x in vpnhealth.problems(vpnhealth._read())] == ["vpn-relay-rule"], "a missing relay firewall rule is reported")
F.fwrules = fw_keep
F.wg["adminvpn"]["peers"] += [{"label": f"s{i}", "public_key": "S" * 43 + "=", "psk_id": "", "endpoint": "", "allowed_ips": [f"10.77.0.{131 + i}/32"], "keepalive": None}
                              for i in range(network.EASY_SERVERS - 2)]
check(posts(A, "/server", label="one-too-many", endpoint="1.2.3.4").status_code == 400, "the server limit is enforced")
check(posts(A, "/device", label="still-fine", endpoint="1.2.3.4").status_code == 200, "servers do not use up the devices' places")
keep()
F.wg["adminvpn"]["peers"] = [p for p in F.wg["adminvpn"]["peers"] if p["label"] in ("Phone", "testserver1", "srv2", "still-fine")]

# repair: forwarding switched off by other software
network.forwarding_on = lambda: False
st = A.get(BASE).json()
check(st["forwarding"] is False, "the status reports forwarding off")
r = post(A, "/protect")
check(r.status_code == 200 and r.json()["pending"] is True, "Repair re-applies the settings")
keep()
network.forwarding_on = lambda: True
F.fwrules = ["ufw route allow in on adminvpn out on adminvpn comment 'adminpanel vpn relay'"]
check(post(A, "/protect").json()["pending"] is False, "nothing to repair: nothing happens")
F.fwrules = []
check(A.get(BASE).json()["firewall"]["relay_rule"] is False and post(A, "/protect").json()["pending"] is True, "a missing firewall relay rule is repaired too")
keep()

# the routing rules really in the kernel (missing after an upgrade from 6.37, or flushed)
import roles
for path in ("/server", "/join"):
    check(roles.decide("admin", "POST", BASE + path, phone=True) is not None, f"a paired phone may not POST {path}")
check(A.get(BASE).json()["rules_ok"] is None, "rules that cannot be read are not reported as missing")
orig_ipj = network.ipj
network.ipj = lambda *a: [{"priority": p} for p in (0, 74, 76, 77, 32766)] if a[0] == "rule" else orig_ipj(*a)
check(A.get(BASE).json()["rules_ok"] is False, "a missing rule 78 is noticed")
r = post(A, "/protect")
check(r.status_code == 200 and r.json()["pending"] is True, "Repair re-applies when a rule is missing")
keep()
network.ipj = lambda *a: [{"priority": p} for p in (0, 74, 76, 77, 78, 32766)] if a[0] == "rule" else orig_ipj(*a)
F.fwrules = ["ufw route allow in on adminvpn out on adminvpn comment 'adminpanel vpn relay'"]      # the relay's firewall rule is there too
r = post(A, "/protect")
check(A.get(BASE).json()["rules_ok"] is True and r.json()["pending"] is False, "all rules there: nothing to repair")
if F.pending:
    keep()
F.fwrules = []
network.ipj = orig_ipj

# removing the last server switches the relay off
for lab in ("testserver1", "srv2"):
    key = next(p["public_key"] for p in F.wg["adminvpn"]["peers"] if p["label"] == lab)
    post(A, "/revoke", public_key=key); keep()
check(F.wg["adminvpn"]["relay"] is None and F.wg["adminvpn"]["isolate"] is True, "the last server gone: no relay, still isolated")

# the other side: a fresh server joins with the code
hub_wg = F.wg
F.reset(); F.fwrules = []
for bad, why in (("nonsense", "not a join code"), ("apvpn1.!!!!", "damaged"), ("apvpn1." + base64.urlsafe_b64encode(b'{"v":2}').decode(), "damaged"),
                 ("apvpn1." + base64.urlsafe_b64encode(json.dumps({**code, "n": "10.0.0.0/16", "a": "10.0.0.129/16"}).encode()).decode(), "damaged"),
                 ("apvpn1." + base64.urlsafe_b64encode(json.dumps({**code, "n": "8.8.8.0/24", "a": "8.8.8.129/24"}).encode()).decode(), "damaged"),
                 ("apvpn1." + base64.urlsafe_b64encode(json.dumps({**code, "a": "10.77.0.1/24"}).encode()).decode(), "damaged"),
                 ("apvpn1." + base64.urlsafe_b64encode(json.dumps({**code, "e": "evil host:1"}).encode()).decode(), "damaged"),
                 ("apvpn1." + base64.urlsafe_b64encode(json.dumps({**code, "s": "short"}).encode()).decode(), "damaged")):
    r = A.post(BASE + "/join", json={**S, "join": bad})
    check(r.status_code in (400, 422) and (r.status_code == 422 or why in r.json()["detail"]), f"a bad join code is refused: {bad[:40]} ({r.status_code} {r.text[:80]})")
check(not F.wg and not any(c[0] in ("wg-key", "apply") for c in F.calls), "nothing was made from bad codes")
check(A.post(BASE + "/join", json={"join": j["join"]}).status_code == 422, "joining without the password and code is refused")
F.local = ["10.77.0.40/24"]
r = A.post(BASE + "/join", json={**S, "join": j["join"]})
check(r.status_code == 400 and "overlaps" in r.json()["detail"] and not F.wg, "a server already using that network cannot join")
F.local = []
spaced = "\n".join(j["join"][i:i + 60] for i in range(0, len(j["join"]), 60))
r = A.post(BASE + "/join", json={**S, "join": " " + spaced + " ", "panel_port": 8443}); jj = r.json()
check(r.status_code == 200 and jj["address"] == "10.77.0.129" and jj["subnet"] == "10.77.0.0/24" and jj["pending"] is True, f"joined (code with line breaks): {r.text[:200]}")
imports = [c[1] for c in F.calls if c[0] == "wg-key"]
check([(x["op"], x["value"]) for x in imports] == [("import-private", code["s"]), ("import-psk", code["p"])], "the code's private and preshared keys are stored on this server")
m = F.wg["adminvpn"]
check(m["quick"] == "member" and m["isolate"] is True and m.get("relay") is None and m["listen_port"] is None and m["addresses"] == ["10.77.0.129/24"],
      f"member settings: {m}")
check(m["peers"] == [{"label": "hub", "public_key": code["k"], "psk_id": m["peers"][0]["psk_id"], "endpoint": "203.0.113.10:51820",
                      "allowed_ips": ["10.77.0.0/24"], "keepalive": 25}], f"its one peer is the hub: {m['peers']}")
keep()
check("ufw allow from 10.77.0.0/24 to any port 8443 proto tcp" in F.fwrules and not any("51820" in x for x in F.fwrules),
      f"a member opens its panel to the VPN, and no UDP port: {F.fwrules}")
F.live = {code["k"]: 12}
st = A.get(BASE + "?panel_port=8443").json()
check(st["role"] == "member" and st["hub"] == {"endpoint": "203.0.113.10:51820", "online": True, "handshake_ago": 12} and st["devices"] == [] and st["servers"] == [],
      f"member status: {st}")
check(posts(A, "/device", label="x", endpoint="1.2.3.4").status_code == 400 and posts(A, "/server", label="x", endpoint="1.2.3.4").status_code == 400,
      "a member cannot add devices or servers")
check(post(A, "/revoke", public_key=code["k"]).status_code == 400, "a member cannot remove its hub (it leaves instead)")
check(A.post(BASE + "/join", json={**S, "join": j["join"]}).status_code == 400, "a server cannot join twice")
check(posts(A, "/enable").status_code == 400, "a member cannot also start a VPN")
audit = open(os.path.join(d, "audit.log")).read()
check(code["s"] not in audit and code["p"] not in audit and "apvpn1." not in audit, "the audit log never holds the join code or its keys")
r = post(A, "/disable", panel_port=8443); keep()
check(r.status_code == 200 and "udp" not in r.json()["firewall"] and F.wg == {} and F.fwrules == [], "leaving removes the interface and the panel rule, and touches no UDP rule")

# 6.40.0: the server's WireGuard config (the file "Add a server" downloads) works instead of the join code
CONF = ("[Interface]\r\nPrivateKey = " + code["s"] + "\r\nAddress = 10.77.0.129/32\r\n\r\n# the hub\r\n[Peer]\r\nPublicKey = " + code["k"]
        + "\r\nPresharedKey = " + code["p"] + "\r\nAllowedIPs = 10.77.0.0/24\r\nEndpoint = 203.0.113.10:51820\r\nPersistentKeepalive = 25\r\n")
check(network.read_conf(CONF) == network.read_join(j["join"]), "the config and the join code give the same join")
check(network.read_join("  " + CONF.replace("[Interface]", "[interface]").replace("PrivateKey = ", "privatekey=")) == network.read_join(j["join"]),
      "section and key names in any case, with or without spaces")
bads = [(CONF.replace("[Peer]", "[Peer]\nPostUp = rm -rf /\n"), "runs commands"),
        (CONF + "\n[Peer]\nPublicKey = " + "Q" * 43 + "=\nAllowedIPs = 10.9.0.0/24\n", "exactly one [Peer]"),
        (CONF.replace("[Peer]", "[Peerx]"), "unknown section"),
        (CONF.replace("PresharedKey = " + code["p"], ""), "PresharedKey"),
        (CONF.replace("PrivateKey = " + code["s"], "PrivateKey = short"), "PrivateKey"),
        (CONF.replace("Endpoint = 203.0.113.10:51820", ""), "Endpoint"),
        (CONF.replace("AllowedIPs = 10.77.0.0/24", "AllowedIPs = 0.0.0.0/0"), "all traffic"),
        (CONF.replace("AllowedIPs = 10.77.0.0/24", "AllowedIPs = 10.78.0.0/24"), "AllowedIPs must include"),
        (CONF.replace("10.77.0.129/32", "10.77.0.1/32"), "damaged"),
        (CONF.replace("10.77.0.129/32", "fd00::5/64"), "exactly one IPv4"),
        (CONF.replace("10.77.0.129/32", "banana"), "not a valid address"),
        (CONF.replace("203.0.113.10:51820", "10.77.0.1:51820"), "inside the VPN itself"),
        ("garbage before\n" + CONF, "is not"),
        (CONF.replace("AllowedIPs = 10.77.0.0/24", "AllowedIPs = 8.8.8.0/24").replace("10.77.0.129/32", "8.8.8.129/32"), "damaged")]
n_calls = len(F.calls)
for bad, why in bads:
    r = A.post(BASE + "/join", json={**S, "join": bad})
    check(r.status_code == 400 and why in r.json()["detail"], f"a bad config is refused ({why}): {r.status_code} {r.text[:160]}")
check(not F.wg and not any(c[0] in ("wg-key", "apply") for c in F.calls[n_calls:]), "nothing was made from bad configs")
r = A.post(BASE + "/join", json={**S, "join": "apvpn1." + base64.urlsafe_b64encode(json.dumps({**code, "e": "10.77.0.1:51820"}).encode()).decode()})
check(r.status_code == 400 and "inside the VPN itself" in r.json()["detail"], "a join code pointing at a VPN address is refused too")
r = A.post(BASE + "/join", json={**S, "join": CONF, "panel_port": 8443}); jj = r.json()
check(r.status_code == 200 and jj["address"] == "10.77.0.129" and jj["subnet"] == "10.77.0.0/24" and jj["endpoint"] == "203.0.113.10:51820", f"joined with the config: {r.text[:200]}")
m = F.wg["adminvpn"]
check(m["quick"] == "member" and m["addresses"] == ["10.77.0.129/24"] and m["peers"][0]["public_key"] == code["k"]
      and m["peers"][0]["allowed_ips"] == ["10.77.0.0/24"] and m["peers"][0]["keepalive"] == 25, f"the same member as with the code: {m}")
imports = [c[1] for c in F.calls if c[0] == "wg-key"][-2:]
check([(x["op"], x["value"]) for x in imports] == [("import-private", code["s"]), ("import-psk", code["p"])], "the config's keys are stored on this server")
keep()
audit = open(os.path.join(d, "audit.log")).read()
check('"source": "config"' in audit or "source=config" in audit or "'source': 'config'" in audit, "the audit log says the join used a config")
check(code["s"] not in audit and code["p"] not in audit and "[Interface]" not in audit, "the audit log never holds the config or its keys")
post(A, "/disable", panel_port=8443); keep()
check(F.wg == {}, "left again")
F.reset(); F.wg = hub_wg

# other VPN interfaces are left alone
F.reset()
F.wg = {"other": {"key_id": "0000aaaa", "listen_port": 51821, "addresses": ["10.9.0.1/24"], "dns": [], "mtu": None, "peers": []}}
posts(A, "/enable"); keep()
check("other" in F.wg and "adminvpn" in F.wg, "an existing VPN interface is kept")
check(F.wg["adminvpn"]["addresses"] == ["10.77.0.1/24"], "and its network is not reused")
post(A, "/disable"); keep()
check(list(F.wg) == ["other"], "turning off removes only the quick VPN")

# ---------------------------------------------------------------- 6.42.0: the panel reachable only through the VPN
F.reset(); F.fwrules = ["ufw allow 22/tcp", "ufw allow 8443/tcp"]
posts(A, "/enable", panel_port=8443); keep()
st = A.get(BASE).json()
network.WANTED["on"] = False
st = A.get(BASE).json()
check(st["vpn_only"] == {"on": False, "pending": False, "outside": ["ufw allow 8443/tcp"], "port": 8443, "closed_by_default": True, "wanted": False}, f"open to everyone: {st['vpn_only']}")
V = cli("10.77.0.2"); login(V, "boss", "Boss!pass123")
check(V.get(BASE).json()["via_vpn"] is True, "this browser comes through the VPN")
r = posts(A, "/vpnonly", on=True)
check(r.status_code == 400 and "through the VPN first" in r.json()["detail"] and "ufw allow 8443/tcp" in F.fwrules, "closing it from outside the VPN is refused (you could not check you still get in)")
check(post(V, "/vpnonly", on=True).status_code == 422, "closing it needs the password and code")
r = V.post(BASE + "/vpnonly", json={"on": True, "password": "wrong", "code": "123456"})
check(r.status_code == 401 and "ufw allow 8443/tcp" in F.fwrules, "a wrong password changes nothing")
check(O.post(BASE + "/vpnonly", json={"on": True, **S}).status_code == 403, "an operator cannot change it")
import roles
check(roles.decide("admin", "POST", BASE + "/vpnonly", phone=True) is not None and roles.decide("admin", "POST", BASE + "/vpnonly/keep", phone=True) is not None,
      "a phone cannot change it")
r = posts(V, "/vpnonly", on=True); j = r.json()
check(r.status_code == 200 and j["waiting"] is True and j["removed"] == ["ufw allow 8443/tcp"] and "pending" not in j, f"closed, waiting to be kept: {j}")
check("ufw allow 8443/tcp" not in F.fwrules and "ufw allow from 10.77.0.0/24 to any port 8443 proto tcp" in F.fwrules and "ufw allow 22/tcp" in F.fwrules,
      f"only the VPN's rule is left, and SSH: {F.fwrules}")
check(A.get(BASE).json()["vpn_only"]["pending"] is True, "the status says it is waiting")
r = A.post(BASE + "/vpnonly/keep")
check(r.status_code == 400 and "through the VPN first" in r.json()["detail"] and F.vo_pending, "only a browser on the VPN can keep it")
r = V.post(BASE + "/vpnonly/keep")
check(r.status_code == 200 and r.json()["kept"] is True and r.json()["closed"] == 1 and not F.vo_pending, f"kept through the VPN: {r.text}")
check(network.WANTED.get("on") is True and A.get(BASE).json()["vpn_only"]["wanted"] is True, "6.44.0: kept means wanted, so reopening behind the panel's back raises an alert")
check(V.post(BASE + "/vpnonly/keep").status_code == 400, "nothing left to keep")
st = A.get(BASE).json()
check(st["vpn_only"]["on"] is True and st["vpn_only"]["outside"] == [], "the status says VPN only")
check(post(V, "/disable", panel_port=8443).status_code == 400 and "adminvpn" in F.wg, "turning the VPN off through the VPN is still refused (that is what keeps you from locking yourself out)")
r = posts(A, "/vpnonly", on=False)
check(r.status_code == 200 and "ufw allow 8443/tcp" in F.fwrules and "waiting" in r.json() and r.json()["waiting"] is False, "opening it again needs no VPN, and is at once")
check(network.WANTED.get("on") is False, "opened on purpose: no longer wanted, so no alert")
audit = open(os.path.join(d, "audit.log")).read()
check('"vpn_only_on"' in audit and '"vpn_only_keep"' in audit and '"vpn_only_off"' in audit, "every step is in the audit log")
post(A, "/disable", panel_port=8443); keep()
check(F.wg == {}, "with the panel open again, the VPN can be turned off")

# ---------------------------------------------------------------- the page
html = (ROOT / "static/vpn.html").read_text()
js = (ROOT / "static/page/vpneasy.js").read_text()
vjs = (ROOT / "static/page/vpn.js").read_text()
check('id="qv"' in html and 'id="devdlg"' in html, "vpn.html has the Quick VPN card and the device window")
check(html.index('/page/vpn.js"') < html.index('/page/vpneasy.js"'), "vpneasy.js loads after vpn.js")
check(not re.search(r"#devdlg\s*\{[^}]*display\s*:", html), "the device window has no display of its own (a closed dialog must stay closed)")
check("innerHTML" not in js, "device names are shown as text, never as markup")
check("/api/network/vpn/easy" in js and "wipe()" in js and 'addEventListener("close"' in js, "the page calls the API and wipes the config on close")
check("/api/network/confirm" in js and "keep()" in js, "the page keeps each change itself")
check('r.status === 401 && !(opts && opts.method && opts.method !== "GET")' in js, "a wrong password or code is shown, not treated as being signed out")
check('id="devPw"' in html and 'id="devCode"' in html and 'autocomplete="one-time-code"' in html, "the device window asks for the password and code")
check(js.count("revokeObjectURL") == 2 and vjs.count("revokeObjectURL") == 1, "downloaded configs (device and server) are released from memory")
check('id="srvdlg"' in html and 'id="srvJoin"' in html and 'id="srvPw"' in html and 'id="srvCode"' in html, "the add-server window asks for the password and code and shows the code")
check("/vpn/easy/server" in js and "/vpn/easy/join" in js and "renderMember" in js and "Leave the VPN" in js, "the page adds servers, joins and shows a member")
check('rel: "noopener noreferrer"' in js, "links to a server's panel open without access to this page")
check('accept: ".conf,text/plain"' in js and "readAsText" in js and "f.size > 4000" in js and "Choose a .conf file" in js, "the join form can read a .conf file")
check("or the downloaded WireGuard config" in html, "the add-server window says the config works for joining too")
check("panelAccess(d)" in js and js.count("...panelAccess(d)") == 2 and "/vpn/easy/vpnonly/keep" in js and "adminpanel-setup vpnonly off" in js,
      "the hub and a joined server both show Panel access, keep the change themselves and say how to undo it from the console")
check("if (v.wanted)" in js and "make it official" in js, "6.44.0: the page says when the port was reopened behind its back, and offers to make that official")
check("r.waiting" in js and "if (!d.via_vpn) { go.disabled = true" in js, "the page waits for its own keep, and only offers the switch through the VPN")
ch = js[js.index("async function change("):]
check("await reachable()" in ch and ch.index("await reachable()") < ch.index('method: "POST"') and "Nothing was changed" in js and "ctl.abort()" in js,
      "every change first checks the panel can be reached, and says nothing was changed when it cannot")
check("d.rules_ok === false" in js, "the page offers Repair when the routing rules are missing")
check("publicHost(host)" in js and "function inVpn" in js, "the add windows never prefill a VPN address")
check("!busy && !typing()" in js and "function typing()" in js, "the 10-second refresh never wipes a password, code or join code being typed")
check("modinfo" not in (ROOT / "network.py").read_text(), "no kernel-module guess that the sandboxed service cannot make")
check(not re.search(r"#srvdlg\s*\{[^}]*display\s*:", html), "the add-server window has no display of its own")
check("/vpn/easy/protect" in js, "the page offers the protection for older VPNs")
check('const QUICK = "adminvpn"' in vjs and "Managed by Quick VPN" in vjs and "reserved for Quick VPN" in vjs, "the advanced editor leaves Quick VPN's interface alone")
check('value="all"' not in html and 'reach === "all"' not in vjs, "the peer generator no longer offers 'everything'")
check("page/vpneasy.js" in (ROOT / "packaging/build.sh").read_text(), "the build checks the new script is there")
for f in ("static/page/vpneasy.js", "static/page/vpn.js"):
    r = subprocess.run(["node", "--check", str(ROOT / f)], capture_output=True, text=True)
    check(r.returncode == 0, f"{f} has a syntax error: " + r.stderr[:200])
check("wireguard-tools" in (ROOT / "packaging/build.sh").read_text() and "wg:WireGuard" in (ROOT / "packaging/files/usr/sbin/adminpanel-selfcheck").read_text(),
      "wireguard-tools is in the package's dependencies and the self-check")

if fails:
    print(len(fails), "FAILED")
    sys.exit(1)
print("VPN EASY OK")
