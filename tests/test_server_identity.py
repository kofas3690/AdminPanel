"""7.9.104: a fresh Fedora server showed an empty space where the logo goes and the name localhost.localdomain.
Now: with no logo the header shows the panel's own mark; the Date & time page says which package has the logo (the Fedora
and RHEL family) with an Install button for an administrator, and looks again once it is installed; a server still called
localhost gets a Name this server reminder; the self-check notes a missing logo package."""
import os, sys, tempfile
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from pathlib import Path
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "viv": {"hash": ph.hash("Viv!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c == "123456"
import distrologo as D
rel = Path(d) / "os-release"; rel.write_text('NAME="Fedora Linux"\nID=fedora\nLOGO=fedora-logo-icon\n')
icons = Path(d) / "icons"; icons.mkdir()
D.OS_RELEASE = str(rel)
D.read_release.__defaults__ = (str(rel),)
D.SEARCH = (str(icons),)
D.find_logo.__defaults__ = (None, (str(icons),), str(Path(d) / "none"))
from app import app

def login(u, p):
    c = TestClient(app, base_url="https://testserver")
    check(c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200, f"{u} signed in")
    return c
boss, viv = login("boss", "Boss!pass123"), login("viv", "Viv!pass1234")
anon = TestClient(app, base_url="https://testserver")

# the package that has the logo
check(D.logo_package({"ID": "fedora"}) == "fedora-logos" and D.logo_package({"ID": "rocky"}) == "rocky-logos"
      and D.logo_package({"ID": "rhel"}) == "redhat-logos" and D.logo_package({"ID": "ubuntu"}) == "" and D.logo_package({}) == "",
      "the logo package of the Fedora and RHEL family; none for Ubuntu and Debian")
D.forget()
j = anon.get("/api/distro").json()
check(j == {"name": "Fedora Linux", "logo": False, "package": "fedora-logos"}, f"no logo: the package that has it: {j}")
check(anon.get("/api/distro-logo").status_code == 404, "no logo to serve (the header shows the panel's mark)")

# installed: found after forget (the Install button calls it), not before
(icons / "hicolor" / "scalable" / "apps").mkdir(parents=True)
(icons / "hicolor" / "scalable" / "apps" / "fedora-logo-icon.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
check(anon.get("/api/distro").json()["logo"] is False, "kept for a minute")
check(anon.post("/api/distro/forget").status_code in (401, 403), "signed out: cannot ask to look again")
check(viv.post("/api/distro/forget").status_code == 403, "a viewer cannot ask to look again")
r = boss.post("/api/distro/forget")
check(r.status_code == 200, f"an administrator asks to look again: {r.status_code}")
j = anon.get("/api/distro").json()
check(j == {"name": "Fedora Linux", "logo": True, "package": ""}, f"the logo is found at once: {j}")
check(anon.get("/api/distro-logo").status_code == 200, "and served")

# the pages
shell = open("static/shell.js").read()
check('el("a", "distro mark")' in shell and "mark.hidden = false" in shell and 'mark.href = "/clock.html#hostcard"' in shell,
      "the header shows the panel's own mark when there is no logo, leading to Date & time")
check("Name this server" in shell and "^localhost(\\.localdomain)?$" in shell and 'd.panel_role === "admin"' in shell,
      "a server still called localhost gets a reminder, for administrators")
html, js = open("static/clock.html").read(), open("static/page/clock.js").read()
check('id="hostcard"' in html and 'id="hostdefault"' in html and 'id="logorow"' in html, "the Date & time card for the name and the logo")
check("apInstallBtn(d.package" in js and '"/api/distro/forget"' in js and 'me.role === "admin"' in js, "the Install button, for administrators, then look again")
css = open("static/app.css").read()
check("a.distro.mark" in css, "the mark is styled")
sc = open("packaging/files/usr/sbin/adminpanel-selfcheck").read()
check("fedora) lp=fedora-logos" in sc and "header shows the panel's own mark" in sc, "the self-check notes a missing logo package")
rpm = open("packaging/rpm/build-rpm.sh").read()
check("(fedora-logos if fedora-release-common)" in rpm, "the .rpm still recommends the logo package")
print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
