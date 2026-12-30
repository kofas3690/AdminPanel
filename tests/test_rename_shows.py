"""7.9.121: a rename of the server shows at once. The panel's unit must not have ProtectHostname=yes: it gives the service (and
the sudo helpers it starts) a copy of the name taken at start. And the rename helper takes the old name from /etc/hostname,
so two renames in a row keep /etc/hosts right even from a panel that still has such a copy (shown here with a real private
UTS namespace where the machine allows one). /api/system and /api/clock read the name on every request."""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

unit = [ln.strip() for ln in open("packaging/files/usr/lib/systemd/system/adminpanel.service")]
check(not any(ln.startswith("ProtectHostname=") for ln in unit), "the unit has no ProtectHostname")
check("RestrictNamespaces=yes" in unit and "ProtectClock=yes" in unit, "the rest of the hardening stays")
sc = open("packaging/files/usr/sbin/adminpanel-selfcheck").read()
check("/proc/1/ns/uts" in sc and "ProtectHostname=yes" in sc, "the self-check looks for a panel with its own copy")

d = tempfile.mkdtemp()
src = open("packaging/live/sbin/adminpanel-time").read()
fake = f"{d}/hostnamectl"
open(fake, "w").write(f'#!/bin/sh\n[ "$1" = set-hostname ] && echo "$2" > {d}/hostname\n')
os.chmod(fake, 0o755)
for a, b in (('HOSTNAMECTL = "/usr/bin/hostnamectl"', f'HOSTNAMECTL = "{fake}"'), ('HOSTS = "/etc/hosts"', f'HOSTS = "{d}/hosts"'),
             ('HOSTNAME_FILE = "/etc/hostname"', f'HOSTNAME_FILE = "{d}/hostname"')):
    check(src.count(a) == 1, f"the helper has {a.split(' =')[0]}")
    src = src.replace(a, b)
helper = f"{d}/adminpanel-time"
open(helper, "w").write(src)
def rename(name, *pre):
    return subprocess.run([*pre, sys.executable, helper, "hostname", name], capture_output=True, text=True)
def reset():
    open(f"{d}/hostname", "w").write("# set at install\nfedora-pve\n")
    open(f"{d}/hosts", "w").write("127.0.0.1 localhost\n127.0.1.1 fedora-pve.lan fedora-pve\n10.0.0.9 fedora-pve-old\n")
hosts = lambda: open(f"{d}/hosts").read()

reset()
for n in ("testserver1", "web-01", "fedora-pve"):
    r = rename(n)
    check(r.returncode == 0 and json.loads(r.stdout)["hosts_updated"], f"renamed to {n}, /etc/hosts too: {r.stdout.strip()} {r.stderr.strip()}")
    check(f"127.0.1.1 fedora-pve.lan {n}\n" in hosts() and "10.0.0.9 fedora-pve-old\n" in hosts(), "only this server's own name is changed")
check(rename("Bad_Name").returncode != 0 and open(f"{d}/hostname").read().strip() == "fedora-pve", "a name that is not one: refused")

ns = ["unshare", "-u", "sh", "-c", 'hostname stale-name && exec "$@"', "sh"]
try:
    can = subprocess.run([*ns, "true"], capture_output=True).returncode == 0
except OSError:
    can = False
if can:
    reset()
    r1, r2 = rename("first", *ns), rename("second", *ns)
    check(r1.returncode == r2.returncode == 0 and "127.0.1.1 fedora-pve.lan second\n" in hosts(), "two renames from a stale copy of the name: /etc/hosts right")
else:
    print("skip a private UTS namespace is not allowed here")

import socket, system, clock, inspect
check("socket.gethostname()" in inspect.getsource(system.system) and "socket.gethostname()" in inspect.getsource(clock), "the pages ask for the name each time")
real, socket.gethostname = socket.gethostname, lambda: "brand-new"
try:
    check(system.system("boss")["hostname"] == "brand-new", "/api/system gives the name as it is now")
finally:
    socket.gethostname = real
print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
