"""Fedora and the RHEL family, step 1 (7.2.0): which family a system is, from /etc/os-release, in Python and in the two
shell scripts alike; the pages hidden there and the version that brings each; setup's paths and commands on each family
(Debian's exactly as before); the self-check's package names; the .rpm's install scripts beside the .deb's; and the .rpm
itself, built from the same files with Fedora's names (when rpmbuild is here)."""
import json, os, re, shutil, subprocess, sys, tempfile
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
import osfamily
REL = {
    "ubuntu": 'NAME="Ubuntu"\nID=ubuntu\nID_LIKE=debian\nPRETTY_NAME="Ubuntu 26.04 LTS"\n',
    "debian": 'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nID=debian\n',
    "fedora": 'NAME="Fedora Linux"\nID=fedora\nVERSION_ID=44\nPRETTY_NAME="Fedora Linux 44 (Server Edition)"\n',
    "alma": 'NAME="AlmaLinux"\nID="almalinux"\nID_LIKE="rhel centos fedora"\nVERSION_ID="10.1"\n',
    "rocky": 'NAME="Rocky Linux"\nID="rocky"\nID_LIKE="rhel centos fedora"\n',
    "stream": 'NAME="CentOS Stream"\nID="centos"\nID_LIKE="rhel fedora"\n',
    "mint": 'NAME="Linux Mint"\nID=linuxmint\nID_LIKE="ubuntu debian"\n',
    "arch": 'NAME="Arch Linux"\nID=arch\n',
    "empty": "",
}
WANT = {"ubuntu": "debian", "debian": "debian", "fedora": "fedora", "alma": "fedora", "rocky": "fedora", "stream": "fedora",
        "mint": "debian", "arch": "other", "empty": "other"}
paths = {}
for k, text in REL.items():
    p = os.path.join(d, "os-release-" + k); open(p, "w").write(text); paths[k] = p
    check(osfamily.family(p) == WANT[k], f"python: {k} is {osfamily.family(p)}")
check(osfamily.family(os.path.join(d, "missing")) == "other", "no os-release: other (treated as before)")
check(osfamily.later("debian") == {} and osfamily.later("other") == {}, "nothing hidden on Debian or others")
L = osfamily.later("fedora")
check("/updates.html" not in L and "/packages.html" not in L and "/schedule.html" not in L and "/freespace.html" not in L and "/firewall.html" not in L and "/vpn.html" not in L and "/proxy.html" not in L and all(v.startswith("7.") for v in L.values()), f"later {L}")
for page in L:
    check(os.path.exists("static" + page), f"{page} is a page")
for page in ("/index.html", "/units.html", "/containers.html", "/backups.html", "/logs.html", "/files.html", "/terminal.html", "/users.html", "/storage.html", "/network.html"):
    check(page not in L, f"{page} works on Fedora from 7.2.0")
check(osfamily.install_command("fedora") == "sudo dnf install" and osfamily.install_command("debian") == "sudo apt install", "install words")
check("osfamily" in open("packaging/build.sh").read().split("MODULES=(")[1].split(")")[0].split(), "in the package")
import platform as _p
check(hasattr(_p, "machine"), "Python's own platform module is not shadowed")

# the same answer in the shell scripts (setup and the self-check)
for script in ("packaging/files/usr/sbin/adminpanel-setup", "packaging/files/usr/sbin/adminpanel-selfcheck"):
    src = open(script).read()
    if "os_family()" in src:
        fn = src.split("os_family() {")[1].split("\n}\n")[0]
        body = "os_family() {" + fn + "\n}\nos_family\n"
    else:
        block = src.split('names=" $(. /etc/os-release', 1)[1].split("esac\n", 1)[0]
        body = 'names=" $(. /etc/os-release' + block + 'esac\necho "$FAMILY"\n'
    for k, p in paths.items():
        out = subprocess.run(["bash", "-c", body.replace("/etc/os-release", p)], capture_output=True, text=True).stdout.strip()
        check(out == WANT[k], f"{os.path.basename(script)}: {k} is {out!r}")

# setup on each family: its header run with a stand-in os-release, then the paths and words it chose
setup = open("packaging/files/usr/sbin/adminpanel-setup").read()
head = setup[:setup.index("say()")]
head = head.replace("set -euo pipefail", "set -uo pipefail")
for k in ("ubuntu", "fedora", "alma"):
    script = head.replace("/etc/os-release", paths[k]) + '\necho "$FAMILY|$SITE_AV|$SITE_EN|$INSTALL|$SSHCLIENT"\n'
    out = subprocess.run(["bash", "-c", script], capture_output=True, text=True).stdout.strip().splitlines()[-1]
    if WANT[k] == "debian":
        check(out == "debian|/etc/nginx/sites-available/adminpanel.conf|/etc/nginx/sites-enabled/adminpanel.conf|sudo apt install|openssh-client", f"setup on {k}: {out}")
    else:
        check(out == "fedora|/etc/nginx/conf.d/adminpanel.conf||sudo dnf install|openssh-clients", f"setup on {k}: {out}")
check('updates from another panel" 7.3.0' not in setup and 'Only through the VPN\\"" 7.' not in setup, "remote updates and Only through the VPN work on Fedora")
check("setsebool -P httpd_can_network_connect 1" in setup and "semanage port -a -t http_port_t -p tcp" in setup and "SELinux stays on" in setup, "SELinux: allowed for this only")
check("firewall-cmd --permanent --add-port=\"$port/tcp\"" in setup, "firewalld: the panel's port opened")
check("hostname -I" not in setup.replace("myips() { hostname -I", ""), "no bare `hostname` call left (minimal Fedora has none)")
check(setup.count("sudo apt install") == 1, "install hints name the right tool")
check('rm -f "${SITE_EN:-$SITE_AV}"' in setup, "a refused site is removed (Debian: only its link, as before)")
# myips falls back to `ip` when there is no `hostname`
fake = os.path.join(d, "bin"); os.makedirs(fake, exist_ok=True)
open(os.path.join(fake, "ip"), "w").write("#!/bin/sh\necho '2: eth0    inet 192.0.2.7/24 brd 192.0.2.255 scope global eth0'\necho '2: eth0    inet6 2001:db8::7/64 scope global'\n")
os.chmod(os.path.join(fake, "ip"), 0o755)
fn = re.search(r"^myips\(\) \{.*\}$", setup, re.M).group(0)
for t in ("awk", "tr"):
    os.symlink(shutil.which(t), os.path.join(fake, t))
out = subprocess.run([shutil.which("bash"), "-c", fn + "\nmyips"], capture_output=True, text=True, env={"PATH": fake}).stdout
check(out.split() == ["192.0.2.7", "2001:db8::7"], f"addresses without hostname: {out!r}")

# the self-check: Fedora's names, SELinux and firewalld; Debian's list unchanged
sc = open("packaging/files/usr/sbin/adminpanel-selfcheck").read()
fed = sc.split('[ "$FAMILY" != fedora ] || needed="')[1].split('"')[0]
for name in ("iproute", "openssh-clients", "shadow-utils", "procps-ng", "dnf", "rpm", "iputils", "bind-utils", "cronie"):
    check(f":{name} " in fed + " ", f"self-check needs {name} on Fedora")
for name in ("apt", "dpkg", "ufw", "unattended-upgrades", "iputils-ping", "bind9-dnsutils"):
    check(f":{name} " not in fed + " ", f"self-check does not need {name} on Fedora")
deb = sc.split('needed="')[1].split('"')[0]
check("apt-get:apt" in deb and "ufw:ufw" in deb and "unattended-upgrade:unattended-upgrades" in deb, "Debian's list unchanged")
check("httpd_can_network_connect" in sc and "firewall-cmd --query-port" in sc, "SELinux and firewalld checked on Fedora")
check('PKGTOOL=dnf' in sc and 'smoke "update helper (dnf)"' in sc, "7.3.0: the busy check names dnf on Fedora, and the dnf queries are tried")

# the .rpm's install scripts: the .deb's steps with Fedora's commands
post, pi = open("packaging/rpm/post.sh").read(), open("packaging/debian/postinst").read()
for step in re.findall(r"^\s*# (\d[a-z]?\. [^\n]+)", pi, re.M):
    check(step in post, f"post.sh has step: {step}")
check("useradd --system --user-group" in post and "adduser" not in post and "python3-venv" not in post and "build-essential" not in post, "Fedora's commands")
check('[ "$1" -ge 2 ]' in post, "an upgrade restarts, as on Debian")
pu = open("packaging/rpm/postun.sh").read()
deb_rules = set(open("packaging/debian/postrm").read().split("for n in ", 1)[1].split("; do", 1)[0].split())
check(set(pu.split("for n in ", 1)[1].split("; do", 1)[0].split()) == deb_rules, "the same sudo rules removed")
check('[ "$1" = 0 ] || exit 0' in pu and "/etc/nginx/conf.d/adminpanel.conf" in pu and "userdel adminpanel" in pu, "removal only on erase; says what is kept")
check("the command presets in /etc/adminpanel" in pu and "rm -rf /opt/adminpanel /var/lib/adminpanel\" >&2\necho \"  /etc/adminpanel " in pu, "names the presets it keeps (7.2.1)")
check("Description=Admin panel for Linux servers" in open("packaging/files/usr/lib/systemd/system/adminpanel.service").read(), "the service is not described as Debian-only (7.2.1)")
for f in ("post.sh", "preun.sh", "postun.sh", "build-rpm.sh"):
    check(subprocess.run(["sh" if f != "build-rpm.sh" else "bash", "-n", "packaging/rpm/" + f]).returncode == 0, f"{f} parses")

# /api/system tells the page, and the page hides what is not here yet
import system
check(system.osfamily is osfamily and '"not_here": osfamily.later()' in open("system.py").read(), "/api/system answers the family")
js = open("static/shell.js").read()
check("d.not_here" in js and "comes to Fedora and the RHEL family in AdminPanel" in js and '.subtabs a' in js, "the shell hides them and says when")

# the .rpm (when rpmbuild is here)
if shutil.which("rpmbuild") and shutil.which("dpkg-deb"):
    out = os.path.join(d, "dist")
    p = subprocess.run(["bash", "packaging/rpm/build-rpm.sh", "", out], capture_output=True, text=True, timeout=600)
    check(p.returncode == 0, "build-rpm: " + p.stderr[-300:])
    V = open("packaging/VERSION").read().strip()
    rpmf = os.path.join(out, f"adminpanel-{V}-1.noarch.rpm")
    if os.path.exists(rpmf):
        req = subprocess.run(["rpm", "-qpR", rpmf], capture_output=True, text=True).stdout.split("\n")
        req = {r.split()[0].lstrip("(") for r in req if r.strip() and not r.startswith(("rpmlib(", "/bin/sh"))}   # 7.9.3: "(python3 >= 3.10 or ...)"
        for n in ("python3", "nginx", "rsync", "openssh-clients", "iproute", "shadow-utils", "policycoreutils", "dnf", "rpm"):
            check(n in req, f"the .rpm requires {n}")
        for n in ("apt", "dpkg", "ufw", "unattended-upgrades", "adduser", "python3-venv"):
            check(n not in req, f"the .rpm does not ask for {n}")
        files = set(subprocess.run(["rpm", "-qpl", rpmf], capture_output=True, text=True).stdout.split())
        for f in ("/opt/adminpanel/osfamily.py", "/opt/adminpanel/app.py", "/usr/sbin/adminpanel-setup", "/usr/local/sbin/adminpanel-offsite", "/usr/lib/systemd/system/adminpanel.service", "/usr/share/adminpanel/sudoers/adminpanel-offsite"):
            check(f in files, f"the .rpm holds {f}")
        check(not any("update-motd" in f for f in files), "no Debian login message in the .rpm")
        mode = subprocess.run(["rpm", "-qplv", rpmf], capture_output=True, text=True).stdout
        check(re.search(r"^-rwxr-xr-x\s+\d+\s+root\s+root\s.*/usr/local/sbin/adminpanel-docker$", mode, re.M), "helpers root-owned, 755")
        check("/etc/logrotate.d/adminpanel" in subprocess.run(["rpm", "-qpc", rpmf], capture_output=True, text=True).stdout, "logrotate is a setting")
        sc_ = subprocess.run(["rpm", "-qp", "--scripts", rpmf], capture_output=True, text=True).stdout
        check("useradd --system --user-group" in sc_ and "postuninstall scriptlet" in sc_, "its install scripts")
else:
    print("NOTE: rpmbuild is not here, so the .rpm itself was not built (sudo apt install rpm)")
print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
