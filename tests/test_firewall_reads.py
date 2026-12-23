"""7.9.85: the panel reads the firewall far less often. On firewalld every reading is many firewall-cmd runs, each asking
polkit for permission, and polkitd's memory grows with every question (6 GB after 11 days on one server, with the VPN
page and its alerts reading every minute). Readings are now reused for 120 s, shared by everyone at the same moment,
never kept when they failed, and forgotten after anything that changes the firewall."""
import os, subprocess, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import firewall, blocked, network, vpnports, panelport
CALLS = []
STATUS = ["Status: active\nDefault: deny (incoming)\n"]
def fake_call(args):
    CALLS.append(args)
    out = {"status": STATUS[0], "added": "ufw allow 22/tcp\nufw allow 8443/tcp\n", "blocks": "192.0.2.1\n"}.get(args[0], '{"ok": true}')
    rc = 1 if args[0] == "vpnonly-status" and FAIL[0] else 0
    return subprocess.CompletedProcess(["helper", *args], rc, out, "boom" if rc else "")
FAIL = [False]
firewall._call = fake_call
n = lambda cmd: sum(1 for c in CALLS if c[0] == cmd)

ov = firewall.overview("panel", fresh=False); firewall.overview("panel", fresh=False)
check(n("status") == 1 and n("added") == 1 and ov["active"] and len(ov["rules"]) == 2, f"the VPN page's view reuses a reading: {CALLS}")
firewall.overview(user="kofi")
check(n("status") == 2 and n("added") == 2, "the Firewall page reads afresh when it opens")
firewall.overview("panel", fresh=False)
check(n("status") == 2, "and its reading is then reused by the VPN page")

firewall.run("allow", "9000", "tcp")
firewall.overview("panel", fresh=False)
check(n("status") == 3, "a change made here forgets the readings")

firewall._reads[("status",)] = (time.monotonic() - firewall.READ_FOR - 1, firewall._reads[("status",)][1])
firewall.run("status")
check(n("status") == 4, f"a reading older than {firewall.READ_FOR} s is not used")

FAIL[0] = True
firewall.run("vpnonly-status", "10.77.0.0/24"); firewall.run("vpnonly-status", "10.77.0.0/24")
check(n("vpnonly-status") == 2, "a failed reading is never kept")
FAIL[0] = False
firewall.run("vpnonly-status", "10.77.0.0/24"); firewall.run("vpnonly-status", "10.77.0.0/24"); firewall.run("vpnonly-status", "10.99.0.0/24")
check(n("vpnonly-status") == 4, "kept per question (another network is another reading)")
firewall.run("stale")
firewall.run("stale")
check(n("stale") == 2, "live connections (stale) are always read afresh")

import threading
firewall.forget(); CALLS.clear()
slow = fake_call
def slow_call(args):
    time.sleep(0.2); return slow(args)
firewall._call = slow_call
ts = [threading.Thread(target=firewall.run, args=("status",)) for _ in range(5)]
[t.start() for t in ts]; [t.join() for t in ts]
check(n("status") == 1, "five at the same moment share one reading")
firewall._call = fake_call

blocked.run("blocks", helper=blocked.UFW_HELPER); blocked.run("blocks", helper=blocked.UFW_HELPER)
check(n("blocks") == 1, "Blocked addresses reads through the same reuse")
blocked.run("block", "192.0.2.7", helper=blocked.UFW_HELPER)
blocked.run("blocks", helper=blocked.UFW_HELPER)
check(n("blocks") == 2 and ("block", "192.0.2.7") in CALLS, "blocking an address forgets the readings")

def forgets(what, fn):
    firewall.run("status"); before = n("status")
    try:
        fn()
    except Exception:
        pass
    firewall.run("status")
    check(n("status") == before + 1, f"{what} forgets the readings")
sp = subprocess.run
subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a[0], 0, '{"ports": []}', "")
try:
    forgets("applying network settings", lambda: network.run("apply"))
    forgets("a VPN port added", lambda: vpnports.run("add", "8080", "web"))
    forgets("moving the panel's port", lambda: panelport.helper("close-old"))
    firewall.run("status"); before = n("status")
    network.run("state"); vpnports.run("list"); firewall.run("status")
    check(n("status") == before, "reading the network or the VPN ports does not")
finally:
    subprocess.run = sp

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
