"""The firewall on Fedora and the RHEL family (7.4.0): adminpanel-ufw runs firewalld there and speaks ufw's words, so
the Firewall page, Blocked addresses, the stale-connection check and the safety rules work unchanged. A stand-in
firewall-cmd keeps its saved and running setup in a file; the helper runs as a program, as sudo runs it."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
d = Path(tempfile.mkdtemp()); os.environ["ADMINPANEL_DATA"] = str(d)
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

state = d / "fw.json"
calls = d / "calls"
fake = d / "firewall-cmd"
fake.write_text(f'''#!{sys.executable}
import json, sys
st = json.load(open({str(state)!r}))
a = sys.argv[1:]
open({str(calls)!r}, "a").write(" ".join(a) + "\\n")
if a == ["--state"]:
    print("running" if st["running"] else "not running"); sys.exit(0 if st["running"] else 252)
if not st["running"]:
    print("FirewallD is not running", file=sys.stderr); sys.exit(252)
if a == ["--get-default-zone"]:
    print(st["zone"]); sys.exit(0)
if a == ["--reload"]:
    st["runtime"] = json.loads(json.dumps(st["perm"])); json.dump(st, open({str(state)!r}, "w")); sys.exit(0)
where = "perm" if a[:1] == ["--permanent"] else "runtime"
if a[:1] == ["--permanent"]:
    a = a[1:]
c = st[where]
opt = dict(x.split("=", 1) if "=" in x else (x, "") for x in a)
z = opt.get("--zone")
if "--get-ipsets" in opt: print(" ".join(sorted(c["ipsets"]))); sys.exit(0)
if "--new-ipset" in opt:
    if where != "perm": sys.exit(2)
    c["ipsets"][opt["--new-ipset"]] = []
elif "--ipset" in opt:
    s = c["ipsets"].get(opt["--ipset"])
    if s is None: print("INVALID_IPSET", file=sys.stderr); sys.exit(116)
    if "--get-entries" in opt: print("\\n".join(s)); sys.exit(0)
    if "--add-entry" in opt: s.append(opt["--add-entry"])
    if "--remove-entry" in opt: s.remove(opt["--remove-entry"])
elif "--service" in opt:
    print(" ".join(st["services"].get(opt["--service"], []))); sys.exit(0)
else:
    zz = c["zones"].setdefault(z, {{"ports": [], "services": [], "rich": [], "sources": [], "target": "default"}})
    if "--list-ports" in opt: print(" ".join(zz["ports"])); sys.exit(0)
    if "--list-services" in opt: print(" ".join(zz["services"])); sys.exit(0)
    if "--list-rich-rules" in opt: print("\\n".join(zz["rich"])); sys.exit(0)
    if "--list-sources" in opt: print(" ".join(zz["sources"])); sys.exit(0)
    if "--get-target" in opt: print(zz["target"]); sys.exit(0)
    if "--add-source" in opt:
        if where == "runtime" and opt["--add-source"].startswith("ipset:") and opt["--add-source"][6:] not in c["ipsets"]: sys.exit(116)
        zz["sources"].append(opt["--add-source"])
    for k, f in (("--add-port", "ports"), ("--add-rich-rule", "rich")):
        if k in opt: zz[f].append(opt[k])
    for k, f in (("--remove-port", "ports"), ("--remove-rich-rule", "rich"), ("--remove-service", "services")):
        if k in opt: zz[f].remove(opt[k])
json.dump(st, open({str(state)!r}, "w"))
print("success")
''')
fake.chmod(0o755)
def zone(**k):
    z = {"ports": [], "services": [], "rich": [], "sources": [], "target": "default"}
    z.update(k)
    return z
FED = {"ports": ["8443/tcp"], "services": ["ssh", "cockpit", "dhcpv6-client"],
       "rich": ['rule family="ipv4" source address="10.77.0.0/24" port port="9000" protocol="tcp" accept',
                'rule family="ipv4" source address="192.0.2.9" forward-port port="80" protocol="tcp" to-port="8080"'],
       "target": "default"}
def reset(running=True, perm=None):
    p = {"zones": {"FedoraServer": zone(**(perm or FED)), "drop": zone(target="DROP")}, "ipsets": {}}
    state.write_text(json.dumps({"running": running, "zone": "FedoraServer", "perm": p, "runtime": json.loads(json.dumps(p)),
                                 "services": {"ssh": ["22/tcp"], "cockpit": ["9090/tcp"], "dhcpv6-client": ["546/udp"]}}))
    calls.write_text("")
def st():
    return json.loads(state.read_text())

osr = d / "os-release"; osr.write_text('ID=fedora\nVERSION_ID=44\n')
ss = d / "ss"; ss.write_text("#!/bin/sh\nexit 0\n"); ss.chmod(0o755)
# 7.9.73: a stand-in for systemctl too. Since 7.9.72 enable goes on to start firewalld after allowing SSH, and with the real
# systemctl a release check run as a normal user stopped at a password prompt (polkit, manage-unit-files).
sysctl_log = d / "systemctl.calls"
fake_systemctl = d / "systemctl"; fake_systemctl.write_text(f'#!/bin/sh\necho "$@" >> {sysctl_log}\nexit 0\n'); fake_systemctl.chmod(0o755)
port = d / "port"; port.write_text("8443\n")
src = Path("packaging/live/sbin/adminpanel-ufw").read_text()
check('FEDORA = os_family() == "fedora"\nmain()' in src and "    if FEDORA:" in src, "on Fedora the helper's ufw() is firewalld")
h = d / "adminpanel-ufw"
h.write_text(src.replace('FIREWALL_CMD = "/usr/bin/firewall-cmd"', f'FIREWALL_CMD = "{fake}"')
                .replace('FIREWALL_OFFLINE = "/usr/bin/firewall-offline-cmd"', f'FIREWALL_OFFLINE = "{fake}"')
                .replace('OS_RELEASE = "/etc/os-release"', f'OS_RELEASE = "{osr}"')
                .replace('PORT_FILE = "/var/lib/adminpanel/port"', f'PORT_FILE = "{port}"')
                .replace('"/usr/bin/ss"', f'"{ss}"').replace('"/usr/bin/systemctl"', f'"{fake_systemctl}"')
                .replace('UFW = "/usr/sbin/ufw"', 'UFW = "/nonexistent/ufw"'))
check("/usr/bin/systemctl" not in h.read_text(), "the test's helper can never reach the real systemctl")
def helper(*a):
    r = subprocess.run([sys.executable, "-I", str(h), *a], capture_output=True, text=True, timeout=30)
    return r.returncode, r.stdout, r.stderr

reset()
rc, out, err = helper("added")
lines = out.splitlines()
check(rc == 0 and "ufw allow 8443/tcp" in lines and "ufw allow 22/tcp comment 'service ssh'" in lines
      and "ufw allow 9090/tcp comment 'service cockpit'" in lines and "ufw allow 546/udp comment 'service dhcpv6-client'" in lines, f"ports and services as ufw lines: {lines}")
check("ufw allow from 10.77.0.0/24 to any port 9000 proto tcp" in lines, "a rich rule for one network and one port reads like ufw's")
check(any(l.startswith("ufw firewalld rich rule: rule family=\"ipv4\" source address=\"192.0.2.9\" forward-port") for l in lines), "other rich rules are shown as they are")
rc, out, err = helper("status")
check(rc == 0 and out.startswith("Status: active\n") and "Default: deny (incoming)" in out and "zone FedoraServer" in out
      and "22/tcp                     ALLOW IN    Anywhere" in out and "9000/tcp                   ALLOW IN    10.77.0.0/24" in out, "status reads like ufw's")

import firewall
real_run = firewall.run
firewall.run = lambda *a: subprocess.run([sys.executable, "-I", str(h), *a], capture_output=True, text=True, timeout=30)
ov = firewall.overview(user="kofi")
by = {r["raw"]: r for r in ov["rules"]}
check(ov["active"] and by["ufw allow 8443/tcp"]["manageable"] and by["ufw allow 8443/tcp"]["port"] == 8443
      and by["ufw allow from 10.77.0.0/24 to any port 9000 proto tcp"]["source"] == "10.77.0.0/24", "the Firewall page's list")
check(not by["ufw allow 22/tcp comment 'service ssh'"]["manageable"], "a service's port is shown, not offered for deleting as a plain rule")

rc, out, err = helper("allow", "5432", "tcp", "10.0.0.0/8")
s = st()
rr = 'rule family="ipv4" source address="10.0.0.0/8" port port="5432" protocol="tcp" accept'
check(rc == 0 and rr in s["perm"]["zones"]["FedoraServer"]["rich"] and rr in s["runtime"]["zones"]["FedoraServer"]["rich"], "allow from a network: a rich rule, saved and running")
rc, out, err = helper("allow", "51820", "udp")
s = st()
check(rc == 0 and "51820/udp" in s["perm"]["zones"]["FedoraServer"]["ports"] and "51820/udp" in s["runtime"]["zones"]["FedoraServer"]["ports"], "allow a port: saved and running")
rc, out, err = helper("delete", "51820", "udp")
check(rc == 0 and "51820/udp" not in st()["perm"]["zones"]["FedoraServer"]["ports"], "delete a port")
rc, out, err = helper("delete", "5432", "tcp", "10.0.0.0/8")
check(rc == 0 and rr not in st()["perm"]["zones"]["FedoraServer"]["rich"], "delete the rich rule")
rc, out, err = helper("delete", "9090", "tcp")
check(rc == 0 and "cockpit" not in st()["perm"]["zones"]["FedoraServer"]["services"], "deleting a service's port removes the service")
rc, out, err = helper("delete", "22", "tcp")
check(rc == 2 and "refusing" in err and "ssh" in st()["perm"]["zones"]["FedoraServer"]["services"], "SSH is never removed from here")
rc, out, err = helper("delete", "7777", "tcp")
check(rc != 0, "deleting a rule that is not there fails")

# blocks
rc, out, err = helper("block", "203.0.113.5")
s = st()
check(rc == 0 and out.strip() == "ok", f"block: {err}")
check(s["perm"]["ipsets"].get("adminpanel-block") == ["203.0.113.5"] and "ipset:adminpanel-block" in s["perm"]["zones"]["drop"]["sources"]
      and "ipset:adminpanel-block6" in s["perm"]["zones"]["drop"]["sources"], "the first block makes the two ipsets and sends them to the drop zone")
check(s["runtime"]["ipsets"].get("adminpanel-block") == ["203.0.113.5"], "and firewalld was reloaded, so it works now")
rc, out, err = helper("block", "2001:db8::/48")
check(rc == 0 and st()["perm"]["ipsets"]["adminpanel-block6"] == ["2001:db8::/48"], "IPv6 goes to its own set")
rc, out, err = helper("blocks")
check(out.split() == ["203.0.113.5", "2001:db8::/48"], f"blocks listed {out!r}")
rc, out, err = helper("block", "203.0.113.5")
check(rc == 2 and "already blocked" in err, "a second block of the same address is refused")
rc, out, err = helper("added")
check(out.splitlines()[1] == "ufw prepend deny from 203.0.113.5 comment 'adminpanel block'", "blocks come first, as ufw's prepended rules")
rc, out, err = helper("unblock", "203.0.113.5")
check(rc == 0 and st()["perm"]["ipsets"]["adminpanel-block"] == [] and st()["runtime"]["ipsets"]["adminpanel-block"] == [], "unblock, saved and running")
rc, out, err = helper("unblock", "198.51.100.1")
check(rc == 2 and "not blocked by this page" in err, "only the page's own blocks can be removed")
n_reload = calls.read_text().count("--reload")
helper("block", "198.51.100.0/24")
check(calls.read_text().count("--reload") == n_reload, "the sets are made once")

# stale connections read the same rules
ns = {"__name__": "x"}
code = h.read_text().replace('\nFEDORA = os_family() == "fedora"\nmain()', "\nFEDORA = True\n")
exec(compile(code, "adminpanel-ufw", "exec"), ns)
rules = [r for r in (ns["read_rule"](l) for l in ns["ufw"]("show", "added").stdout.splitlines() if l.strip().startswith("ufw ")) if r]
import ipaddress
A = ipaddress.ip_address
check(ns["allowed"](rules, False, A("198.51.100.7"), 8443) is False, "a blocked network is not allowed, even to an open port")
check(ns["allowed"](rules, False, A("192.0.2.50"), 8443) is True, "an open port is allowed")
check(ns["allowed"](rules, False, A("192.0.2.50"), 9000) is True, "the unknown forward rule counts as 'might let it in'")

# firewalld stopped: the saved setup is read and changed, and enable starts it
reset(running=False)
st0 = st(); st0["running"] = False; state.write_text(json.dumps(st0))
rc, out, err = helper("status")
check(out.startswith("Status: inactive"), "stopped firewalld is inactive")
check('run(SYSTEMCTL_BIN, "enable", "--now", "firewalld")' in src, "enable runs systemctl enable --now firewalld")
reset(perm={"ports": ["8443/tcp"], "services": [], "rich": [], "target": "default"})
rc, out, err = helper("enable")
# 7.9.72: no SSH rule: SSH is allowed first (never a lock-out), then firewalld starts; the panel's port was there already
calls_now = sysctl_log.read_text() if sysctl_log.exists() else ""
check("added: 22/tcp (SSH)" in out and "this panel" not in out and "22/tcp" in json.dumps(st()), f"no SSH rule: it is allowed first: {rc} {out!r} {err!r}")
check("enable --now firewalld" in calls_now, f"then firewalld is started (the stand-in systemctl): {calls_now!r}")

# a machine where everything is let in
reset(perm={"ports": [], "services": ["ssh"], "rich": [], "target": "ACCEPT"})
rc, out, err = helper("status")
check("Default: allow (incoming)" in out, "a zone with target ACCEPT lets everything in")
rc, out, err = helper("vpnonly-on", "10.77.0.0/24")
check(rc == 2 and "lets everything in by default" in err, "and 'Only through the VPN' refuses, as on ufw")

# Debian untouched
osr.write_text("ID=ubuntu\nID_LIKE=debian\n")
rc, out, err = helper("status")
check(rc == 2 and "ufw) is not installed" in err, "Debian still runs ufw")

import osfamily
L = osfamily.later("fedora")
check(not {"/firewall.html", "/blocked.html", "/listening.html"} & set(L) , f"pages shown on Fedora {L}")
# 7.9.47: the panel moved to another port; its port and the VPN's rich rule follow it
osr.write_text('ID=fedora\nVERSION_ID=44\n')
reset(perm={"ports": ["8443/tcp"], "services": ["ssh"], "target": "default",
            "rich": ['rule family="ipv4" source address="10.77.0.0/24" port port="8443" protocol="tcp" accept']})
rc, out, err = helper("panel-port-move", "8443", "9443")
z = st()["perm"]["zones"]["FedoraServer"]
check(rc == 0 and z["ports"] == ["9443/tcp"] and z["services"] == ["ssh"], f"firewalld: the open port moved {z['ports']} {out} {err}")
check(any('port="9443"' in r and '10.77.0.0/24' in r for r in z["rich"]) and not any('port="8443"' in r for r in z["rich"]), f"and the VPN's rich rule {z['rich']}")
check(st()["runtime"]["zones"]["FedoraServer"]["ports"] == ["9443/tcp"], "saved and running")
reset(perm={"ports": [], "services": ["ssh"], "rich": [], "target": "default"})
rc, out, err = helper("panel-port-move", "8443", "9443")
check(rc == 3, "firewalld: nothing let anyone reach the old port: exit 3")

f2b = Path("packaging/live/sbin/adminpanel-f2b").read_text()
check('tool = "dnf" if' in f2b and "sudo {tool} install fail2ban" in f2b, "fail2ban's install hint names dnf on Fedora")
sc = Path("packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
check("the Firewall page comes to Fedora in 7.4.0" not in sc and "firewall helper answers (firewalld)" in sc, "the self-check asks the firewall helper on Fedora")
firewall.run = real_run

# 7.9.85: one run of the helper reads the rules once, however often it needs them (each firewall-cmd is several questions
# to firewalld, and each of those a question to polkit, whose memory grows with them)
reset()
rc, out, err = helper("vpnonly-status", "10.77.0.0/24")
n = calls.read_text().splitlines()
check(rc == 0 and sum("--list-ports" in l for l in n) == 1 and sum("--get-ports" in l for l in n) == 3,
      f"vpnonly-status reads the rules once ({len(n)} firewall-cmd runs): {[l for l in n if 'list-ports' in l]}")
reset()
rc, out, err = helper("delete", "9090", "tcp")
check(rc == 0 and "cockpit" not in st()["perm"]["zones"]["FedoraServer"]["services"], "a change in the same run still works (a service's port)")

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
