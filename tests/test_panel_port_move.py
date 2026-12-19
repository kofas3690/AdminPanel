"""7.9.47: the panel moved to another port (sudo adminpanel-setup tls --port N), and the firewall's rules for it move
too: everyone, the Quick VPN's network, an address. A panel that was only for the VPN stays only for the VPN on its new
port. The firewall helper's panel-port-move, against the stand-in for ufw from test_vpn_only.py."""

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



def move(old, new):
    out, err = io.StringIO(), io.StringIO()
    sys.argv = ["adminpanel-ufw", "panel-port-move", str(old), str(new)]
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            ns["main"]()
        except SystemExit as e:
            code = e.code or 0
    return code, out.getvalue(), err.getvalue().strip()

VPN9 = "ufw allow from 10.77.0.0/24 to any port 9443 proto tcp"

# everyone: the rule moves
U, S = setup(["ufw allow 22/tcp", "ufw allow 8443/tcp", "ufw allow 80/tcp"])
c, out, e = move(8443, 9443)
check(c == 0 and U.rules == ["ufw allow 22/tcp", "ufw allow 80/tcp", "ufw allow 9443/tcp"], f"open to everyone: moved {U.rules} {out} {e}")
check("moved the firewall's rule for everyone from port 8443 to port 9443" in out, f"and it says so: {out}")

# only through the VPN: it stays only through the VPN
U, S = setup(["ufw allow 22/tcp", VPN, "ufw allow 51819/udp"])
c, out, e = move(8443, 9443)
check(c == 0 and U.rules == ["ufw allow 22/tcp", "ufw allow 51819/udp", VPN9], f"VPN only: still VPN only {U.rules}")
check(not any(r in ("ufw allow 9443/tcp", "ufw allow 9443") for r in U.rules), "and not opened to everyone")
check("for 10.77.0.0/24 from port 8443 to port 9443" in out, out)

# the VPN, an address with a comment, limit: all carried over, as they were
U, S = setup(["ufw allow 22/tcp", "ufw limit 8443/tcp", VPN, "ufw allow from 203.0.113.7 to any port 8443 proto tcp comment 'office'", "ufw allow 8443/udp"])
c, out, e = move(8443, 9443)
check(c == 0 and set(U.rules) == {"ufw allow 22/tcp", "ufw limit 9443/tcp", VPN9, "ufw allow from 203.0.113.7 to any port 9443 proto tcp comment 'office'", "ufw allow 8443/udp"},
      f"limit, the VPN and a commented address; the UDP rule is not the panel's: {U.rules}")

# a rule the new port already has is not added twice
U, S = setup(["ufw allow 22/tcp", "ufw allow 8443/tcp", "ufw allow 9443/tcp"])
c, out, e = move(8443, 9443)
check(c == 0 and U.rules.count("ufw allow 9443/tcp") == 1 and "ufw allow 8443/tcp" not in U.rules, f"no double rule: {U.rules}")

# another program still listens on the old port: its rule stays
U, S = setup(["ufw allow 22/tcp", "ufw allow 443/tcp"])
S.ss_out = "LISTEN 0 511 0.0.0.0:443 0.0.0.0:*\n"
c, out, e = move(443, 9443)
check(c == 0 and "ufw allow 443/tcp" in U.rules and "ufw allow 9443/tcp" in U.rules, f"port 443 stays open for the websites: {U.rules}")
check("another program listens there" in out, out)
ssq = next(x for x in S.calls if x[0] == ns["SS"])
check("( sport = :443 )" in ssq, f"it asked ss about the old port: {ssq}")

# nothing let anyone reach the old port: exit 3, so adminpanel-setup says how to allow it
U, S = setup(["ufw allow 22/tcp"])
c, out, e = move(8443, 9443)
check(c == 3 and U.rules == ["ufw allow 22/tcp"], "no rules: nothing added, exit 3")

# the same port again (sudo adminpanel-setup tls): says who may reach it, changes nothing
U, S = setup(["ufw allow 22/tcp", VPN9])
c, out, e = move(9443, 9443)
check(c == 0 and U.rules == ["ufw allow 22/tcp", VPN9] and "already lets 10.77.0.0/24 reach port 9443" in out, f"same port: {out}")
U, S = setup(["ufw allow 22/tcp"])
check(move(9443, 9443)[0] == 3, "same port, no rule: exit 3")

# the firewall is off: nothing to do
U, S = setup(["ufw allow 8443/tcp"], active=False)
c, out, e = move(8443, 9443)
check(c == 0 and U.rules == ["ufw allow 8443/tcp"] and "off" in out, "the firewall is off")

# a VPN-only change waiting to be kept: nothing is moved
U, S = setup(["ufw allow 22/tcp", VPN])
ns["save_undo"]({"port": 8443, "net": "10.77.0.0/24", "removed": ["ufw allow 8443/tcp"], "t": 1})
c, out, e = move(8443, 9443)
check(c == 3 and U.rules == ["ufw allow 22/tcp", VPN] and "waiting to be kept or undone" in out, f"a change is waiting: {out}")
os.unlink(ns["UNDO_FILE"])

# SSH's port is never one of them
U, S = setup(["ufw allow 22/tcp"])
c, out, e = move(22, 9443)
check(c == 2 and "not 22" in e and U.rules == ["ufw allow 22/tcp"], "port 22 is refused")
check(move(8443, 70000)[0] == 2, "a port over 65535 is refused")

# the panel cannot ask for it: only adminpanel-setup, as root
check("panel-port-move" not in sudoers, "not in sudoers")
setup_sh = (ROOT / "packaging/files/usr/sbin/adminpanel-setup").read_text()
check('"$fwh" panel-port-move "$old" "$port"' in setup_sh and 'old=$(cat "$STATE/port"' in setup_sh, "adminpanel-setup tls moves the rules when the port changes")
check('[ "$rc" != 3 ]' in setup_sh and "for the Quick VPN only:  sudo ufw allow proto tcp from $vnet to any port $port" in setup_sh,
      "and only warns when nothing lets anyone reach the new port, with the VPN's own rule to copy")

print("\n".join(fails) if fails else "panel port move ok")
sys.exit(1 if fails else 0)
