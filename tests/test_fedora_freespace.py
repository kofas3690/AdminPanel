"""Fedora, step 2b (7.3.1): Free space with dnf (the helper's dry run, sizes, protected names and the three actions); the
panel's own update check on Fedora (rpm for the installed version, the release's .rpm to update); and the phone: the
package tool in /capabilities, apt-busy's tool and the rpm lock, and no "Update this server" from a phone on Fedora."""
import json, os, sys, tempfile
from pathlib import Path
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

# ---- 1. the free-space helper
ns = {"__name__": "freespace_helper"}
exec(compile(open("packaging/live/sbin/adminpanel-freespace").read(), "adminpanel-freespace", "exec"), ns)
osr = Path(d) / "os-release"
osr.write_text('ID="almalinux"\nID_LIKE="rhel centos fedora"\n')
ns["OS_RELEASE"] = str(osr)
check(ns["family"]() == "fedora" and ns["fedora"](), "AlmaLinux is the Fedora family")
TX = """Package                 Arch    Version          Repository      Size
Removing unused dependencies:
 a-really-long-package-name-that-wraps
                         noarch  2.0-1.fc43      @updates      10 KiB
 libfoo                  x86_64  1.2-3.fc43      @fedora      1.0 MiB
 kernel-modules-extra    x86_64  6.17.1-300.fc43 @updates    2.0 MiB

Transaction Summary:
 Removing:          3 packages
"""
check(ns["parse_dnf_removals"](TX) == ["a-really-long-package-name-that-wraps", "libfoo", "kernel-modules-extra"], "dnf's autoremove list, a wrapped name joined")
check(ns["is_protected"]("NetworkManager") and ns["is_protected"]("kernel-modules-extra") and ns["is_protected"]("selinux-policy-targeted")
      and not ns["is_protected"]("libfoo"), "Fedora's protected names")
calls = []
class R:
    def __init__(self, rc=0, out="", err=""):
        self.returncode, self.stdout, self.stderr = rc, out, err
def fake_run(argv, timeout=60):
    calls.append(argv)
    if argv[0] == ns["DNF"] and "autoremove" in argv and "--assumeno" in argv:
        return R(1, TX)
    if argv[0] == ns["RPM"]:
        return R(0, "libfoo 1048576\na-really-long-package-name-that-wraps 10240\nkernel-modules-extra 2097152\n")
    if argv[:3] == [ns["DNF"], "clean", "packages"]:
        return R(0, "12 files removed\n")
    return R(0, "")
ns["run"] = fake_run
pk, why = ns["removable"]()
check(why is None and [p["name"] for p in pk] == ["a-really-long-package-name-that-wraps", "libfoo", "kernel-modules-extra"], f"removable {pk}")
check({p["name"]: p["bytes"] for p in pk}["libfoo"] == 1048576 and [p["protected"] for p in pk] == [False, False, True], "sizes from rpm, protected marked")
check(["-C", "--assumeno", "autoremove"] == calls[0][1:], f"the dry run only looks: {calls[0]}")
out = []
ns["print"] = lambda *a, **k: out.append(a[0] if a else "")
try:
    ns["cmd_autoremove"]()
    check(False, "an autoremove list holding a protected package is refused")
except SystemExit:
    check(not any(c[:3] == [ns["DNF"], "-y", "autoremove"] for c in calls), "an autoremove list holding a protected package is refused, nothing removed")
TX2 = TX.replace(" kernel-modules-extra    x86_64  6.17.1-300.fc43 @updates    2.0 MiB\n", "")
ns["run"] = lambda argv, timeout=60: (calls.append(argv), R(1, TX2) if "--assumeno" in argv else fake_run(argv))[1]
calls.clear()
ns["cmd_autoremove"]()
check(any(c[:3] == [ns["DNF"], "-y", "autoremove"] for c in calls) and json.loads(out[-1])["removed"] == ["a-really-long-package-name-that-wraps", "libfoo"],
      f"otherwise dnf -y autoremove runs: {out[-1]}")
calls.clear()
ns["cmd_apt_clean"]()
check(calls[0][:3] == [ns["DNF"], "clean", "packages"], "the package cache: dnf clean packages (the lists stay)")
cache = Path(d) / "dnfcache"; (cache / "updates-1" / "packages").mkdir(parents=True); (cache / "updates-1" / "repodata").mkdir()
(cache / "updates-1" / "packages" / "x.rpm").write_bytes(b"x" * 50000); (cache / "updates-1" / "repodata" / "primary.xml").write_bytes(b"y" * 90000)
ns["DNF_CACHES"] = (str(cache),)
ns["shutil"] = type("S", (), {"disk_usage": staticmethod(lambda p: type("U", (), {"total": 100, "free": 50})())})
ns["root_lv"] = lambda: None
ns["cmd_status"]()
st = json.loads(out[-1])
check(st["tool"] == "dnf" and 50000 <= st["apt_cache_bytes"] < 90000 and len(st["removable"]) == 2, f"status counts the downloaded packages only {st['apt_cache_bytes']}")
osr.write_text("ID=ubuntu\nID_LIKE=debian\n")
check(not ns["fedora"]() and not ns["is_protected"]("NetworkManager") and ns["is_protected"]("network-manager"), "Debian as before")
import osfamily
check("/freespace.html" not in osfamily.later("fedora"), "the Free space page is shown on Fedora")
sc = open("packaging/files/usr/sbin/adminpanel-selfcheck").read()
check("fedora:*-freespace" not in sc, "the self-check asks the free space helper on Fedora too")

# ---- 2. the panel's own update check
import updatecheck, subprocess
updatecheck._fedora = lambda: True
real = subprocess.run
updatecheck.subprocess.run = lambda a, **k: R(0, "7.3.1") if a[0] == "rpm" else real(a, **k)
i = updatecheck.apt_info()
check(i == {"ok": True, "installed": "7.3.1", "candidate": "", "repository": False, "origins": []}, f"rpm's installed version, no repository {i}")
updatecheck.own_version = lambda: "7.3.1"
s = updatecheck.summary({"apt": i, "github": {"version": "7.4.0", "url": "https://github.com/kofas3690/AdminPanel/releases/tag/v7.4.0"}})
check(s["newer"] and "adminpanel-7.4.0-1.noarch.rpm" in s["how"] and "sudo dnf upgrade ./adminpanel-7.4.0-1.noarch.rpm" in s["how"]
      and "apt" not in s["how"] and "dnf" in s["how_short"], f"how to update on Fedora: {s['how']!r}")
updatecheck._fedora = lambda: False
s = updatecheck.summary({"apt": {"candidate": "", "repository": True}, "github": {"version": "7.4.0"}})
check("sudo apt update && sudo apt upgrade" in s["how"], "Debian as before")
updatecheck.subprocess.run = real

# ---- 3. the phone
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = "JBSWY3DPEHPK3PXP"
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
from app import app
c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
r = c.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}); assert r.status_code == 200, r.text
j = c.post("/api/mobile/pair/start", json={"password": "Boss!pass123", "code": "123456", "name": "Pixel", "read_only": False}).json()
t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel 8"}).json()["token"]
p = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); p.headers.update({"Authorization": "Bearer " + t})
import fixturesave
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
real_family = osfamily.family
osfamily.family = lambda path=None: "fedora"
r = p.get("/api/mobile/v1/capabilities")
check(r.status_code == 200 and r.json()["data"]["system"] == {"family": "fedora", "package_tool": "dnf"}, f"capabilities name dnf {r.json()['data'].get('system')}")
fixturesave.save(FIX, "capabilities_fedora_731", r)
import aptbusy
aptbusy.scan = lambda me=None: [{"pid": 811, "program": "dnf", "command": "dnf install htop", "user": "root", "started_by": "kofi", "tty": "pts/1",
                                 "seconds": 2400, "locks": ["rpm database"], "kind": "waiting", "stopped": False, "hint": "Answer it there."}]
r = p.get("/api/mobile/v1/apt-busy")
dd = r.json()["data"]
check(dd["tool"] == "dnf" and dd["busy"][0]["locks"] == ["rpm database"] and dd["free"] is False, f"apt-busy on Fedora {dd}")
fixturesave.save(FIX, "apt_busy_fedora_731", r)
r = p.get("/api/mobile/v1/panel-update")
check(r.status_code == 200 and r.json()["data"]["can_update"] is False, "no Update this server from a phone on Fedora (no dnf repository yet)")
osfamily.family = lambda path=None: "debian"
r = p.get("/api/mobile/v1/capabilities")
check(r.json()["data"]["system"] == {"family": "debian", "package_tool": "apt"}, "Debian: apt")
check(p.get("/api/mobile/v1/apt-busy").json()["data"]["tool"] == "apt", "apt-busy on Debian names apt")
osfamily.family = real_family
doc = open("docs/mobile-api-v1.md").read()
check("## 41. Fedora and the RHEL family (since 7.3.1)" in doc and "package_tool" in doc, "the contract has section 41")

# 7.9.1, found on Fedora 45's btrfs: free space read straight after removing packages was even smaller than before
seq = iter([100, 90, 500, 1100, 1100, 1100])
ns["free_now"] = lambda: next(seq)
import json as _json
ns["settled_free"].__defaults__ = (5.0, 0.01)
out.clear()
ns["done"]("Removed 62 unused packages.", 100)
got = _json.loads(out[-1])
check(got["freed_bytes"] == 1000 and got["free"] == 1100, f"the figure is read once the file system has caught up {got}")

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
