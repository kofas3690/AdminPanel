"""7.9.10: Red Hat Enterprise Linux, first installed on AWS (RHEL 10.3). Its logo comes from redhat-logos, which AWS's
image lacks; the pages learn the system's id so that RHEL, AlmaLinux and Rocky Linux show how to get Docker from Docker
(they have none of their own) instead of an Install button that would fail; the install guide has a RHEL section."""
import os, re, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

rpm = Path("packaging/rpm/build-rpm.sh").read_text()
check("(redhat-logos if redhat-release)" in rpm and "(centos-logos if centos-stream-release)" in rpm, "the .rpm recommends the RHEL and CentOS Stream logos, each only there")
sc = Path("packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
check("rhel) echo redhat-logos ;;" in sc, "the self-check names redhat-logos on RHEL")

# the logo: RHEL's os-release names Fedora's icon, which redhat-logos provides with Red Hat's mark
import distrologo
rel = {"ID": "rhel", "ID_LIKE": "centos fedora", "LOGO": "fedora-logo-icon", "NAME": "Red Hat Enterprise Linux"}
cands = distrologo.candidates(rel)
check(cands[0] == "fedora-logo-icon" and "system-logo-icon" in cands, f"RHEL: the LOGO name first, then system-logo-icon: {cands[:4]}")
d = Path(tempfile.mkdtemp()); (d / "hicolor/48x48/apps").mkdir(parents=True)
(d / "hicolor/48x48/apps/fedora-logo-icon.png").write_bytes(b"png")
found = distrologo.find_logo(rel, search=(str(d),), override=str(d / "none"))
check(found and str(found).endswith("fedora-logo-icon.png"), f"with redhat-logos' icon the logo is found: {found}")

# the system's id reaches the pages
import osfamily
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
auth.save_users({"boss": {"hash": PasswordHasher().hash("Boss!pass123"), "totp": "JBSWY3DPEHPK3PXP"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
osfamily.family = lambda path=None: "fedora"
osfamily.release = lambda path=None: {"ID": "rhel", "ID_LIKE": "centos fedora"}
from app import app
c = TestClient(app, base_url="https://testserver")
assert c.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
r = c.get("/theme.js")
check('"family": "fedora"' in r.text and '"id": "rhel"' in r.text, "signed in on RHEL: AP_PKG has the id")

# Docker: the steps from Docker's repository on the RHEL family, the button everywhere else (node, with a tiny DOM)
theme = Path("static/theme.js").read_text().split("/* Dark / Light theme.")[0]
DOM = '''var document = { createElement: function (t) { return { tag: t, kids: [], className: "", set textContent(v) { this.kids = [String(v)]; },
  append: function () { for (var i = 0; i < arguments.length; i++) this.kids.push(arguments[i]); } }; } };
function txt(n) { return typeof n === "string" ? n : (n.tag === "button" ? "[" : "") + n.kids.map(txt).join("") + (n.tag === "button" ? "]" : ""); }
var window = {};'''
def node(osid, call):
    deb = osid in ("ubuntu", "debian")      # the server sends no names on Debian and Ubuntu (app.py)
    names = "{}" if deb else '{"docker.io": "moby-engine", "docker-compose-v2": "docker-compose"}'
    pre = f'window.AP_PKG = {{"family": "{"debian" if deb else "fedora"}", "names": {names}, "id": "{osid}"}};'
    r = subprocess.run(["node", "-e", DOM + pre + theme + f"console.log(txt({call}))"], capture_output=True, text=True)
    return r.stdout.strip() or r.stderr.strip()
for osid, repo in (("rhel", "rhel"), ("almalinux", "centos"), ("rocky", "centos"), ("centos", "centos")):
    t = node(osid, 'window.apInstallBtn("docker.io", { start: "docker.service" })')
    check(t.startswith("Install Podman") and "[Install podman]" in t and "[Install moby" not in t   # 7.9.11: Podman first, from the system's repositories
          and f"https://download.docker.com/linux/{repo}/docker-ce.repo" in t and "docker-ce docker-ce-cli containerd.io" in t
          and "systemctl enable --now docker" in t and "podman runc" in t, f"{osid}: an Install Podman button, or Docker's own repository ({repo})")
    t = node(osid, 'window.apInstallBtn("docker-compose-v2")')
    check("The Compose plugin" in t and "docker-compose-plugin" in t and "[" not in t, f"{osid}: the Compose plugin the same way")
    t = node(osid, 'window.apInstallBtn("lvm2")')
    check(t.startswith("[Install lvm2]"), f"{osid}: other programs keep their button")
pre_p = node.__defaults__
def node_podman(call):
    r = subprocess.run(["node", "-e", DOM + 'window.AP_PKG = {"family": "fedora", "names": {}, "id": "almalinux", "podman": true};' + theme + f"console.log(txt({call}))"], capture_output=True, text=True)
    return r.stdout.strip() or r.stderr.strip()
t = node_podman('window.apInstallBtn("docker.io")')
check("This server has Podman" in t and "[" not in t, "with Podman installed, a Docker-only page says so (no button)")
t = node("fedora", 'window.apInstallBtn("docker.io", { start: "docker.service" })')
check(t.startswith("[Install moby-engine]") and "download.docker.com" not in t, "Fedora keeps the button (moby-engine)")
t = node("ubuntu", 'window.apInstallBtn("docker.io")')
check(t.startswith("[Install docker.io]"), "Ubuntu keeps the button (docker.io)")

# the install guide
inst = Path("docs/INSTALL.md").read_text()
sec = inst[inst.index("### 2.4 Red Hat Enterprise Linux"):inst.index("### What the installer does")]
for want in ("epel-release-latest-10.noarch.rpm", "epel-release-latest-9.noarch.rpm", "not registered", "crb enable",
             "security group", "--add-service=ssh", "redhat-logos", "Docker", "unset http_proxy https_proxy"):
    check(want in sec, f"INSTALL.md 2.4 mentions {want}")
check("Red Hat Enterprise Linux 9 or 10" in inst.split("## 2.")[0], "the requirements name RHEL")
readme = Path("README.md").read_text()
check("#24-red-hat-enterprise-linux" in readme and "epel-release-latest-10" in readme, "the README links to it")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
