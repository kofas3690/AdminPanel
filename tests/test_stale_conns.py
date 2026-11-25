"""Connections the firewall no longer allows (6.43.0): finding them the way ufw judges new ones, never ending one it might
still let in, never touching SSH, and the routes. The helper runs against stand-ins for ufw and ss."""
import contextlib, io, ipaddress, json, os, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, str(ROOT))
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

src = (ROOT / "packaging/live/sbin/adminpanel-ufw").read_text()
ns = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-ufw", "exec"), ns)
ns["own_addresses"] = lambda: [ipaddress.ip_address("172.26.14.155"), ipaddress.ip_address("10.77.0.1")]
sud = (ROOT / "packaging/files/usr/share/adminpanel/sudoers/adminpanel-ufw").read_text()
check('adminpanel-ufw stale ""' in sud and "adminpanel-ufw end-stale *" in sud, "sudo allows listing and ending")

M = {"active": True, "default": "deny", "rules": [], "apps": {"Nginx Full": "Ports:\n  80,443/tcp\n", "OpenSSH": "Ports:\n  22/tcp\n"},
     "listen": ["0.0.0.0:22", "0.0.0.0:8443", "[::]:8443", "127.0.0.1:8000", "0.0.0.0:443"], "conns": [], "killed": []}

def fake_ufw(*args):
    ok = lambda out="", rc=0: subprocess.CompletedProcess(args, rc, out, "")
    if args[0] == "status":
        return ok(f"Status: {'active' if M['active'] else 'inactive'}\nDefault: {M['default']} (incoming), allow (outgoing), disabled (routed)\n")
    if args[:2] == ("show", "added"):
        return ok("Added user rules (see 'ufw status' for running firewall):\n" + "".join(r + "\n" for r in M["rules"]))
    if args[:2] == ("app", "info"):
        t = M["apps"].get(args[2])
        return ok(f"Profile: {args[2]}\nTitle: x\n\n{t}") if t else ok("", 1)
    raise AssertionError(args)

def fake_run(*args):
    a = list(args)
    if a[:3] == [ns["SS"], "-H", "-ltn"]:
        return subprocess.CompletedProcess(a, 0, "".join(f"LISTEN 0 4096 {x} 0.0.0.0:*\n" for x in M["listen"]), "")
    if a[:5] == [ns["SS"], "-H", "-tn", "state", "established"]:
        return subprocess.CompletedProcess(a, 0, "".join(f"0 0 {l} {p}\n" for l, p in M["conns"]), "")
    if a[:2] == [ns["SS"], "-K"]:
        M["killed"].append(a[-1])
        filt = a[-1]
        port = int(filt.split("sport = :")[1].split()[0]); who = filt.split("dst ")[1].rstrip(" )")
        n = sum(1 for l, p in M["conns"] if l.rsplit(":", 1)[1] == str(port) and str(ns["addr"](p.rsplit(":", 1)[0])) == who)
        return subprocess.CompletedProcess(a, 0, "x\n" * n, "")
    raise AssertionError(a)

ns["ufw"], ns["run"] = fake_ufw, fake_run

def cmd(*argv):
    out, err = io.StringIO(), io.StringIO()
    sys.argv = ["adminpanel-ufw", *argv]
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            ns["main"]()
        except SystemExit as e:
            code = e.code or 0
    try:
        return code, json.loads(out.getvalue()), err.getvalue()
    except ValueError:
        return code, None, err.getvalue()

def stale():
    ns["_apps"].clear()
    return cmd("stale")[1]
pairs = lambda: [(s["remote"], s["port"], s["count"]) for s in stale()["stale"]]

VPN = "ufw allow from 10.77.0.0/24 to any port 8443 proto tcp"
M["rules"] = ["ufw allow 22/tcp", VPN]
M["conns"] = [("172.26.14.155:8443", "154.160.0.45:35721"), ("[::ffff:172.26.14.155]:8443", "[::ffff:154.160.0.45]:35800"),
              ("10.77.0.1:8443", "10.77.0.4:50000"), ("172.26.14.155:22", "1.2.3.4:5000"), ("127.0.0.1:8000", "127.0.0.1:41000"),
              ("172.26.14.155:41234", "151.101.1.1:443"), ("172.26.14.155:8443", "172.26.14.155:39000")]
j = stale()
check(j["active"] is True and j["certain"] is True, f"status: {j}")
check(pairs() == [("154.160.0.45", 8443, 2)], f"only the old browser from outside the VPN (two connections, IPv4 and IPv4-in-IPv6): {pairs()}")
check(not any(s["port"] == 22 for s in j["stale"]), "SSH is never listed, even from an address no rule allows")
M["rules"] = ["ufw allow 22/tcp", "ufw allow 8443/tcp"]
check(pairs() == [], "a rule for everyone: nothing is stale")
M["rules"] = ["ufw allow 22/tcp", VPN]; M["default"] = "allow"
check(pairs() == [], "a firewall that lets everything in by default: nothing is stale")
M["default"] = "deny"; M["active"] = False
check(stale() == {"active": False, "stale": [], "certain": True}, "an inactive firewall judges nothing")
M["active"] = True

# first match decides, as in ufw
M["rules"] = ["ufw prepend deny from 154.160.0.0/16 comment 'adminpanel block'", "ufw allow 8443/tcp", "ufw allow 22/tcp"]
check(pairs() == [("154.160.0.45", 8443, 2)], "a block at the top wins over an allow below it")
M["rules"] = ["ufw insert 1 deny from 154.160.0.45", "ufw allow 8443/tcp"]
check(pairs() == [("154.160.0.45", 8443, 2)], "an inserted deny too")
M["rules"] = ["ufw allow 8443/tcp", "ufw deny from 154.160.0.45"]
check(pairs() == [], "a deny below an allow does not stop it (ufw's own order)")
M["rules"] = ["ufw allow proto tcp from 154.160.0.0/24 to any port 8000:9000", VPN]
check(pairs() == [], "port ranges")
M["rules"] = ["ufw allow 8443/udp", VPN]
check(pairs() == [("154.160.0.45", 8443, 2)], "a UDP rule does not let TCP in")
M["rules"] = ["ufw allow 'Nginx Full'", VPN]; M["conns"].append(("172.26.14.155:443", "154.160.0.45:36000"))
check(pairs() == [("154.160.0.45", 8443, 2)], f"an application profile covers its own ports only: {pairs()}")
M["rules"] = ["ufw allow MysteryApp", VPN]
j = stale()
check(j["stale"] == [] and j["certain"] is False, "an unknown application could allow anything: nothing is ended, and it says so")
M["rules"] = ["ufw allow in on eth0 to any port 8443 proto tcp", VPN]
j = stale()
check(not any(x["port"] == 8443 for x in j["stale"]) and j["certain"] is False, f"a rule for one network card might be the one that lets it in: {j}")
M["rules"] = ["ufw route allow in on adminvpn out on adminvpn comment 'adminpanel vpn relay'", VPN]
check(pairs() == [("154.160.0.45", 443, 1), ("154.160.0.45", 8443, 2)], "route rules are about forwarded traffic and are ignored")
M["conns"].pop()
M["conns"].append(("[2001:db8::1]:8443", "[2001:db8::5]:40000"))
M["rules"] = ["ufw allow from 154.160.0.0/16 to any port 8443 proto tcp", VPN]
check(pairs() == [("2001:db8::5", 8443, 1)], f"an IPv4 source does not let an IPv6 address in: {pairs()}")
M["conns"].pop()

# ending: never this browser, never SSH
M["rules"] = ["ufw allow 22/tcp", VPN]
M["conns"] += [("172.26.14.155:8443", "198.51.100.7:1000")]
c, j, e = cmd("end-stale", "154.160.0.45")
check(c == 0 and j == {"ended": 1} and M["killed"] == ["( sport = :8443 and dst 198.51.100.7 )"], f"only the others are ended: {j} {M['killed']}")
M["killed"].clear()
c, j, e = cmd("end-stale", "-")
check(j["ended"] == 3 and all("sport = :22" not in k for k in M["killed"]), f"with nobody to keep, all of them, and still no SSH: {j} {M['killed']}")
check(cmd("end-stale", "not-an-ip")[0] != 0 and cmd("stale", "x")[0] != 0, "bad arguments are refused")
# 6.45.0: only one address (the Block button)
M["killed"].clear()
M["conns"] += [("172.26.14.155:8443", "198.51.100.7:1001")]
c, j, e = cmd("end-stale", "154.160.0.45", "198.51.100.7")
check(c == 0 and j["ended"] == 2 and M["killed"] == ["( sport = :8443 and dst 198.51.100.7 )"], f"only that address: {j} {M['killed']}")
M["killed"].clear()
c, j, e = cmd("end-stale", "154.160.0.45", "154.160.0.45")
check(c == 0 and j["ended"] == 0 and M["killed"] == [], "never this browser, even when asked for by name")
check(cmd("end-stale", "-", "nope")[0] != 0 and cmd("end-stale", "-", "1.2.3.4", "x")[0] != 0, "bad arguments are refused")

# ---- the routes
from fastapi import FastAPI
from fastapi.testclient import TestClient
import firewall, auth, roles
from auth import current_user
calls = []
def fake_fw(*args):
    calls.append(args)
    if args[0] == "stale":
        return subprocess.CompletedProcess(args, 0, json.dumps({"active": True, "certain": True, "stale": [
            {"remote": "203.0.113.9", "port": 8443, "count": 1}, {"remote": "198.51.100.7", "port": 8443, "count": 2}]}), "")
    if args[0] == "end-stale":
        return subprocess.CompletedProcess(args, 0, json.dumps({"ended": 2}), "")
    raise AssertionError(args)
firewall.run = fake_fw
app = FastAPI(); app.include_router(firewall.router); app.dependency_overrides[current_user] = lambda: "boss"
c = TestClient(app, client=("203.0.113.9", 4444))
j = c.get("/api/firewall/stale").json()
check([s["you"] for s in j["stale"]] == [True, False], f"this browser's own row is marked: {j}")
r = c.post("/api/firewall/stale/end")
check(r.status_code == 200 and r.json()["ended"] == 2 and calls[-1] == ("end-stale", "203.0.113.9"), f"ending keeps this browser: {calls[-1]}")
check('"firewall_end_stale"' in open(os.path.join(d, "audit.log")).read(), "ending is in the audit log")
r = c.post("/api/firewall/stale/end", json={"address": "198.51.100.7"})
check(r.status_code == 200 and calls[-1] == ("end-stale", "203.0.113.9", "198.51.100.7"), f"one address only: {calls[-1]}")
check(c.post("/api/firewall/stale/end", json={"address": "1.2.3"}).status_code in (400, 422) and calls[-1][0] == "end-stale" and len(calls[-1]) == 3 and calls[-1][2] == "198.51.100.7",
      "a bad address is refused before the helper")
check(c.post("/api/firewall/stale/end", json={"address": "x;rm"}).status_code == 422, "only address characters")
check(roles.decide("operator", "POST", "/api/firewall/stale/end") is not None and roles.decide("viewer", "GET", "/api/firewall/stale") is None,
      "everyone can look, only administrators can end")
check(roles.decide("admin", "POST", "/api/firewall/stale/end", phone=True) is not None, "a phone cannot end connections")
js = (ROOT / "static/page/firewall.js").read_text()
check("/api/firewall/stale/end" in js and "this browser (kept open)" in js and "loadStale();" in js and "SSH connections (port 22) are never" in js, "the Firewall page shows and ends them")
check('href="/firewall.html"' in (ROOT / "static/blocked.html").read_text(), "the Blocked page points there")
check('post("/api/blocked/block", { address: s.remote })' in js and 'post("/api/firewall/stale/end", { address: s.remote })' in js and "if (!s.you)" in js,
      "6.45.0: each row (not this browser) can be blocked, and only its connections are then ended")

print("\n".join(fails) if fails else "stale connections ok")
sys.exit(1 if fails else 0)
