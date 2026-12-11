"""Network pages on Fedora and the RHEL family (7.6.0): NetworkManager owns Ethernet, VLANs, bridges and bonds, so the
network helper changes VPNs only there; the VPN needs systemd-networkd running beside NetworkManager; the proxy's
package-tool switch writes dnf's setting (a drop-in for dnf 5, one marked line for dnf 4, never two proxies); relays
warn rather than widen firewalld's zone; and the VPN-only ports open as firewalld rich rules."""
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
    code = Path(path).read_text().rsplit("\nmain()", 1)[0]
    exec(compile(code, path, "exec"), ns)
    ns.update(paths)
    return ns

osr = d / "os-release"; osr.write_text("ID=fedora\nVERSION_ID=44\n")
state_dir = d / "state"; state_dir.mkdir()
net = load("packaging/live/sbin/adminpanel-net", OS_RELEASE=osr, STATE_DIR=state_dir, STATE_FILE=state_dir / "network.json",
           LOCK_FILE=state_dir / "net.lock", PENDING=state_dir / "net-pending", PROXY_FILE=state_dir / "proxy.json",
           NETDIR=d / "network", SNAP_DIR=state_dir / "net-snapshot", WG_DIR=state_dir / "wg",
           ENV_FILE=d / "environment", APT_FILE=d / "95adminpanel-proxy", DNF_CONF=d / "dnf.conf",
           DNF5_PROXY=d / "libdnf5.conf.d" / "90-adminpanel-proxy.conf", DNF5=d / "no-dnf5", SYSCTL_FILE=d / "60-vpn.conf")
check(net["fedora"](), "Fedora is seen")
answers = {}
def fake_run(*a):
    rc, out = answers.get(tuple(a), (0, ""))
    return subprocess.CompletedProcess(a, rc, out, "")
net["run"] = fake_run
Bad = net["Bad"]
def apply(req):
    real = sys.stdin
    sys.stdin = io.StringIO(json.dumps(req))
    try:
        net["cmd_apply"]()
        return None
    except Bad as e:
        return str(e)
    finally:
        sys.stdin = real

err = apply({"scope": "network", "state": {"items": {"eth0": {"kind": "ethernet", "dhcp4": False}}, "wireguard": {}}})
check(err == net["NM_ONLY"], f"without NetworkManager running, Ethernet changes are refused on Fedora: {err}")
check("nmcli" in net["NM_ONLY"] and "NetworkManager" in net["NM_ONLY"], "and the message says what to do instead")
answers[("systemctl", "is-active", "systemd-networkd")] = (3, "inactive\n")
err = apply({"scope": "vpn", "state": {"items": {}, "wireguard": {"adminvpn": {"address": "10.77.0.1/24"}}}})
check(err == net["NETWORKD_NEEDED"] and "sudo systemctl enable --now systemd-networkd" in err, f"a VPN needs networkd running: {err}")
answers[("systemctl", "is-active", "systemd-networkd")] = (0, "active\n")
(state_dir / "net-pending").write_text("{}")
err = apply({"scope": "vpn", "state": {"items": {}, "wireguard": {"adminvpn": {"address": "10.77.0.1/24"}}}})
check(err == "A previous change is still waiting to be kept or reverted", f"with networkd running, a VPN change goes on to the usual checks: {err}")
err = apply({"scope": "network", "state": {"items": {}, "wireguard": {}}})
check(err == "A previous change is still waiting to be kept or reverted", "an unchanged interface list is not refused")
(state_dir / "net-pending").unlink()
err = apply({"scope": "vpn", "state": {"items": {}, "wireguard": {}}})
check(err is None or err != net["NETWORKD_NEEDED"], "removing every VPN does not need networkd")

# the proxy, dnf 4: one marked line in [main]
dnf = d / "dnf.conf"
dnf.write_text("[main]\ngpgcheck=True\ninstallonly_limit=3\n")
net["write_dnf_proxy"]("http://proxy.lan:3128")
check(dnf.read_text() == "[main]\n" + net["DNF_MARK"] + "\nproxy=http://proxy.lan:3128\ngpgcheck=True\ninstallonly_limit=3\n", f"dnf 4: a marked line {dnf.read_text()!r}")
net["write_dnf_proxy"]("http://other:8080")
check(dnf.read_text().count("proxy=") == 1 and "proxy=http://other:8080" in dnf.read_text(), "changed in place, never two")
net["write_dnf_proxy"]("")
check(dnf.read_text() == "[main]\ngpgcheck=True\ninstallonly_limit=3\n", "removed again, the rest as it was")
dnf.write_text("[main]\nproxy=http://by-hand:3128\n")
try:
    net["write_dnf_proxy"]("http://proxy.lan:3128"); check(False, "a proxy set by hand is left alone")
except Bad as e:
    check("set by hand" in str(e) and dnf.read_text() == "[main]\nproxy=http://by-hand:3128\n", "a proxy set by hand is left alone, and the change refused")
# dnf 5: a drop-in
d5 = d / "dnf5"; d5.write_text(""); net["DNF5"] = d5
net["write_dnf_proxy"]("http://proxy.lan:3128")
f5 = net["DNF5_PROXY"]
check(f5.read_text().endswith("[main]\nproxy=http://proxy.lan:3128\n") and oct(f5.stat().st_mode & 0o777) == "0o644", "dnf 5: a drop-in file")
net["write_dnf_proxy"]("")
check(not f5.exists(), "and it goes when the proxy is off")
dnf.write_text("[main]\n")
net["DNF5"] = d / "no-dnf5"
real = sys.stdin
sys.stdin = io.StringIO(json.dumps({"enabled": True, "http": "http://proxy.lan:3128", "no_proxy": [], "apt": True, "environment": False}))
out = io.StringIO(); real_out = sys.stdout; sys.stdout = out
try:
    net["cmd_proxy_set"]()
finally:
    sys.stdin, sys.stdout = real, real_out
check("proxy=http://proxy.lan:3128" in dnf.read_text() and not (d / "95adminpanel-proxy").exists(), "the page's switch sets dnf, not apt, on Fedora")
sys.stdout = io.StringIO()
try:
    net["cmd_proxy_get"]()
    got = json.loads(sys.stdout.getvalue())
finally:
    sys.stdout = real_out
check(got["tool"] == "dnf" and got["enabled"] and got["apt"], f"proxy-get says dnf {got}")

# relays: warn, do not widen the zone
net["FIREWALL_CMD"] = sys.executable          # any file that exists
answers[(sys.executable, "--query-forward")] = (1, "no\n")
w = net["sync_relay"]({"wireguard": {"adminvpn": {"relay": True, "isolate": True}}})
check(any("--add-forward" in x for x in w), f"a relay on firewalld warns how to allow forwarding {w}")
answers[(sys.executable, "--query-forward")] = (0, "yes\n")
check(not any("--add-forward" in x for x in net["sync_relay"]({"wireguard": {"adminvpn": {"relay": True}}})), "no warning when the zone forwards")
src = Path("packaging/live/sbin/adminpanel-net").read_text()
check('"vpn_only": fed' in src and '"networkd": networkd_running() if fed else True' in src, "the state tells the pages")
osr.write_text("ID=ubuntu\nID_LIKE=debian\n")
check(not net["fedora"](), "Debian as before")
err = apply({"scope": "network", "state": {"items": {"eth0": {"kind": "ethernet"}}, "wireguard": {}}})
check(err != net["NM_ONLY"], "Debian may change Ethernet")

# VPN-only ports: a rich rule with the VPN address as destination
vp = load("packaging/live/sbin/adminpanel-vpnports")
calls = []
def vrun(*a, timeout=30):
    calls.append(a)
    if a[-1] == "--get-default-zone":
        return subprocess.CompletedProcess(a, 0, "FedoraServer\n", "")
    return subprocess.CompletedProcess(a, 0, "success\n", "")
vp["run"] = vrun
vp["firewalld"]("allow", "from", "10.77.0.0/24", "to", "10.77.0.1", "port", "5432", "proto", "tcp", "comment", "adminpanel-vpnport")
rule = 'rule family="ipv4" source address="10.77.0.0/24" destination address="10.77.0.1" port port="5432" protocol="tcp" accept'
check(("/usr/bin/firewall-cmd", "--permanent", "--zone=FedoraServer", "--add-rich-rule=" + rule) in calls
      and ("/usr/bin/firewall-cmd", "--zone=FedoraServer", "--add-rich-rule=" + rule) in calls, f"opened to the VPN only, saved and running {calls}")
calls.clear()
vp["firewalld"]("delete", "allow", "from", "10.77.0.0/24", "to", "10.77.0.1", "port", "5432", "proto", "tcp")
check(("/usr/bin/firewall-cmd", "--permanent", "--zone=FedoraServer", "--remove-rich-rule=" + rule) in calls, "and closed again")
check(vp["firewalld"]("allow", "5432/tcp") is None, "nothing else is made")

# 7.9.1, found on Fedora 45 with SELinux enforcing: networkd may not read keys labelled var_lib_t
wg = state_dir / "wg"; wg.mkdir(exist_ok=True)
seen = []
net["run"] = lambda *a: (seen.append(a), subprocess.CompletedProcess(a, 0, "", ""))[1]
net["SELINUX_ENFORCE"] = d / "no-selinux"
net["label_keys"]()
check(seen == [], "no SELinux: nothing is labelled")
net["SELINUX_ENFORCE"] = osr; net["CHCON"] = sys.executable
net["label_keys"]()
check(seen == [(sys.executable, "-R", "-t", "etc_t", str(wg))], f"SELinux: the key folder gets networkd's label {seen}")
check("label_keys()" in Path("packaging/live/sbin/adminpanel-net").read_text().split("def fix_key_modes")[1].split("\ndef ")[0],
      "every time the keys are made ready for networkd")
post = Path("packaging/rpm/post.sh").read_text()
check("semanage fcontext -a -t etc_t '/var/lib/adminpanel/wg(/.*)?'" in post and "restorecon -R /var/lib/adminpanel/wg" in post,
      "the .rpm adds a lasting rule")
journal = ("adminvpn: netdev ready\nadminvpn: Failed to read private key from '/var/lib/adminpanel/wg/adminvpn.f5064f07.key', "
           "ignoring network device: Permission denied\nenp1s0: Gained carrier\n")
net["run"] = lambda *a: subprocess.CompletedProcess(a, 0, journal if a[0] == "journalctl" else "", "")
why = net["networkd_reason"]({"adminvpn"})
check(why.startswith("adminvpn: Failed to read private key") and "Permission denied" in why, f"networkd's own reason is found {why!r}")
check(net["networkd_reason"]({"wg1"}) == "", "and only for the interfaces asked about")
def no_journal(*a):
    raise FileNotFoundError(a[0])
net["run"] = no_journal
check(net["networkd_reason"]({"adminvpn"}) == "", "no journal: no reason, and no error")
net["run"] = fake_run
check("systemd-networkd said:" in Path("packaging/live/sbin/adminpanel-net").read_text(), "the error says it instead of blaming the module")

import osfamily
check(not {"/vpn.html", "/proxy.html"} & set(osfamily.later("fedora")), "VPN and Proxy are shown on Fedora")
js = Path("static/page/network.js").read_text()
check('$("nmonly").hidden = !d.vpn_only;' in js and '$("addbtns").hidden = !!d.vpn_only;' in js, "the Interfaces page shows, but offers no changes, on Fedora")
check('apInstallBtn("wireguard-tools")' in Path("static/page/vpn.js").read_text() and 'id="nonetworkd"' in Path("static/vpn.html").read_text(), "the VPN page names dnf and networkd (7.9.8: Install buttons, apInstall gives dnf)")
check("systemd-networkd" in Path("packaging/rpm/build-rpm.sh").read_text(), "the .rpm recommends systemd-networkd")
setup = Path("packaging/files/usr/sbin/adminpanel-setup").read_text()
check("not_yet \"\\\"Only through the VPN\\\"\"" not in setup and "/usr/local/sbin/adminpanel-ufw status | grep" in setup, "Only through the VPN works on Fedora")

# 7.9.1, from the Fedora 45 test round
check(setup.count("tolower($1)==\"passwordauthentication\"") == 3 and '$1=="passwordauthentication"' not in setup,
      "setup reads sshd -T whatever the case (OpenSSH 10.6 prints PasswordAuthentication)")
r = subprocess.run(["awk", 'tolower($1)=="passwordauthentication"{print tolower($2)}'], input="PasswordAuthentication yes\nPermitRootLogin no\n",
                   capture_output=True, text=True)
check(r.stdout == "yes\n", "and finds the value")
check('if [ "$1" -ge 2 ]; then' in post and "adminpanel: updated. To check it:  sudo adminpanel-selfcheck" in post,
      "an update or downgrade does not say to run setup again")
sc = Path("packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
check("elif rpm -q systemd-networkd" in sc and "VPNs (only needed for that): sudo systemctl enable --now systemd-networkd\"" in sc,
      "systemd-networkd installed but off: only the command to start it")
check("fedoraproject.org/static/hotspot.txt" in Path("network.py").read_text(), "the proxy test asks Fedora's servers on Fedora")

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
