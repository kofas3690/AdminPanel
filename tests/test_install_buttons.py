"""7.9.8: every page that needs an optional program offers an Install button (theme.js apInstallBtn) instead of a
command to copy, and a Start button where only the service is off. The button installs through the package job and
starts a service through the Services helper, which now lets systemd-networkd be started (never stopped)."""
import json, os, re, subprocess, sys
sys.path.insert(0, os.getcwd())
from pathlib import Path
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

theme = Path("static/theme.js").read_text()
for f in ("window.apInstallBtn", "window.apStartBtn", "window.apBanner", '"/api/packages/plan?action=install&name="',
          '"/api/packages/run"', '"/api/updates/job?since="', '"/api/units/action"', "Add EPEL first"):
    check(f in theme, f"theme.js has {f}")
check(theme.index("window.apInstallBtn") < theme.index("/* Dark / Light theme."), "defined before any page script runs")

js = {p: p.read_text() for p in list(Path("static").glob("*.js")) + list(Path("static/page").glob("*.js")) if p.name != "theme.js"}
html = {p: p.read_text() for p in Path("static").glob("*.html")}
left = [str(p) for p, s in {**js, **html}.items() if re.search(r"on the Packages page|Install it with: \" \+ apInstall|isn't installed: \" \+ apInstall", s)]
check(not left, f"no page still says to install on the Packages page or by hand: {left}")
want = {"static/page/vpn.js": ['apInstallBtn("wireguard-tools")', 'apInstallBtn("systemd-networkd", { start: "systemd-networkd.service"'],
        "static/page/vpneasy.js": ['apInstallBtn("wireguard-tools")'],
        "static/page/containers.js": ['apInstallBtn("docker.io", { start: "docker.service" })', 'apStartBtn("docker.service")'],
        "static/page/compose.js": ['apInstallBtn("docker-compose-v2")'],
        "static/page/images.js": ['apStartBtn("docker.service")'], "static/page/volumes.js": ['apStartBtn("docker.service")'],
        "static/page/dnetworks.js": ['apStartBtn("docker.service")'],
        "static/page/blocked.js": ['apInstallBtn("fail2ban", { start: "fail2ban.service" })', 'apStartBtn("fail2ban.service")'],
        "static/page/renewal.js": ['apInstallBtn("certbot")'], "static/page/autoupdates.js": ['apInstallBtn("unattended-upgrades")'],
        "static/page/storage-health.js": ['apInstallBtn("smartmontools")'], "static/page/storage.js": ['apInstallBtn("lvm2")'],
        "static/storage-extra.js": ['apInstallBtn("mdadm")', 'apInstallBtn("cryptsetup")', 'apInstallBtn("open-iscsi")'],
        "static/storage-extra2.js": ['apInstallBtn("msmtp-mta")'], "static/storage-extra3.js": ['apInstallBtn("multipath-tools")'],
        "static/page/databases.js": ['apInstallBtn("mariadb-server", { start: "mariadb.service" })', 'apInstallBtn("postgresql")'],
        "static/page/hardware.js": ["apInstallBtn(m[2])"], "static/page/shares.js": ["apInstallBtn(m[2]"]}
# the Shares page reads the helper's message
import re as _re
for msg in ("NFS support is not installed. Install the package nfs-common (Updates, Packages) and try again.",
            "SMB support is not installed. Install the package cifs-utils (Updates, Packages) and try again."):
    check(_re.match(r"^(.*? is not installed)\. Install the package ([A-Za-z0-9.+_-]+)", "backup: " + msg) is not None, "Shares: " + msg[:20])
for f, items in want.items():
    s = Path(f).read_text()
    for i in items:
        check(i in s, f"{f}: {i}")
# every page that uses the buttons loads theme.js first (all pages do)
for p, s in html.items():
    if p.name in ("login.html",):
        continue
    if "<script" in s and "/page/" in s:
        check('src="/theme.js"' in s, f"{p.name} loads theme.js")
# the hardware note's pattern matches what hardware.py writes
import osfamily
for fam in ("debian", "fedora"):
    t = f"dmidecode is not installed ({osfamily.install_hint('dmidecode', fam=fam)}), so the memory modules cannot be listed."
    check(re.match(r"^(.*? is not installed) \(sudo (?:apt|dnf) install -y ([A-Za-z0-9.+_-]+)\)(.*)$", t) is not None, f"the Hardware page reads its note ({fam})")

# the Services helper: systemd-networkd may be started and enabled, nothing else; the rest stays as it was
def pol(n):
    return json.loads(subprocess.run([sys.executable, "-I", "packaging/live/sbin/adminpanel-units", "policy", n], capture_output=True, text=True).stdout)["actions"]
check(pol("systemd-networkd.service") == ["start", "enable"], "systemd-networkd: start and enable only")
check(pol("systemd-networkd.socket") == [] and pol("systemd-resolved.service") == [] and pol("adminpanel.service") == [], "other protected units stay untouchable")
check("stop" in pol("docker.service") and "start" in pol("fail2ban.service") and "start" in pol("mariadb.service"), "docker, fail2ban and mariadb can be started")
r = subprocess.run([sys.executable, "-I", "packaging/live/sbin/adminpanel-units", "act", "stop", "systemd-networkd.service"], capture_output=True, text=True)
check(r.returncode != 0, "stopping systemd-networkd is refused")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
