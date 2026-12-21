"""7.9.20: the SELinux page (Fedora and the RHEL family). The helper adminpanel-selinux reads the mode, what the panel
needs from SELinux, the folders containers use and their labels, and the denials of the last day or two, which it
groups and explains in plain words with the fix where one is known. The denials here are the ones a RHEL 10 server
really logged while code-server was set up with a VPN port (7.9.16)."""
import contextlib, io, json, os, sys, tempfile, types
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

SRC = (ROOT / "packaging/live/sbin/adminpanel-selinux").read_text()
g = {"__name__": "h"}
exec(compile(SRC[:SRC.rindex("\nmain()")], "h", "exec"), g)

AUSEARCH = """----
type=PROCTITLE msg=audit(1765540000.100:501): proctitle=6E6F6465
type=SYSCALL msg=audit(1765540000.100:501): arch=c000003e syscall=83 success=no exit=-13 comm="node" exe="/usr/bin/node"
type=AVC msg=audit(1765540000.100:501): avc:  denied  { write } for  pid=4101 comm="node" name="config" dev="nvme0n1p4" ino=262 scontext=system_u:system_r:container_t:s0:c12,c99 tcontext=unconfined_u:object_r:var_t:s0 tclass=dir permissive=0
----
type=AVC msg=audit(1765540100.200:502): avc:  denied  { write } for  pid=4102 comm="node" name="config" dev="nvme0n1p4" ino=262 scontext=system_u:system_r:container_t:s0:c12,c99 tcontext=unconfined_u:object_r:var_t:s0 tclass=dir permissive=0
----
type=AVC msg=audit(1765541000.300:610): avc:  denied  { name_bind } for  pid=5001 comm="systemd-socket-" src=8444 scontext=system_u:system_r:systemd_socket_proxyd_t:s0 tcontext=system_u:object_r:unreserved_port_t:s0 tclass=tcp_socket permissive=0
----
type=AVC msg=audit(1765542000.400:700): avc:  denied  { name_connect } for  pid=6001 comm="systemd-socket-" dest=8444 scontext=system_u:system_r:init_t:s0 tcontext=system_u:object_r:unreserved_port_t:s0 tclass=tcp_socket permissive=0
----
type=AVC msg=audit(1765543000.500:800): avc:  denied  { read } for  pid=7001 comm="nginx" name="index.html" dev="nvme0n1p4" ino=99 scontext=system_u:system_r:httpd_t:s0 tcontext=unconfined_u:object_r:user_home_t:s0 tclass=file permissive=0
type=PATH msg=audit(1765543000.500:800): item=0 name="/home/kofi/site/index.html" inode=99 dev=103:04 mode=0100644
"""
AUDIT2WHY = """type=AVC msg=audit(1765543000.000:1): avc:  denied  { read } ...

\tWas caused by:
\tThe boolean httpd_read_user_content was set incorrectly.
\tDescription:
\tAllow httpd to read user content

\tAllow access by executing:
\t# setsebool -P httpd_read_user_content 1
"""
calls = []
bools = {"httpd_can_network_connect": True, "systemd_socket_proxyd_bind_any": False, "systemd_socket_proxyd_connect_any": False}
def R(rc=0, out="", err=""):
    return types.SimpleNamespace(returncode=rc, stdout=out, stderr=err)
def fake_run(*a, timeout=60, stdin=None):
    calls.append(a)
    if a[0] == "ausearch":
        return R(0, AUSEARCH)
    if a[0] == "getsebool":
        return R(0, f"{a[1]} --> {'on' if bools[a[1]] else 'off'}") if a[1] in bools else R(1, "", "Error getting active value")
    if a[:3] == ("semanage", "port", "-l"):
        return R(0, "http_port_t                    tcp      80, 81, 443, 488, 8008, 8009, 8443, 9000\nssh_port_t  tcp  22\n")
    if a[0] == "audit2why":
        return R(0, AUDIT2WHY if "httpd_t" in stdin and "user_home_t" in stdin else "\tWas caused by:\n\t\tMissing type enforcement (TE) allow rule.\n")
    if a[0] in ("setsebool", "semanage", "restorecon", "setenforce"):
        return R(0)
    return R(0, "")
g["run"] = fake_run
g["have"] = lambda p: True
g["mode_now"] = lambda: "enforcing"
g["config"] = lambda: {"boot_mode": "enforcing", "policy": "targeted"}
tmp = Path(tempfile.mkdtemp())
site = tmp / "adminpanel.conf"
site.write_text("server {\n    listen 8443 ssl;\n    listen [::]:8443 ssl;\n}\n")
g["NGINX_SITE"] = str(site)
g["WG_DIR"] = str(tmp / "nowg")
g["VPNPORT_GLOB_DIR"] = str(tmp)
(tmp / "adminpanel-vpnport-8444.socket").write_text("")
apps = tmp / "srv" / "apps" / "code-server"
apps.mkdir(parents=True)
home = Path("/home/kofi")
labels = {str(apps): "var_t"}
g["label_type"] = lambda p: labels.get(p, "container_file_t")
g["engines"] = lambda: [["/usr/bin/podman"]]
INSPECT = [{"Name": "/code-server", "Mounts": [{"Type": "bind", "Source": str(apps)}, {"Type": "volume", "Source": "/var/lib/containers/storage/volumes/x/_data"}]},
           {"Name": "/web", "Mounts": [{"Type": "bind", "Source": str(apps)}]}]
_r = g["run"]
def run2(*a, timeout=60, stdin=None):
    if a[1:3] == ("ps", "-aq"):
        return R(0, "a" * 64 + "\n" + "b" * 64 + "\n")
    if a[1:2] == ("inspect",):
        return R(0, json.dumps(INSPECT))
    return _r(*a, timeout=timeout, stdin=stdin)
g["run"] = run2

def call(fn, *a):
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            fn(*a)
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()

code, out, err = call(g["cmd_status"])
d = json.loads(out)
check(code == 0 and d["present"] and d["mode"] == "enforcing" and d["policy"] == "targeted", "the mode")
needs = {n["id"]: n for n in d["needs"]}
check(needs["httpd"]["ok"] is True and needs["httpd"]["fix"] is None, "the web server may reach the panel: nothing to fix")
check(needs["proxyd"]["ok"] is False and needs["proxyd"]["needed"] is True and needs["proxyd"]["fix"], "the VPN forwarder's switches are off, and a VPN port exists: a fix")
check(needs["webport"]["ok"] is True and "8443" in needs["webport"]["title"], "the panel's port is read from its nginx site, and is a web port")
check("wg" not in needs, "no Quick VPN folder: not listed")
f = d["folders"]
check(len(f) == 1 and f[0]["path"] == str(apps) and f[0]["type"] == "var_t" and f[0]["ok"] is False and f[0]["can_fix"] is True
      and f[0]["containers"] == ["code-server", "web"], f"a folder two containers use, without the container label: {f}")
den = d["denials"]
check(d["source"] == "the audit log" and len(den) == 4, f"four kinds of refusal from the audit log: {len(den)}")
c = next(x for x in den if x["domain"] == "container_t")
check(c["count"] == 2 and c["first"] == 1765540000 and c["last"] == 1765540100 and "A container (node) was refused write on 'config', which is labelled var_t" in c["words"]
      and c["fix"] == {"kind": "folders"}, "the container refused its folder: counted twice, explained, pointing at the folders")
p = next(x for x in den if x["domain"] == "systemd_socket_proxyd_t")
check("port 8444" in p["words"] and p["fix"] == {"kind": "need", "id": "proxyd"}, "the forwarder refused its port: the panel's own fix")
i = next(x for x in den if x["domain"] == "init_t")
check("runs as init_t" in i["words"] and "7.9.16" in i["words"] and "no switch" not in i["words"], "the forwarder outside its domain: explained (the NNP case), without SELinux's own advice")
h = next(x for x in den if x["domain"] == "httpd_t")
check(h["path"] == "/home/kofi/site/index.html" and h["fix"] == {"kind": "switch", "names": ["httpd_read_user_content"]}
      and "SELinux's own advice: turn on httpd_read_user_content" in h["words"], "anything else: SELinux's own advice (audit2why), and the full path")
check([x["domain"] for x in den] == ["httpd_t", "init_t", "systemd_socket_proxyd_t", "container_t"], "newest first")
check(all(len(x["raw"]) <= 600 for x in den) and "avc:  denied" in den[0]["raw"], "the log line is kept for the curious")

# no SELinux
g["mode_now"] = lambda: "disabled"
g["CONFIG"] = str(tmp / "no-config")
code, out, err = call(g["cmd_status"])
d = json.loads(out)
check(d["present"] is False and d["denials"] == [], "Debian and Ubuntu: no SELinux, nothing read")
g["mode_now"] = lambda: "enforcing"

# changes
calls.clear()
code, out, err = call(g["cmd_fix"], "proxyd")
check(code == 0 and ("setsebool", "-P", "systemd_socket_proxyd_bind_any=1", "systemd_socket_proxyd_connect_any=1") in calls, "fix proxyd: both switches, kept (-P), with the = syntax")
calls.clear()
site.write_text("server { listen 9443 ssl; }\n")
code, out, err = call(g["cmd_fix"], "webport")
check(code == 0 and ("semanage", "port", "-a", "-t", "http_port_t", "-p", "tcp", "9443") in calls, "fix webport: the panel's port becomes a web port")
code, out, err = call(g["cmd_fix"], "rm -rf")
check(code == 3, "an unknown item is refused")
calls.clear()
code, out, err = call(g["cmd_switch"], "httpd_read_user_content", "on")
check(code == 3 and "no SELinux switch" in err, "a switch SELinux does not have is refused")
bools["httpd_read_user_content"] = False
code, out, err = call(g["cmd_switch"], "httpd_read_user_content", "on")
check(code == 0 and ("setsebool", "-P", "httpd_read_user_content=1") in calls, "a switch, kept")
code, out, err = call(g["cmd_switch"], "x; reboot", "on")
check(code == 3, "a switch name is letters, digits and _")
calls.clear()
code, out, err = call(g["cmd_relabel"], str(apps))
spec = [x for x in calls if x[:2] == ("semanage", "fcontext")]
check(code == 0 and spec and spec[0][-1].endswith("(/.*)?") and spec[0][4] == "container_file_t" and ("restorecon", "-R", str(apps)) in calls,
      "relabel: the folder and everything in it, kept (semanage fcontext), then applied (restorecon)")
for bad, why in (("/etc", "system folder"), ("/home/kofi", "home folder"), ("/srv/other", "a container uses"), ("/srv/apps/../../etc", "full path")):
    code, out, err = call(g["cmd_relabel"], bad)
    check(code == 3 and why in err, f"relabel refused: {bad}")
code, out, err = call(g["cmd_mode"], "disabled")
check(code == 3, "never turned off")
calls.clear()
code, out, err = call(g["cmd_mode"], "permissive")
check(code == 0 and ("setenforce", "0") in calls, "permissive until reboot (setenforce, not the config file)")
check("/etc/selinux/config" not in [x for c in calls for x in c] and "SELINUX=" not in SRC.split("def cmd_mode")[1], "the mode at boot is never written")

# the panel
sp = (ROOT / "selinuxpage.py").read_text()
check('APIRouter(prefix="/api/selinux")' in sp and 'Literal["httpd", "proxyd", "webport", "wg"]' in sp and 'Literal["enforcing", "permissive"]' in sp, "the routes accept only known values")
check('"/api/selinux"' in (ROOT / "roles.py").read_text(), "changes are for administrators")
app = (ROOT / "app.py").read_text()
check("from selinuxpage import router as selinux_router" in app and "app.include_router(selinux_router)" in app, "the router is included")
b = (ROOT / "packaging/build.sh").read_text()
import re
check("selinuxpage" in re.search(r"MODULES=\(([^)]*)\)", b).group(1).split() and "selinux" in re.search(r"HELPERS=\(([^)]*)\)", b).group(1).split(), "packaged")
su = (ROOT / "packaging/files/usr/share/adminpanel/sudoers/adminpanel-selinux").read_text()
check("adminpanel-selinux status," in su and "adminpanel-selinux relabel *" in su and "ALL=(root) NOPASSWD:" in su, "the sudo rule")
sc = (ROOT / "packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
import re as _re
_lists = _re.findall(r"^\s*for [nh] in ([^;]+); do", sc, _re.M)
check(any("adminpanel-selinux" in l.split() for l in _lists) and any("selinux" in l.split() for l in _lists) and 'smoke "SELinux helper"' in sc, "the self-check knows the helper")
for f in ("packaging/debian/postrm", "packaging/rpm/postun.sh"):
    check("adminpanel-selinux " in (ROOT / f).read_text(), f"{f}: its sudo rule goes on removal")
html = (ROOT / "static/selinux.html").read_text()
check('<script src="/page/selinux.js">' in html and "data-selinux" in (ROOT / "static/firewall.html").read_text(), "the page, a tab beside Firewall")
check('AP_PKG.family === "fedora"' in (ROOT / "static/theme.js").read_text(), "the tab shows on Fedora and the RHEL family only")
rec = re.search(r'^RECOMMENDS="([^"]*)"', (ROOT / "packaging/rpm/build-rpm.sh").read_text(), re.M)[1]
check(", audit," in rec and "policycoreutils-python-utils" in rec, "the .rpm recommends audit (ausearch) and policycoreutils-python-utils (semanage, audit2why)")
check("sudo dnf install audit policycoreutils-python-utils" in sc, "the self-check says when they are missing")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
