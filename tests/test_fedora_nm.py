"""Interfaces on Fedora through NetworkManager (7.9.0): the network helper writes keyfiles of its own
(adminpanel-NAME.nmconnection, 0600, preferred by autoconnect-priority) for Ethernet, VLANs, bridges and bonds;
brings them up in order; and under the same safety net puts the files back and brings the old connections up again
when a change fails or is not kept. A stand-in nmcli answers; nothing touches this machine's network."""
import io, json, os, subprocess, sys, tempfile
from pathlib import Path
d = Path(tempfile.mkdtemp()); os.environ["ADMINPANEL_DATA"] = str(d)
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

def load(path, **paths):
    ns = {"__name__": "helper"}
    exec(compile(Path(path).read_text().rsplit("\nmain()", 1)[0], path, "exec"), ns)
    ns.update(paths)
    return ns

osr = d / "os-release"; osr.write_text("ID=fedora\nVERSION_ID=44\n")
st = d / "state"; st.mkdir()
nmdir = d / "system-connections"; nmdir.mkdir()
net = load("packaging/live/sbin/adminpanel-net", OS_RELEASE=osr, STATE_DIR=st, STATE_FILE=st / "network.json",
           LOCK_FILE=st / "net.lock", PENDING=st / "net-pending", PROXY_FILE=st / "proxy.json", NETDIR=d / "network",
           SNAP_DIR=st / "net-snapshot", WG_DIR=st / "wg", NMDIR=nmdir, NMCLI=sys.executable, SYSCTL_FILE=d / "60.conf")
net["phys_names"] = lambda: {"eth0", "eth1", "eth2"}
calls, active = [], [{"name": "Wired connection 1", "uuid": "11111111-1111-1111-1111-111111111111", "device": "eth0"},
                     {"name": "lo", "uuid": "22222222-2222-2222-2222-222222222222", "device": "lo"}]
fail_up = set()
def fake_run(*a):
    calls.append(a)
    if a[0] == sys.executable:
        a = a[1:]
        if a[:3] == ("-t", "-f", "RUNNING"):
            return subprocess.CompletedProcess(a, 0, "running\n", "")
        if a[:4] == ("-t", "-f", "NAME,UUID,DEVICE", "connection"):
            return subprocess.CompletedProcess(a, 0, "".join(f"{x['name']}:{x['uuid']}:{x['device']}\n" for x in active), "")
        if a[:3] == ("--wait", "30", "connection") and a[3] == "up":
            u = a[5]
            if u in fail_up:
                return subprocess.CompletedProcess(a, 4, "", "Error: Connection activation failed: No suitable device found.\n")
            return subprocess.CompletedProcess(a, 0, "Connection successfully activated\n", "")
    return subprocess.CompletedProcess(a, 0, "", "")
net["run"] = fake_run
check(net["fedora"]() and net["nm_running"](), "Fedora with NetworkManager running")

v = net["validate"]({"items": {
    "eth0": {"kind": "ethernet", "addresses": ["192.0.2.10/24", "2001:db8::10/64"], "gateway4": "192.0.2.1",
             "dns": ["1.1.1.1", "2606:4700:4700::1111"], "routes": ["10.20.0.0/16 via 192.0.2.254 metric 50"], "mtu": 1400},
    "eth0.30": {"kind": "vlan", "link": "eth0", "id": 30, "dhcp4": True},
    "bond0": {"kind": "bond", "members": ["eth1"], "mode": "802.3ad", "miimon": 200, "mac": "02:00:00:00:00:05"},
    "br0": {"kind": "bridge", "members": ["bond0", "eth2"], "stp": True, "dhcp4": True}}, "wireguard": {}}, {"items": {}, "wireguard": {}})
files = net["render_nm"](v)
check(set(files) == {"adminpanel-eth0.nmconnection", "adminpanel-eth0.30.nmconnection", "adminpanel-bond0.nmconnection",
                     "adminpanel-br0.nmconnection", "adminpanel-eth1.nmconnection", "adminpanel-eth2.nmconnection"}, f"one keyfile per interface and member {sorted(files)}")
e = files["adminpanel-eth0.nmconnection"]
for line in ("id=adminpanel-eth0", "type=ethernet", "interface-name=eth0", "autoconnect-priority=100", "[ipv4]", "method=manual",
             "address1=192.0.2.10/24", "gateway=192.0.2.1", "dns=1.1.1.1;", "route1=10.20.0.0/16,192.0.2.254,50", "[ipv6]",
             "address1=2001:db8::10/64", "dns=2606:4700:4700::1111;", "mtu=1400"):
    check(line in e.splitlines(), f"eth0 has {line}")
check(f"uuid={net['nm_uuid']('eth0')}" in e and net["nm_uuid"]("eth0") == net["nm_uuid"]("eth0") != net["nm_uuid"]("eth1"),
      "the same connection id every time for the same interface")
vl = files["adminpanel-eth0.30.nmconnection"]
check("type=vlan" in vl and "parent=eth0" in vl and "id=30" in vl and "method=auto" in vl and "route-metric=100" in vl, "the VLAN: parent, id, DHCP")
bo = files["adminpanel-bond0.nmconnection"]
check("mode=802.3ad" in bo and "miimon=200" in bo and "cloned-mac-address=02:00:00:00:00:05" in bo
      and "master=br0" in bo and "slave-type=bridge" in bo and "[ipv4]" not in bo, "the bond: mode, MAC, and a port of the bridge without IP settings")
br = files["adminpanel-br0.nmconnection"]
check("type=bridge" in br and "stp=true" in br and "autoconnect-slaves=1" in br and "method=auto" in br, "the bridge")
e1 = files["adminpanel-eth1.nmconnection"]
check("master=bond0" in e1 and "slave-type=bond" in e1 and "[ipv4]" not in e1, "a physical member with no settings of its own")
check(net["nm_order"](v) == ["eth0", "bond0", "br0", "eth0.30"], f"brought up parents first {net['nm_order'](v)}")
ip6 = net["nm_ip"]({"addresses": [], "dhcp4": False, "dhcp6": False, "gateway4": "", "gateway6": "", "dns": [], "routes": []}, 4)
check("method=disabled" in ip6, "no IPv4 settings: IPv4 off, as networkd's file had it")

def apply(state):
    real = sys.stdin
    sys.stdin = io.StringIO(json.dumps({"scope": "network", "state": state, "timeout": 60}))
    out = io.StringIO(); ro = sys.stdout; sys.stdout = out
    try:
        net["cmd_apply"]()
        return None, out.getvalue()
    except net["Bad"] as e:
        return str(e), out.getvalue()
    finally:
        sys.stdin, sys.stdout = real, ro

calls.clear()
state = {"items": {"eth0": {"kind": "ethernet", "addresses": ["192.0.2.10/24"], "gateway4": "192.0.2.1", "dns": ["1.1.1.1"]},
                   "eth0.30": {"kind": "vlan", "link": "eth0", "id": 30, "dhcp4": True}}, "wireguard": {}}
err, out = apply(state)
check(err is None and json.loads(out)["ok"], f"applied: {err}")
kf = sorted(p.name for p in nmdir.iterdir())
check(kf == ["adminpanel-eth0.30.nmconnection", "adminpanel-eth0.nmconnection"], f"keyfiles written {kf}")
check(all(oct(p.stat().st_mode & 0o777) == "0o600" for p in nmdir.iterdir()), "0600, as NetworkManager wants")
ups = [c[-1] for c in calls if c[:5] == (sys.executable, "--wait", "30", "connection", "up")]
check(ups == [net["nm_uuid"]("eth0"), net["nm_uuid"]("eth0.30")], f"brought up in order {ups}")
check(any(c[1:] == ("connection", "reload") for c in calls), "NetworkManager reloads the files")
check(any(c[0] == "systemd-run" and "rollback" in c for c in calls), "the automatic rollback is scheduled first")
check(not (d / "network").exists() or not list((d / "network").glob("05-ap-eth0*")), "no networkd file for an interface")
snap = st / "net-snapshot" / "nm" / "nm-active.json"
check(json.loads(snap.read_text())[0]["name"] == "Wired connection 1", "what was active is saved")
active[0] = {"name": "adminpanel-eth0", "uuid": net["nm_uuid"]("eth0"), "device": "eth0"}
calls.clear()
real_out = sys.stdout; sys.stdout = io.StringIO()
try:
    net["cmd_revert"]()
finally:
    sys.stdout = real_out
check(list(nmdir.iterdir()) == [], "revert: the panel's keyfiles go (there were none)")
ups = [c[-1] for c in calls if c[:5] == (sys.executable, "--wait", "30", "connection", "up")]
check("11111111-1111-1111-1111-111111111111" in ups, "and the machine's own connection comes up again")
check(not (st / "net-pending").exists() and net["load_state"]()["items"] == {}, "nothing is pending, the state is as before")
check(not any(c[0] == sys.executable and "delete" in c and "Wired" in " ".join(c) for c in calls), "the machine's own connections are never deleted")

# a connection that will not come up: everything goes back at once
active[0] = {"name": "Wired connection 1", "uuid": "11111111-1111-1111-1111-111111111111", "device": "eth0"}
fail_up.add(net["nm_uuid"]("eth0.30"))
calls.clear()
err, out = apply(state)
check(err and "rolled back" in err and "No suitable device found" in err, f"a failure is rolled back, with NetworkManager's reason: {err}")
check(list(nmdir.iterdir()) == [] and not (st / "net-pending").exists(), "and nothing is left behind")
fail_up.clear()

# an earlier panel connection is put back as it was
err, out = apply({"items": {"eth0": {"kind": "ethernet", "dhcp4": True}}, "wireguard": {}})
real_out = sys.stdout; sys.stdout = io.StringIO()
try:
    net["cmd_confirm"]()
finally:
    sys.stdout = real_out
kept = (nmdir / "adminpanel-eth0.nmconnection").read_text()
check(err is None and "method=auto" in kept and not (st / "net-pending").exists(), "kept: the change stays")
err, out = apply(state)
check("method=manual" in (nmdir / "adminpanel-eth0.nmconnection").read_text(), "a second change")
real_out = sys.stdout; sys.stdout = io.StringIO()
try:
    net["cmd_revert"]()
finally:
    sys.stdout = real_out
check((nmdir / "adminpanel-eth0.nmconnection").read_text() == kept and not (nmdir / "adminpanel-eth0.30.nmconnection").exists(),
      "reverted to the kept connection, the new VLAN gone")

# 7.9.1, found on Fedora 45: the kept connection is active and only its address changes. The UUID stays the same, so
# the revert must activate it again, or NetworkManager keeps running the new address.
active[0] = {"name": "adminpanel-eth0", "uuid": net["nm_uuid"]("eth0"), "device": "eth0"}
err, out = apply({"items": {"eth0": {"kind": "ethernet", "dhcp4": False, "addresses": ["192.0.2.51/24"]}}, "wireguard": {}})
check(err is None and "192.0.2.51/24" in (nmdir / "adminpanel-eth0.nmconnection").read_text(), "a new address on the same connection")
calls.clear()
real_out = sys.stdout; sys.stdout = io.StringIO()
try:
    net["do_rollback"]()                     # what the timer runs when Keep is not pressed
finally:
    sys.stdout = real_out
ups = [c[-1] for c in calls if c[:5] == (sys.executable, "--wait", "30", "connection", "up")]
check((nmdir / "adminpanel-eth0.nmconnection").read_text() == kept and ups == [net["nm_uuid"]("eth0")],
      f"the timeout puts the file back and activates the same connection again {ups}")
calls.clear()
err, out = apply({"items": {"eth0": {"kind": "ethernet", "dhcp4": True}, "eth0.40": {"kind": "vlan", "link": "eth0", "id": 40, "dhcp4": True}}, "wireguard": {}})
calls.clear()
real_out = sys.stdout; sys.stdout = io.StringIO()
try:
    net["do_rollback"]()
finally:
    sys.stdout = real_out
ups = [c[-1] for c in calls if c[:5] == (sys.executable, "--wait", "30", "connection", "up")]
check(ups == [], f"a connection whose file did not change is not taken down and up again {ups}")
# 7.9.2, from the 7.9.1 re-test: adding only a VLAN activated the unchanged, running Ethernet connection again
calls.clear()
err, out = apply({"items": {"eth0": {"kind": "ethernet", "dhcp4": True},          # as kept
                            "eth0.40": {"kind": "vlan", "link": "eth0", "id": 40, "dhcp4": True}}, "wireguard": {}})
ups = [c[-1] for c in calls if c[:5] == (sys.executable, "--wait", "30", "connection", "up")]
check(err is None and ups == [net["nm_uuid"]("eth0.40")], f"apply brings up only what changed, not the running eth0 {ups} {err}")
calls.clear()
real_out = sys.stdout; sys.stdout = io.StringIO()
try:
    net["do_rollback"]()
finally:
    sys.stdout = real_out
calls.clear()
err, out = apply({"items": {"eth0": {"kind": "ethernet", "dhcp4": False, "addresses": ["192.0.2.52/24"]}}, "wireguard": {}})
ups = [c[-1] for c in calls if c[:5] == (sys.executable, "--wait", "30", "connection", "up")]
check(err is None and ups == [net["nm_uuid"]("eth0")], f"a changed connection is still brought up {ups}")
calls.clear()
real_out = sys.stdout; sys.stdout = io.StringIO()
try:
    net["do_rollback"]()
finally:
    sys.stdout = real_out
active[0] = {"name": "Wired connection 1", "uuid": "11111111-1111-1111-1111-111111111111", "device": "eth0"}

# NetworkManager not running: refused as before; the VPN path unchanged
net["nm_running"] = lambda: False
err, out = apply({"items": {"eth0": {"kind": "ethernet", "dhcp4": False}}, "wireguard": {}})
check(err == net["NM_ONLY"] and "systemctl enable --now NetworkManager" in err, f"no NetworkManager: refused, and how to start it ({err})")
src = Path("packaging/live/sbin/adminpanel-net").read_text()
check('"vpn_only": fed and not nm' in src and '"backend": "networkmanager" if nm else "networkd"' in src, "the page is told which way it works")
js = Path("static/page/network.js").read_text()
check('$("nmnote").hidden = d.backend !== "networkmanager";' in js, "the page says the changes are NetworkManager connections")
osr.write_text("ID=ubuntu\nID_LIKE=debian\n")
check(not net["fedora"](), "Debian keeps systemd-networkd")

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
