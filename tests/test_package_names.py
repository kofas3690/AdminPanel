"""Package names on Fedora (7.9.1): pages and messages that tell you to install something name Fedora's package and
dnf there (docker.io is moby-engine), searching the Packages page for a Debian name finds Fedora's and says so, and
theme.js tells a signed-in browser the family before any page script runs. Debian's wording is unchanged."""
import os, re, subprocess, sys, tempfile
from pathlib import Path
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import osfamily
check(osfamily.package_name("docker.io", "fedora") == "moby-engine" and osfamily.package_name("docker.io", "debian") == "docker.io", "docker.io is moby-engine on Fedora only")
check(osfamily.install_hint("docker.io", "open-iscsi", fam="fedora") == "sudo dnf install -y moby-engine iscsi-initiator-utils", "dnf with Fedora's names")
check(osfamily.install_hint("wireguard-tools", fam="debian") == "sudo apt install -y wireguard-tools", "apt as before")
check(all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9+._-]+", v) for v in osfamily.FEDORA_NAMES.values()), "every Fedora name is a valid package name")

# no page tells Fedora users to install a Debian package by name any more
left = []
for f in list(Path("static").glob("*.js")) + list(Path("static/page").glob("*.js")):
    for i, line in enumerate(f.read_text().splitlines(), 1):
        if re.search(r'"[^"]*sudo apt(-get)? install[^"]*"', line) and "apInstall" not in line and "fedora" not in line.lower():
            left.append(f"{f}:{i}")
        if "Install the package docker.io" in line or "Install the package docker-compose-v2" in line:
            left.append(f"{f}:{i}")
check(not left, f"every install hint in the pages goes through apInstall/apPkg {left}")

# the helpers, run in node with and without AP_PKG
theme = Path("static/theme.js").read_text()
js = theme.split("/* Dark / Light theme.")[0]
def node(prefix, expr):
    r = subprocess.run(["node", "-e", "var window = {};" + prefix + js + "console.log(" + expr + ")"], capture_output=True, text=True)
    return r.stdout.strip() or r.stderr.strip()
check(node("", 'window.apInstall("docker.io", "lvm2")') == "sudo apt install -y docker.io lvm2", "no family given: Debian's words")
fed = 'window.AP_PKG = {"family": "fedora", "names": {"docker.io": "moby-engine"}};'
check(node(fed, 'window.apInstall("docker.io", "lvm2")') == "sudo dnf install -y moby-engine lvm2", "Fedora: dnf and Fedora's names")
check(node(fed, 'window.apPkg("docker.io")') == "moby-engine" and node(fed, 'window.apPkg("htop")') == "htop", "apPkg maps only what differs")

# theme.js is served with the family for a signed-in browser only
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
auth.save_users({"boss": {"hash": PasswordHasher().hash("Boss!pass123"), "totp": "JBSWY3DPEHPK3PXP"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
c = TestClient(app, base_url="https://testserver")
r = c.get("/theme.js")
check(r.status_code == 200 and "AP_PKG =" not in r.text and "apInstall" in r.text, "signed out: theme.js without the family")
real = osfamily.family
osfamily.family = lambda path=None: "fedora"
assert c.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
r = c.get("/theme.js")
check(r.status_code == 200 and 'window.AP_PKG = {"family": "fedora"' in r.text and '"docker.io": "moby-engine"' in r.text
      and r.headers["content-type"].startswith("application/javascript") and r.headers.get("cache-control") == "no-cache", "signed in on Fedora: the family and the names")
check(c.get("/containers.html").status_code == 200, "the other files are still served")

# searching for a Debian name on Fedora
import packages, updates
asked = []
updates.query = lambda *a, timeout=180: (asked.append(a), {"results": [{"name": "moby-engine", "summary": "The open-source application container engine"}], "error": ""})[1]
packages.installed_map = lambda: {}
s = packages.search("docker.io", user="boss")
check(asked[-1] == ("search", "moby-engine") and s["hint"] == "On this system docker.io is called moby-engine."
      and s["results"][0]["name"] == "moby-engine", f"docker.io finds moby-engine, and says so {s}")
s = packages.search("htop", user="boss")
check(asked[-1] == ("search", "htop") and s["hint"] == "", "other names are searched as typed")
check("if (d.hint) row(b, [d.hint" in Path("static/page/packages.js").read_text(), "the page shows the note")

# the server's own messages
import hardware, logins
check("sudo dnf install -y dmidecode" in hardware.note("dmidecode", "missing"), "hardware's hint on Fedora")
check("sudo dnf install -y util-linux" in logins.LAST_HINT_FEDORA, "last's hint on Fedora")
check(Path("network.py").read_text().count('__import__("osfamily").install_hint("wireguard-tools")') == 2, "WireGuard's hint")
osfamily.family = real
check("sudo apt install dmidecode" in hardware.note("dmidecode", "missing") or "sudo apt install -y dmidecode" in hardware.note("dmidecode", "missing"), "Debian's hint as before")

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
