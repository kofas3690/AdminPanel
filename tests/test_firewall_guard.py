"""7.9.72: the firewall never locks anyone out. Turning it on first allows SSH (every port sshd listens on) and this
panel's own port when no rule lets them in; the last rule that lets the panel in cannot be removed while the firewall is
on; and when the firewall was turned on elsewhere without the panel's port, the login message and the self-check say
so, with the command that fixes it. Seen on a test server: ufw on with only 9090 allowed, and the browser timed out."""
import contextlib, io, os, subprocess, sys, tempfile, types
from pathlib import Path
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

src = Path("packaging/live/sbin/adminpanel-ufw").read_text()
ns = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-ufw", "exec"), ns)
tmp = Path(tempfile.mkdtemp())
(tmp / "port").write_text("8443\n"); ns["PORT_FILE"] = str(tmp / "port")
ns["FEDORA"] = False

class UFW:
    def __init__(self, rules, active=False, fail_allow=False):
        self.rules, self.active, self.fail_allow, self.calls = list(rules), active, fail_allow, []
    def __call__(self, *a):
        self.calls.append(list(a))
        done = lambda out="", rc=0: subprocess.CompletedProcess(a, rc, out, "" if rc == 0 else "ERROR\n")
        if a[0] == "status":
            return done(f"Status: {'active' if self.active else 'inactive'}\n")
        if a[:2] == ("show", "added"):
            return done("Added user rules (see 'ufw status' for running firewall):\n" + "".join(r + "\n" for r in self.rules))
        if a[0] == "allow":
            if self.fail_allow:
                return done(rc=1)
            self.rules.append("ufw allow " + " ".join(a[1:]))
            return done("Rule added\n")
        if a == ("--force", "enable"):
            self.active = True
            return done("Firewall is active and enabled on system startup\n")
        if a[0] == "delete":
            return done("Rule deleted\n")
        return done(rc=1)

SSHD = {"v": "LISTEN 0 128 0.0.0.0:22 0.0.0.0:* users:((\"sshd\",pid=900,fd=3))\nLISTEN 0 128 [::]:22 [::]:* users:((\"sshd\",pid=900,fd=4))\n"}
real_run = ns["run"]
ns["run"] = lambda *a: subprocess.CompletedProcess(a, 0, SSHD["v"], "") if a[0] == ns["SS"] else real_run(*a)

def helper(fw, *args):
    ns["ufw"] = fw
    sys.argv = ["adminpanel-ufw", *args]
    out, err = io.StringIO(), io.StringIO()
    rc = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            ns["main"]()
        except SystemExit as e:
            rc = e.code or 0
    return rc, out.getvalue(), err.getvalue()

# the test server's case: only 9090 allowed
fw = UFW(["ufw allow 9090"])
rc, out, err = helper(fw, "enable")
check(rc == 0 and fw.active and "added: 22/tcp (SSH)" in out and "added: 8443/tcp (this panel)" in out, f"SSH and the panel's port are allowed first, then it is on: {out!r} {err!r}")
order = [c[0] for c in fw.calls if c[0] in ("allow", "--force")]
check(order == ["allow", "allow", "--force"], f"both rules come before the firewall goes on: {order}")
check("ufw allow 9090" in fw.rules, "the rules already there stay")

fw = UFW(["ufw allow 22/tcp", "ufw allow proto tcp from 10.77.0.0/24 to any port 8443 comment 'adminpanel vpn-only'"])
rc, out, err = helper(fw, "enable")
check(rc == 0 and "added:" not in out and not any(c[0] == "allow" for c in fw.calls),
      "SSH allowed, and the panel's port allowed from the VPN only (Only through the VPN): nothing is added, nothing opened wider")
fw = UFW(["ufw limit 22/tcp", "ufw allow 8443/tcp"])
rc, out, err = helper(fw, "enable")
check(rc == 0 and "added:" not in out, "a limit rule for SSH counts as allowing it")

SSHD["v"] = "LISTEN 0 128 0.0.0.0:2222 0.0.0.0:* users:((\"sshd\",pid=900,fd=3))\n"
fw = UFW(["ufw allow 8443/tcp", "ufw allow 22/tcp"])
rc, out, err = helper(fw, "enable")
check("added: 2222/tcp (SSH)" in out and "22/tcp (SSH)" not in out.replace("2222/tcp", ""), f"sshd on another port: that port is allowed: {out!r}")
SSHD["v"] = ""
fw = UFW(["ufw allow 8443/tcp"])
rc, out, err = helper(fw, "enable")
check("added: 22/tcp (SSH)" in out, "sshd not found: 22 is allowed, to be safe")
fw = UFW(["ufw allow 8443/tcp"], fail_allow=True)
rc, out, err = helper(fw, "enable")
check(rc == 2 and "could not be allowed first" in err and not fw.active and ["--force", "enable"] not in fw.calls, "a rule that cannot be added: the firewall is not turned on")
fw = UFW(["ufw allow 8443/udp", "ufw allow 22/tcp"])
rc, out, err = helper(fw, "enable")
check("added: 8443/tcp (this panel)" in out, "a UDP rule for the port does not count")
SSHD["v"] = "LISTEN 0 128 0.0.0.0:22 0.0.0.0:* users:((\"sshd\",pid=900,fd=3))\n"

# the last rule that lets the panel in
fw = UFW(["ufw allow 22/tcp", "ufw allow 8443/tcp"], active=True)
rc, out, err = helper(fw, "delete", "8443", "tcp")
check(rc == 2 and "lock you out of the panel" in err and not any(c[0] == "delete" for c in fw.calls), f"refused while the firewall is on: {err!r}")
fw = UFW(["ufw allow 22/tcp", "ufw allow 8443/tcp"], active=False)
rc, out, err = helper(fw, "delete", "8443", "tcp")
check(rc == 0 and any(c[0] == "delete" for c in fw.calls), "allowed while it is off (turning it on adds it back)")
fw = UFW(["ufw allow 22/tcp", "ufw allow 8443/tcp", "ufw allow proto tcp from 192.0.2.0/24 to any port 8443"], active=True)
rc, out, err = helper(fw, "delete", "8443", "tcp")
check(rc == 0, "allowed when another rule still lets the panel in")
fw = UFW(["ufw allow 22/tcp", "ufw allow 9000/tcp"], active=True)
rc, out, err = helper(fw, "delete", "9000", "tcp")
check(rc == 0, "other ports are deleted as before")

# the route says what was added
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
auth.save_users({"boss": {"hash": PasswordHasher().hash("Boss!pass123"), "totp": "x"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import firewall
from app import app
firewall.run = lambda *a: subprocess.CompletedProcess(a, 0, "added: 22/tcp (SSH)\nadded: 8443/tcp (this panel)\nFirewall is active\n", "")
c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert c.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
j = c.post("/api/firewall/enable").json()
check(j == {"ok": True, "added": ["22/tcp (SSH)", "8443/tcp (this panel)"]}, f"the page is told what was allowed first: {j}")
check("these were allowed first" in Path("static/page/firewall.js").read_text(), "and says it")

# the login message, with a stand-in ufw
motd = Path("packaging/files/etc/update-motd.d/90-adminpanel").read_text()
bin_ = Path(tempfile.mkdtemp())
state = Path(tempfile.mkdtemp())
(state / "port").write_text("8443\n")
(bin_ / "adminpanel-setup").write_text("#!/bin/sh\n"); (bin_ / "adminpanel-setup").chmod(0o755)
script = motd.replace("/usr/sbin/adminpanel-setup", str(bin_ / "adminpanel-setup")).replace("/var/lib/adminpanel/port", str(state / "port"))
(bin_ / "motd").write_text(script); (bin_ / "motd").chmod(0o755)
def motd_with(status):
    (bin_ / "ufw").write_text("#!/bin/sh\ncat <<'X'\n" + status + "X\n"); (bin_ / "ufw").chmod(0o755)
    return subprocess.run(["sh", str(bin_ / "motd")], capture_output=True, text=True, env={"PATH": f"{bin_}:/usr/bin:/bin"}).stdout
o = motd_with("Status: active\n\nTo                         Action      From\n--                         ------      ----\n9090                       ALLOW       Anywhere\n")
check("WARNING: the firewall (ufw) is on and does not allow port 8443" in o and "sudo ufw allow 8443/tcp" in o, f"the login message warns, with the fix: {o!r}")
o = motd_with("Status: active\n\nTo                         Action      From\n--                         ------      ----\n8443/tcp                   ALLOW       Anywhere\n")
check("WARNING" not in o and "AdminPanel Web console" in o, "allowed: no warning")
o = motd_with("Status: active\n\nTo                         Action      From\n--                         ------      ----\n8443/tcp                   ALLOW       10.77.0.0/24\n")
check("WARNING" not in o, "allowed from the VPN only: no warning (that was chosen)")
o = motd_with("Status: inactive\n")
check("WARNING" not in o, "firewall off: no warning")
sc = Path("packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
check('the firewall (ufw) is on and blocks port $port from other machines' in sc and "sudo ufw allow $port/tcp" in sc, "the self-check says it too")
if fails:
    raise SystemExit(f"{len(fails)} failed")
print("ALL OK")
