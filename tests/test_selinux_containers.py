"""7.9.16, from the first container with a folder and a VPN port on RHEL 10:
- SELinux refused the container its folder ("denied { write } ... container_t ... var_t"): with SELinux enforcing, folder
  mounts are now relabelled for containers (Podman relabel=shared, Docker -v ...:z), never a home folder itself.
- SELinux refused the VPN port's forwarder its port ("denied { name_bind } ... systemd_socket_proxyd_t"): the helper turns
  on systemd_socket_proxyd_bind_any and _connect_any, writes its unit files readable, and shows systemd's own reason.
- The forwarder then stayed in init_t and was refused its connection ("denied { name_connect } ... init_t"): DynamicUser
  and the other sandbox options set "no new privileges", which blocks the move into systemd_socket_proxyd_t. Under SELinux
  it now runs as its own account (adminpanel-vpnfwd) without them, and the package rewrites existing units on update."""
import json, os, subprocess, sys
from pathlib import Path
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)
SRC = Path("packaging/live/sbin/adminpanel-docker").read_text()
ns = {}
exec(SRC[SRC.index("def relabel_ok(src):"):SRC.index("\n\n\ndef bad(msg)")], ns)
ro = ns["relabel_ok"]
for p, want in (("/srv/apps/code-server/config", True), ("/srv/apps", True), ("/home/kali/app", True), ("/data/media", True),
                ("/home/kali", False), ("/srv", False), ("/data", False)):
    check(ro(p) == want, f"relabel {p}: {want}")

def build(engine, enforcing, vols):
    src = SRC.replace('DOCKER, ENGINE = _engine()', f'DOCKER, ENGINE = "/usr/bin/{engine}", "{engine}"', 1)
    src = src.replace('def selinux_enforcing():\n    try:', f'def selinux_enforcing():\n    return {enforcing}\n    try:', 1)
    code = src.split("\ndef main")[0] if "\ndef main" in src else src.split('\nif __name__ == "__main__":')[0]
    g = {"__name__": "x"}
    exec(compile(code.replace("os.path.lexists(src)", "True"), "h", "exec"), g)
    return g["build_run"]({"image": "localhost/testbox:1", "name": "c1", "volumes": vols, "by": "boss"})
v = [{"source": "/srv/apps/code-server/config", "target": "/config"}, {"source": "data", "target": "/data"},
     {"source": "/home/kali", "target": "/k", "read_only": True}]
a = build("podman", True, v)
s = " ".join(a)
check("type=bind,source=/srv/apps/code-server/config,target=/config,relabel=shared" in s, "Podman + SELinux: the folder is relabelled (relabel=shared)")
check("type=volume,source=data,target=/data" in s and "relabel" not in s.split("type=volume")[1].split(" ")[0], "a named volume is left as it is")
check("type=bind,source=/home/kali,target=/k,readonly" in s and "source=/home/kali,target=/k,readonly,relabel" not in s, "a home folder itself is never relabelled")
a = build("docker", True, v[:1] + [{"source": "/srv/apps/ro", "target": "/ro", "read_only": True}])
check("/srv/apps/code-server/config:/config:z" in a and "/srv/apps/ro:/ro:ro,z" in a and a[a.index("/srv/apps/code-server/config:/config:z") - 1] == "-v",
      "Docker + SELinux: -v ...:z (its --mount cannot relabel)")
a = build("podman", False, v[:1])
check("type=bind,source=/srv/apps/code-server/config,target=/config" in a and "relabel" not in " ".join(a), "without SELinux: no relabelling")
for bad in ("/var/lib/containers/storage", "/home/adminpanel"):
    try:
        build("podman", True, [{"source": bad, "target": "/x"}]); ok = False
    except SystemExit:
        ok = True
    check(ok, f"refused: {bad}")

# the VPN port helper
V = Path("packaging/live/sbin/adminpanel-vpnports").read_text()
ns2 = {"calls": []}
exec(V[V.index("def selinux_enforcing():"):V.index("def cmd_add(port, by):")], ns2)
ns2["selinux_enforcing"] = lambda: True
class R:
    def __init__(self, out): self.returncode, self.stdout = 0, out
state = {"systemd_socket_proxyd_bind_any": "off", "systemd_socket_proxyd_connect_any": "on"}
def fake_run(*a, timeout=30):
    ns2["calls"].append(a)
    return R(f"{a[1]} --> {state.get(a[1], 'off')}") if a[0] == "getsebool" else R("")
ns2["run"] = fake_run
ns2["selinux_proxyd"]()
sets = [c for c in ns2["calls"] if c[0] == "setsebool"]
check(sets == [("setsebool", "-P", "systemd_socket_proxyd_bind_any", "1")], f"only the boolean that is off is turned on, kept after a reboot: {sets}")
ns2["calls"].clear(); ns2["selinux_enforcing"] = lambda: False; ns2["selinux_proxyd"]()
check(ns2["calls"] == [], "without SELinux: nothing")
check("os.chmod(f, 0o644)" in V and "selinux_proxyd()\n    run(\"systemctl\", \"daemon-reload\")" in V, "unit files readable; booleans before the unit starts")
check('"journalctl", "-u", f"{PREFIX}{port}.socket"' in V and "sudo ausearch -m avc -ts recent" in V, "a failure shows systemd's own reason")
req = [l for l in Path("packaging/rpm/build-rpm.sh").read_text().splitlines() if l.startswith("REQUIRES=")][0]
check("policycoreutils" in req and "policycoreutils-python-utils" in Path("packaging/rpm/build-rpm.sh").read_text(), "the .rpm needs policycoreutils (getsebool, setsebool) and recommends semanage")

# the forwarder's unit, with and without SELinux, and the rewrite on update
import tempfile
g = {"__name__": "vp"}
exec(compile(V[:V.rindex("\nmain()")], "vp", "exec"), g)
calls = []
def fr(*a, timeout=30):
    calls.append(a)
    return R("x --> on") if a[0] == "getsebool" else R("")
g["run"] = fr
g["PROXYD"] = "/usr/lib/systemd/systemd-socket-proxyd"
g["ensure_user"] = lambda: "adminpanel-vpnfwd"
g["selinux_enforcing"] = lambda: False
plain = g["service_text"](8444)
check("DynamicUser=yes" in plain and "NoNewPrivileges=yes" in plain and "RestrictAddressFamilies=" in plain, "without SELinux: the unit is as before (DynamicUser and the full sandbox)")
g["selinux_enforcing"] = lambda: True
se = g["service_text"](8444)
for bad in ("DynamicUser", "NoNewPrivileges", "PrivateDevices", "RestrictAddressFamilies"):
    check(f"\n{bad}=" not in se, f"SELinux: no {bad} (it sets no-new-privileges)")
check("User=adminpanel-vpnfwd\nGroup=adminpanel-vpnfwd\n" in se and "ProtectSystem=strict" in se and "ProtectHome=yes" in se and "PrivateTmp=yes" in se,
      "SELinux: its own account, and the file-system sandbox kept")
g["ensure_user"] = lambda: ""
check("User=nobody\n" in g["service_text"](8444), "if the account cannot be made: nobody")
g["ensure_user"] = lambda: "adminpanel-vpnfwd"

d = tempfile.mkdtemp(); g["UNIT_DIR"] = d
g["selinux_enforcing"] = lambda: False
for port in (8444, 9000):
    Path(d, f"adminpanel-vpnport-{port}.socket").write_text("# Installed by the adminpanel package\n")
    Path(d, f"adminpanel-vpnport-{port}.service").write_text(plain.replace("8444", str(port)))
    os.chmod(Path(d, f"adminpanel-vpnport-{port}.service"), 0o600)
os.makedirs(Path(d, "adminpanel-vpnport-8444.service.d"))
Path(d, "adminpanel-vpnport-8444.service.d/selinux.conf").write_text("[Service]\nDynamicUser=no\nUser=nobody\nRestrictAddressFamilies=\nPrivateDevices=no\n")
Path(d, "adminpanel-vpnport-other.service").write_text("mine\n")
import io, contextlib
g["selinux_enforcing"] = lambda: True
calls.clear(); out = io.StringIO()
with contextlib.redirect_stdout(out):
    g["cmd_upgrade"]()
res = json.loads(out.getvalue())
check(res["changed"] == [8444, 9000], f"update under SELinux: both ports rewritten: {res}")
t = Path(d, "adminpanel-vpnport-9000.service").read_text()
check("User=adminpanel-vpnfwd" in t and "\nDynamicUser=" not in t and "127.0.0.1:9000" in t, "the rewritten unit keeps its own port")
check(not Path(d, "adminpanel-vpnport-8444.service.d").exists(), "the hand-made drop-in it replaces is removed")
check(oct(os.stat(Path(d, "adminpanel-vpnport-9000.service")).st_mode & 0o777) == "0o644", "unit files made readable (0644)")
check(("systemctl", "daemon-reload") in calls and ("systemctl", "try-restart", "adminpanel-vpnport-8444.service") in calls,
      "then systemd reloads, and a running forwarder restarts with the new unit")
check(Path(d, "adminpanel-vpnport-other.service").read_text() == "mine\n", "files the panel did not make are left alone")
calls.clear(); out = io.StringIO()
with contextlib.redirect_stdout(out):
    g["cmd_upgrade"]()
check(json.loads(out.getvalue())["changed"] == [] and ("systemctl", "daemon-reload") not in calls, "a second run changes nothing")
Path(d, "adminpanel-vpnport-8444.service.d").mkdir()
Path(d, "adminpanel-vpnport-8444.service.d/selinux.conf").write_text("[Service]\nDynamicUser=no\nUser=nobody\nExecStartPre=/bin/true\n")
with contextlib.redirect_stdout(io.StringIO()):
    g["cmd_upgrade"]()
check(Path(d, "adminpanel-vpnport-8444.service.d/selinux.conf").exists(), "a drop-in with other settings is kept")

# ensure_user
made = []
class PW:
    def getpwnam(self, n):
        if n in made: return object()
        raise KeyError(n)
g["pwd"] = PW()
def fr2(*a, timeout=30):
    calls.append(a)
    if a[0] == "useradd": made.append(a[-1])
    return R("")
g["run"] = fr2; calls.clear()
exec(compile(V[V.index("def ensure_user():"):V.index("def service_text(port):")], "eu", "exec"), g)
check(g["ensure_user"]() == "adminpanel-vpnfwd" and calls and calls[0][0] == "useradd" and "--system" in calls[0] and "--no-create-home" in calls[0],
      "the account is a system account without a home")
calls.clear()
check(g["ensure_user"]() == "adminpanel-vpnfwd" and calls == [], "made once")

for f in ("packaging/debian/postinst", "packaging/rpm/post.sh"):
    t = Path(f).read_text()
    check("/usr/local/sbin/adminpanel-vpnports upgrade" in t and t.index("adminpanel-vpnports upgrade") < t.index("# 5. services"), f"{f}: rewrites the VPN port units on update")
for f in ("packaging/debian/postrm", "packaging/rpm/postun.sh"):
    check("userdel adminpanel-vpnfwd" in Path(f).read_text(), f"{f}: the account goes on removal")
sc = Path("packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
sel = sc[sc.index('lets the web server reach the panel"'):sc.index("firewall-cmd --state")]
check("setsebool -P systemd_socket_proxyd_bind_any=1 systemd_socket_proxyd_connect_any=1" in sel and "adminpanel-vpnport-*.socket" in sel, "the self-check, in its SELinux part, checks the two booleans when VPN ports exist")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
