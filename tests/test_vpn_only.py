"""The firewall helper's "only through the VPN" commands (6.42.0), against a stand-in for ufw.

Checks what is closed and what is left alone, that the automatic undo is set up before anything changes and really puts
back what was removed, the refusals, the console way back, and that connections from outside are ended when it is kept."""
import contextlib, io, json, os, re, shlex, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

src = (ROOT / "packaging/live/sbin/adminpanel-ufw").read_text()
check(src.rstrip().endswith("\nmain()"), "the helper ends with main()")
ns = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-ufw", "exec"), ns)
tmp = Path(tempfile.mkdtemp())
ns["PORT_FILE"] = str(tmp / "port"); (tmp / "port").write_text("8443\n")
ns["UNDO_FILE"] = str(tmp / "vpnonly-undo.json")
sudoers = (ROOT / "packaging/files/usr/share/adminpanel/sudoers/adminpanel-ufw").read_text()
check("adminpanel-ufw vpnonly-on *" in sudoers and 'adminpanel-ufw vpnonly-off ""' in sudoers and "vpnonly-undo" not in sudoers,
      "sudo lets the panel close, keep and reopen, but only the root timer runs the undo")


class UFW:
    """Keeps rules as 'ufw show added' prints them."""
    def __init__(self, rules, active=True, default="deny"):
        self.rules, self.active, self.default, self.calls, self.fail_delete = list(rules), active, default, [], None

    @staticmethod
    def canon(args):
        a = [x for x in args]
        if "comment" in a:
            a = a[: a.index("comment")]
        verb = a[0]
        rest = a[1:]
        if rest and rest[0] == "proto":                       # allow proto tcp from X to any port P
            proto, rest = rest[1], rest[2:]
            return f"ufw {verb} " + " ".join(rest) + f" proto {proto}"
        return f"ufw {verb} " + " ".join(rest)

    def __call__(self, *args):
        self.calls.append(list(args))
        done = lambda out="", rc=0: subprocess.CompletedProcess(args, rc, out, "" if rc == 0 else "ERROR")
        if args[0] == "status":
            v = f"Status: {'active' if self.active else 'inactive'}\n"
            if len(args) > 1:
                v += f"Logging: on (low)\nDefault: {self.default} (incoming), allow (outgoing), disabled (routed)\n"
            return done(v)
        if args[:2] == ("show", "added"):
            return done("Added user rules (see 'ufw status' for running firewall):\n" + "".join(r + "\n" for r in self.rules))
        if args[0] == "delete":
            want = self.canon(args[1:])
            if self.fail_delete and self.fail_delete in want:
                return done(rc=1)
            for r in self.rules:
                if self.canon(shlex.split(r)[1:]) == want:
                    self.rules.remove(r)
                    return done("Rule deleted\n")
            return done("Could not delete non-existent rule\n")
        line = "ufw " + " ".join(shlex.quote(x) if " " in x else x for x in args)
        canon = self.canon(args)
        if canon.startswith("ufw allow from") or canon.startswith("ufw allow proto"):
            line = canon
        if not any(self.canon(shlex.split(r)[1:]) == self.canon(args) for r in self.rules):
            self.rules.append(self.canon(args) + (f" comment '{args[args.index('comment') + 1]}'" if "comment" in args else ""))
        return done("Rule added\n")


class Sys:
    def __init__(self):
        self.calls, self.fail_run, self.ss_out = [], False, ""

    def __call__(self, *args):
        self.calls.append(list(args))
        if args[0] == ns["SYSTEMD_RUN"]:
            return subprocess.CompletedProcess(args, 1 if self.fail_run else 0, "", "Failed to start transient timer unit" if self.fail_run else "")
        if args[0] == ns["SS"]:
            return subprocess.CompletedProcess(args, 0, self.ss_out, "")
        return subprocess.CompletedProcess(args, 0, "", "")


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
        j = json.loads(out.getvalue())
    except ValueError:
        j = None
    return code, j, err.getvalue().strip()


def setup(rules, **kw):
    U, S = UFW(rules, **kw), Sys()
    ns["ufw"], ns["run"] = U, S
    if os.path.exists(ns["UNDO_FILE"]):
        os.unlink(ns["UNDO_FILE"])
    return U, S

NET = "10.77.0.0/24"
VPN = "ufw allow from 10.77.0.0/24 to any port 8443 proto tcp"
BASE = ["ufw allow 22/tcp", "ufw allow 8443/tcp", "ufw allow from 203.0.113.0/24 to any port 8443 proto tcp", VPN,
        "ufw allow 51819/udp", "ufw allow 80/tcp", "ufw allow 8443/udp", "ufw limit 8443/tcp", "ufw allow 9443/tcp"]

# ---- status
U, S = setup(BASE)
c, j, e = cmd("vpnonly-status", NET)
check(c == 0 and j["port"] == 8443 and j["vpn_rule"] is True and j["pending"] is False and j["closed_by_default"] is True, f"status: {j} {e}")
check(j["outside"] == ["ufw allow 8443/tcp", "ufw allow from 203.0.113.0/24 to any port 8443 proto tcp", "ufw limit 8443/tcp"],
      f"what opens the panel to others (not 8443/udp, 9443 or 80): {j['outside']}")

# ---- on: the undo is set up first, then only the panel's outside rules go
c, j, e = cmd("vpnonly-on", NET)
check(c == 0 and j["changed"] is True and j["seconds"] == 120 and len(j["removed"]) == 3, f"on: {j} {e}")
check(U.rules == ["ufw allow 22/tcp", VPN, "ufw allow 51819/udp", "ufw allow 80/tcp", "ufw allow 8443/udp", "ufw allow 9443/tcp"],
      f"SSH, the VPN's own rules and other ports are left alone: {U.rules}")
run_call = next(x for x in S.calls if x[0] == ns["SYSTEMD_RUN"])
check(run_call[-2:] == [ns["SELF"], "vpnonly-undo"] and "--on-active=120s" in run_call and "--unit=adminpanel-vpnonly-undo" in run_call, f"the undo timer: {run_call}")
first_delete = next(i for i, x in enumerate(U.calls) if x[0] == "delete")
check(S.calls.index(run_call) >= 0 and os.path.exists(ns["UNDO_FILE"]), "the undo record exists")
check(oct(os.stat(ns["UNDO_FILE"]).st_mode & 0o777) == "0o600", "the undo record is root's only")
c2, j2, _ = cmd("vpnonly-status", NET)
check(j2["pending"] is True and j2["outside"] == [], "status: closed, waiting to be kept")
check(cmd("vpnonly-on", NET)[0] != 0 and "already waiting" in cmd("vpnonly-on", NET)[2], "a second change while one waits is refused")

# ---- the automatic undo puts everything back
c, j, e = cmd("vpnonly-undo")
check(c == 0 and sorted(j["restored"]) == sorted(["ufw allow 8443/tcp", "ufw allow from 203.0.113.0/24 to any port 8443 proto tcp", "ufw limit 8443/tcp"]), f"undo: {j} {e}")
check(set(BASE) <= set(U.rules) and not os.path.exists(ns["UNDO_FILE"]), f"every rule is back: {U.rules}")
check([ns["SYSTEMCTL"], "stop", "adminpanel-vpnonly-undo.timer"] in S.calls, "the timer is stopped")
check(cmd("vpnonly-undo")[1] == {"restored": []}, "an undo with nothing to undo does nothing")

# ---- keep: the timer goes, and connections from outside are ended
U, S = setup(BASE)
cmd("vpnonly-on", NET)
S.ss_out = "ESTAB 0 0 172.26.14.155:8443 154.160.0.45:35721\nESTAB 0 0 172.26.14.155:8443 198.51.100.4:50000\n"
c, j, e = cmd("vpnonly-keep", NET)
check(c == 0 and j == {"kept": True, "closed": 2} and not os.path.exists(ns["UNDO_FILE"]), f"keep: {j} {e}")
ss = next(x for x in S.calls if x[0] == ns["SS"])
check(ss[1:] == ["-K", "-H", "-tn", "state", "established", "( sport = :8443 and not dst 10.77.0.0/24 )"], f"only connections to the panel from outside the VPN are ended: {ss}")
check(cmd("vpnonly-keep", NET)[0] != 0, "nothing left to keep")
check(cmd("vpnonly-undo")[1] == {"restored": []} and "ufw allow 8443/tcp" not in U.rules, "a late timer after keeping changes nothing")

# ---- off: open to everyone again (the console way back too)
c, j, e = cmd("vpnonly-off")
check(c == 0 and j == {"open": True, "port": 8443} and "ufw allow 8443/tcp" in U.rules, f"off: {j} {U.rules}")
n = len(U.rules); cmd("vpnonly-off")
check(len(U.rules) == n, "off twice adds nothing twice")
U, S = setup(BASE); cmd("vpnonly-on", NET); cmd("vpnonly-off")
check(not os.path.exists(ns["UNDO_FILE"]) and [ns["SYSTEMCTL"], "stop", "adminpanel-vpnonly-undo.timer"] in S.calls, "off while waiting cancels the undo")

# ---- no VPN rule yet: it is added, with the outside ones removed
U, S = setup(["ufw allow 22/tcp", "ufw allow 8443/tcp comment 'panel'"])
c, j, e = cmd("vpnonly-on", NET)
check(c == 0 and VPN in U.rules and not any("8443/tcp" in r and "from" not in r for r in U.rules), f"the VPN rule is added: {U.rules} {e}")
cmd("vpnonly-undo")
check("ufw allow 8443/tcp comment 'panel'" in U.rules, f"a rule with a comment comes back with it: {U.rules}")
U, S = setup(["ufw allow 22/tcp", VPN])
c, j, e = cmd("vpnonly-on", NET)
check(c == 0 and j["changed"] is False and not any(x[0] == ns["SYSTEMD_RUN"] for x in S.calls) and not os.path.exists(ns["UNDO_FILE"]),
      "already VPN-only: nothing changes and no timer")

# ---- refusals change nothing
for rules, kw, why in ((BASE, {"active": False}, "firewall (ufw) is off"), (BASE, {"default": "allow"}, "default incoming is allow")):
    U, S = setup(rules, **kw)
    c, j, e = cmd("vpnonly-on", NET)
    check(c != 0 and why in e and U.rules == BASE, f"refused ({why}): {e}")
U, S = setup(BASE); S.fail_run = True
c, j, e = cmd("vpnonly-on", NET)
check(c != 0 and "automatic undo" in e and U.rules == BASE and not os.path.exists(ns["UNDO_FILE"]), f"no undo timer: nothing is changed: {e}")
U, S = setup(BASE); U.fail_delete = "from 203.0.113.0/24"
c, j, e = cmd("vpnonly-on", NET)
check(c != 0 and "put back" in e and set(BASE) <= set(U.rules) and not os.path.exists(ns["UNDO_FILE"]), f"a removal that fails puts everything back: {e} {U.rules}")
for bad in ("8.8.8.0/24", "10.77.0.0/16", "10.77.0.5/24", "fd00::/64", "nonsense"):
    U, S = setup(BASE)
    c, j, e = cmd("vpnonly-on", bad)
    check(c != 0 and U.rules == BASE, f"a bad VPN network is refused: {bad} ({e})")
(tmp / "port").write_text("22\n")
U, S = setup(BASE)
check(cmd("vpnonly-on", NET)[0] != 0 and U.rules == BASE, "a panel 'port' of 22 is refused (SSH is never closed here)")
(tmp / "port").write_text("8443\n")
check(cmd("vpnonly-off", "extra")[0] != 0 and cmd("vpnonly-undo", "x")[0] != 0, "no extra arguments")

# ---- the console way back
setup_sh = (ROOT / "packaging/files/usr/sbin/adminpanel-setup").read_text()
def help_covers_vpnonly(sh):
    """The usage text (`sed -n '2,Np'`) reaches down to the vpnonly line (6.61.0 added a line above it)."""
    import re as _re
    m = _re.search(r"sed -n '2,(\d+)p'", sh)
    lines = sh.splitlines()
    at = next((i + 1 for i, l in enumerate(lines) if l.startswith("#   sudo adminpanel-setup vpnonly")), 0)
    return bool(m and at and 2 <= at <= int(m.group(1)))
check("vpnonly)        step_vpnonly" in setup_sh and "/usr/local/sbin/adminpanel-ufw vpnonly-off" in setup_sh and help_covers_vpnonly(setup_sh),
      "sudo adminpanel-setup vpnonly off opens the port again")

print("\n".join(fails) if fails else "vpn only ok")
sys.exit(1 if fails else 0)
