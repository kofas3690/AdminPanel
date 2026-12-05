"""Software updates on Fedora and the RHEL family (7.3.0): dnfquery.py reading dnf 4's and dnf 5's output; the update
helper's Fedora branch (with made-up dnf, systemd-run and os-release); the updates and packages routes answering in
the same shapes; the restart flag and Fedora's kernels; and the busy detector on dnf and the rpm lock."""
import json, os, stat, subprocess, sys, tempfile, time
from pathlib import Path
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import dnfquery

# ---- 1. parsing dnf's output
CHECK4 = """
Last metadata expiration check: 0:12:01 ago on Fri 04 Dec 2026 10:00:00 PM UTC.

curl.x86_64                       8.9.1-3.fc43                 updates
openssl-libs.x86_64               1:3.2.2-9.fc43               updates
kernel.x86_64                     6.17.9-300.fc43              updates
a-really-long-package-name-that-wraps.noarch
                                  2.0-1.fc43                   updates
Obsoleting Packages
grub2-tools.x86_64                1:2.12-9.fc43                updates
"""
rows = dnfquery.parse_check_update(CHECK4)
check([r[0] for r in rows] == ["curl", "openssl-libs", "kernel", "a-really-long-package-name-that-wraps"], f"check-update rows {rows}")
check(rows[1] == ("openssl-libs", "x86_64", "1:3.2.2-9.fc43", "updates") and rows[3][2] == "2.0-1.fc43", "epoch kept; a wrapped name joined")
INFO = """FEDORA-2026-1a2b3c   security   Important   openssl-libs-1:3.2.2-9.fc43.x86_64
FEDORA-2026-4d5e6f   security   Moderate    curl-8.9.1-3.fc43.x86_64
"""
cov = dnfquery.parse_updateinfo(INFO)
check(dnfquery.is_security("curl", "8.9.1-3.fc43", cov) and dnfquery.is_security("openssl-libs", "1:3.2.2-9.fc43", cov)
      and not dnfquery.is_security("kernel", "6.17.9-300.fc43", cov), f"security from updateinfo {cov}")

TX4 = """Dependencies resolved.
================================================================================
 Package             Architecture  Version              Repository        Size
================================================================================
Installing:
 htop                x86_64        3.4.1-1.fc43         updates          210 k
Installing dependencies:
 hwloc-libs          x86_64        2.11.2-1.fc43        fedora           2.1 M
Installing weak dependencies:
 lm_sensors-libs     x86_64        3.6.0-21.fc43        fedora            40 k

Transaction Summary
================================================================================
Install  3 Packages

Total download size: 2.3 M
Installed size: 7.0 M
Operation aborted.
"""
t = dnfquery.parse_transaction(TX4)
check(t["add"] == ["htop", "hwloc-libs", "lm_sensors-libs"] and t["remove"] == [] and t["size"] == "Total download size: 2.3 M", f"dnf 4 install plan {t}")
TX5 = """Updating and loading repositories:
 Fedora 43 - x86_64 - Updates           100% |  10.0 KiB/s |   5.0 KiB |  00m01s
Repositories loaded.
Package                     Arch    Version              Repository      Size
Removing:
 nano                       x86_64  8.6-1.fc43           updates       2.9 MiB
Removing unused dependencies:
 nano-default-editor        noarch  8.6-1.fc43           updates     138.0   B

Transaction Summary:
 Removing:           2 packages

After this operation, 3 MiB will be freed (install 0 B, remove 3 MiB).
Operation aborted by the user.
"""
t = dnfquery.parse_transaction(TX5)
check(t["remove"] == ["nano", "nano-default-editor"] and t["add"] == [] and t["upgrade"] == [] and t["size"].startswith("After this operation"),
      f"dnf 5 remove plan; the repository line under 'Updating and loading' is not a package {t}")
TXW = """Removing:
 a-really-long-package-name-that-wraps
                     noarch        2.0-1.fc43           @updates          10 k
Removing dependent packages:
 sudo                x86_64        1.9.15-5.fc43        @anaconda        4.0 M
"""
check(dnfquery.parse_transaction(TXW)["remove"] == ["a-really-long-package-name-that-wraps", "sudo"], "a wrapped name is one package")
S4 = """======================== Name Exactly Matched: htop ========================
htop.x86_64 : Interactive process viewer
===================== Name & Summary Matched: htop ======================
htop.i686 : Interactive process viewer
pcp-pmda-htop.noarch : htop-like viewer
"""
S5 = """Matched fields: name (exact)
 htop.x86_64\tInteractive process viewer
Matched fields: name, summary
 pcp-pmda-htop.noarch\thtop-like viewer
"""
for name, text in (("dnf 4", S4), ("dnf 5", S5)):
    r = dnfquery.parse_search(text)
    check(r == [("htop", "Interactive process viewer"), ("pcp-pmda-htop", "htop-like viewer")], f"{name} search {r}")
NR = """Core libraries or services have been updated since boot-up:
  * kernel
  * systemd

Reboot is required to fully utilize these updates.
More information: https://access.redhat.com/solutions/27943
"""
check(dnfquery.parse_needs_restarting(NR) == ["kernel", "systemd"], "needs-restarting packages")

# ---- 2. dnfquery against a made-up dnf
bin_ = Path(tempfile.mkdtemp())
log = bin_ / "calls"
fake = bin_ / "dnf"
fake.write_text(f"""#!/bin/sh
echo "$*" >> {log}
case "$*" in
  *check-update*) cat {bin_}/check; exit 100 ;;
  *updateinfo*) cat {bin_}/info ;;
  *search*) cat {bin_}/search ;;
  *"install -- htop"*) cat {bin_}/tx4; exit 1 ;;
  *"install -- breaks"*) printf 'Removing:\\n nano  x86_64  8.6  @updates  1 M\\nInstalling:\\n breaks x86_64 1 updates 1 k\\n'; exit 1 ;;
  *"remove -- nano"*) cat {bin_}/tx5; exit 1 ;;
  *"remove -- wrapped"*) cat {bin_}/txw; exit 1 ;;
  *"remove -- sudo"*) printf 'Removing:\\n sudo x86_64 1 @a 1 M\\n'; exit 1 ;;
  *"install -- curl"*) echo "Package curl-8.9.1-3.fc43.x86_64 is already installed."; echo "Nothing to do."; exit 0 ;;
  *"install -- nosuch"*) echo "No match for argument: nosuch" >&2; echo "Error: Unable to find a match: nosuch" >&2; exit 1 ;;
  *needs-restarting*) cat {bin_}/nr; exit 1 ;;
esac
""")
fake.chmod(0o755)
for n, text in (("check", CHECK4), ("info", INFO), ("search", S4), ("tx4", TX4), ("tx5", TX5), ("txw", TXW), ("nr", NR)):
    (bin_ / n).write_text(text)
rpmf = bin_ / "rpm"
rpmf.write_text("#!/bin/sh\nprintf 'curl\\t0:8.6.0-1.fc43\\nopenssl-libs\\t1:3.2.1-2.fc43\\nkernel\\t0:6.17.1-300.fc43\\nkernel\\t0:6.17.7-300.fc43\\n'\n")
rpmf.chmod(0o755)
dnfquery.DNF, dnfquery.RPM = str(fake), str(rpmf)
cache = Path(tempfile.mkdtemp()); (cache / "updates-abc" / "repodata").mkdir(parents=True)
(cache / "updates-abc" / "repodata" / "repomd.xml").write_text("x")
os.utime(cache / "updates-abc" / "repodata" / "repomd.xml", (time.time() - 3600, time.time() - 3600))
dnfquery.CACHES = (cache / "none", cache)
u = dnfquery.upgradable()
by = {p["name"]: p for p in u["packages"]}
check(set(by) == {"curl", "openssl-libs", "kernel", "a-really-long-package-name-that-wraps"} and u["error"] == "", f"list {sorted(by)}")
check(by["curl"] == {"name": "curl", "suite": "updates", "new": "8.9.1-3.fc43", "old": "8.6.0-1.fc43", "security": True}, f"curl row {by['curl']}")
check(by["openssl-libs"]["old"] == "1:3.2.1-2.fc43" and by["openssl-libs"]["security"] and not by["kernel"]["security"], "epochs and security")
check(by["kernel"]["old"] == "6.17.7-300.fc43", "the newest installed kernel is the old version")
check(3590 <= u["cache_age"] <= 3700, f"cache age from the newest repomd.xml {u['cache_age']}")
check("-C" in log.read_text().splitlines()[0].split(), "list reads the cache only (-C)")
p = dnfquery.plan("install", "htop")
check(p["add"] == ["htop", "hwloc-libs", "lm_sensors-libs"] and p["remove"] == [] and p["error"] == "", f"plan install {p}")
check("--assumeno" in [l for l in log.read_text().splitlines() if "htop" in l][-1].split(), "the plan never changes anything (--assumeno)")
check(dnfquery.plan("install", "curl")["error"] == "curl is already installed", "already installed")
check("Unable to find a match" in dnfquery.plan("install", "nosuch")["error"] or "No match" in dnfquery.plan("install", "nosuch")["error"], "no such package")
check(dnfquery.plan("install", "-x")["error"] and dnfquery.plan("purge", "htop")["error"], "bad names and actions refused before dnf runs")
check(dnfquery.check("install", "htop") is None and dnfquery.check("remove", "nano") is None, "allowed changes")
check("would remove" in (dnfquery.check("install", "breaks") or ""), "an install that removes something is refused")
check("sudo, which this machine needs" in (dnfquery.check("remove", "wrapped") or ""), "a removal taking sudo with it is refused")
check("is needed by this machine" in (dnfquery.check("remove", "sudo") or ""), "removing a protected package itself is refused")
for n in ("kernel-core", "grub2-pc", "NetworkManager", "selinux-policy-targeted", "openssh-server", "dnf5", "adminpanel"):
    check(bool(dnfquery.PROTECTED.match(n)), f"protected: {n}")
check(not dnfquery.PROTECTED.match("htop") and not dnfquery.PROTECTED.match("kernel-tools"), "ordinary packages are not protected")
s = dnfquery.search("htop")
check([x["name"] for x in s["results"]] == ["htop", "pcp-pmda-htop"] and s["error"] == "", f"search {s}")
check(dnfquery.search("a;b")["error"], "a bad search term is refused")
run = Path(tempfile.mkdtemp())
dnfquery.FLAG, dnfquery.PKGS = run / "reboot-required", run / "reboot-required.pkgs"
check(dnfquery.mark_reboot().startswith("restart needed") and dnfquery.FLAG.exists()
      and dnfquery.PKGS.read_text() == "kernel\nsystemd\n", "mark-reboot writes Ubuntu's two files")
check(oct(dnfquery.FLAG.stat().st_mode & 0o777) == "0o644", "everyone may read the flag")
(bin_ / "nr").write_text("No core libraries or services have been updated since boot-up.\n")
fake.write_text(fake.read_text().replace("*needs-restarting*) cat {}/nr; exit 1 ;;".format(bin_), "*needs-restarting*) cat {}/nr; exit 0 ;;".format(bin_)))
check(dnfquery.mark_reboot() == "no restart needed" and not dnfquery.FLAG.exists() and not dnfquery.PKGS.exists(), "and removes them when none is needed")
r = subprocess.run([sys.executable, "-I", "dnfquery.py", "plan", "install"], capture_output=True, text=True)
check(r.returncode == 2 and "usage" in r.stderr, "the command line refuses wrong arguments")

# ---- 3. the update helper's Fedora branch
h = Path(tempfile.mkdtemp())
osr = h / "os-release"; osr.write_text('ID=fedora\nVERSION_ID=44\n')
fb = h / "bin"; fb.mkdir()
for name, body in {
    "systemd-run": f'#!/bin/sh\necho "RUN $*" >> {h}/runs\n',
    "systemctl": "#!/bin/sh\necho inactive\n",
    "logger": "#!/bin/sh\n:\n",
    "dnf": f'#!/bin/sh\necho "dnf $*" >> {h}/runs\n',
    "fakequery": f'#!/bin/sh\necho "query $*" >> {h}/runs\ncase "$*" in *sudo*) echo "sudo is needed by this machine. Not started." >&2; exit 4;; esac\nexit 0\n',
}.items():
    (fb / name).write_text(body); (fb / name).chmod(0o755)
src = Path("packaging/live/sbin/adminpanel-apt").read_text()
check("/etc/os-release" in src and 'DNFQUERY="/usr/bin/python3 -I /opt/adminpanel/dnfquery.py"' in src, "the helper reads os-release and runs dnfquery isolated (-I)")
st = h / "state"
t = (src.replace("export PATH=/usr/sbin:/usr/bin:/sbin:/bin", f"export PATH={fb}:/usr/sbin:/usr/bin:/sbin:/bin")
        .replace("/etc/os-release", str(osr)).replace("STATE=/var/lib/adminpanel", f"STATE={st}")
        .replace('DNFQUERY="/usr/bin/python3 -I /opt/adminpanel/dnfquery.py"', f'DNFQUERY="{fb}/fakequery"')
        .replace("/run/adminpanel-apt.lock", str(h / "lock")).replace("/usr/bin/dnf", f"{fb}/dnf"))
hp = h / "adminpanel-apt"; hp.write_text(t); hp.chmod(0o755)
def helper(*a):
    (h / "runs").write_text("")
    r = subprocess.run([str(hp), *a], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr, (h / "runs").read_text()
rc, out, runs = helper("upgrade")
check(rc == 0 and "--unit=adminpanel-apt-job" in runs and "/bin/sh -c" in runs and f"sh upgrade {fb}/dnf -y upgrade" in runs, f"upgrade runs dnf -y upgrade in the job unit: {runs!r}")
check((st / "apt-job.kind").read_text().strip() == "upgrade", "the job files are the same as on Debian")
rc, out, runs = helper("update")
check(rc == 0 and "dnf -y makecache --refresh" in runs, "update refreshes dnf's cache")
rc, out, runs = helper("install", "htop")
check(rc == 0 and "query check install htop" in runs and "dnf -y install -- htop" in runs, f"install checks first, then dnf install: {runs!r}")
rc, out, runs = helper("install", "Perl_Thing")
check(rc == 0 and "dnf -y install -- Perl_Thing" in runs, "rpm names may have capitals and _")
rc, out, runs = helper("remove", "sudo")
check(rc == 4 and "needed by this machine" in out and "dnf" not in runs.replace("query", ""), "a refused removal starts nothing")
for bad in ("-y", "a;b", "x", "a b"):
    rc, out, runs = helper("install", bad)
    check(rc == 2 and "query" not in runs, f"bad name {bad!r} refused before anything runs")
rc, out, runs = helper("query", "list")
check(rc == 0 and "query list" in runs, "query passes to dnfquery")
check("AP_AFTER" in src and "mark-reboot" in src, "after a change the job marks whether a restart is needed")
osr.write_text("ID=ubuntu\nID_LIKE=debian\n")
rc, out, runs = helper("query", "list")
check(rc == 2 and "usage" in out, "query does not exist on Debian")
sudoers = Path("packaging/files/usr/share/adminpanel/sudoers/adminpanel-apt").read_text()
check("/usr/local/sbin/adminpanel-apt query *" in sudoers, "the panel may run queries")
setup = Path("packaging/files/usr/sbin/adminpanel-setup").read_text()
check("adminpanel-apt update, /usr/local/sbin/adminpanel-apt upgrade\\n" in setup, "another panel still gets update and upgrade only")

# ---- 4. the routes on Fedora
import osfamily, updates, packages, reboot
osfamily._cache.clear()
fed = Path(d) / "os-fedora"; fed.write_text("ID=fedora\n")
real_family = osfamily.family
osfamily.family = lambda path=None: "fedora"
asked = []
def fake_query(*a, timeout=180):
    asked.append(a)
    if a[0] == "list":
        return {"packages": [{"name": "curl", "suite": "updates", "new": "2", "old": "1", "security": True}], "cache_age": 60, "error": ""}
    if a[0] == "search":
        return {"results": [{"name": "htop", "summary": "viewer"}, {"name": "bad name", "summary": "x"}], "error": "", "capped": False}
    if a[0] == "plan":
        return {"add": ["htop"], "remove": [], "size": "Installed size: 1 M", "error": "" if a[2] == "htop" else "dnf cannot install it"}
updates.query = fake_query
reboot.FLAG = Path(d) / "none"
reboot.BOOT = Path(tempfile.mkdtemp())
(reboot.BOOT / "vmlinuz-6.17.7-300.fc43.x86_64").write_text("")
(reboot.BOOT / "vmlinuz-0-rescue-0123abcd").write_text("")
reboot.release = lambda: "6.17.7-300.fc43.x86_64"
o = updates.overview(user="kofi")
check(o["tool"] == "dnf" and o["packages"][0]["name"] == "curl" and o["cache_age"] == 60 and o["reboot_required"] is False, f"overview on Fedora {o}")
(reboot.BOOT / "vmlinuz-6.17.9-300.fc44.x86_64").write_text("")
check(reboot.required() is True, "a newer kernel (even from the next Fedora release) means a restart")
i = reboot.info()
check(i["required"] and i["packages"] == ["kernel"] and i["newest_kernel"] == "6.17.9-300.fc44.x86_64", f"reboot info {i}")
check(updates.overview(user="kofi")["reboot_required"] is True, "the updates page says so")
rpmq = bin_ / "rpmqa"
rpmq.write_text("#!/bin/sh\nprintf 'htop\\t0:3.3-1.fc43\\tviewer\\nsudo\\t0:1.9-1\\tsudo\\ngpg-pubkey\\t0:a-b\\tkey\\nperl-Foo_Bar\\t1:2-3\\tperl\\n'\n")
rpmq.chmod(0o755)
packages.RPM = str(rpmq)
m = packages.installed_map()
check(set(m) == {"htop", "sudo", "perl-Foo_Bar"} and m["perl-Foo_Bar"]["version"] == "1:2-3" and m["htop"]["version"] == "3.3-1.fc43", f"installed from rpm {sorted(m)}")
inst = {x["name"]: x for x in packages.installed(user="kofi")["packages"]}
check(inst["sudo"]["locked"] and not inst["htop"]["locked"], "protected packages show as locked")
s = packages.search("htop", user="kofi")
check(s["results"] == [{"name": "htop", "summary": "viewer", "installed": True, "version": "3.3-1.fc43"}], f"search through the helper {s}")
p = packages.plan("install", "htop", user="kofi")
check(p == {"action": "install", "name": "htop", "add": ["htop"], "remove": [], "size": "Installed size: 1 M"}, f"plan through the helper {p}")
from fastapi import HTTPException
try:
    packages.plan("install", "nosuch", user="kofi"); check(False, "an error from dnf is a 400")
except HTTPException as e:
    check(e.status_code == 400 and "cannot" in e.detail, "an error from dnf is a 400")
check(packages.valid_name("Perl_Thing") and not packages.valid_name("-x"), "rpm names on Fedora")
osfamily.family = lambda path=None: "debian"
check(not packages.valid_name("Perl_Thing") and packages.valid_name("libc6"), "Debian names as before")
check(updates.tool() == "apt" and reboot.required() is False, "Debian: no flag, no restart, whatever /boot has")
osfamily.family = lambda path=None: "fedora"
L = osfamily.later("fedora")
check(not {"/updates.html", "/packages.html", "/schedule.html"} & set(L) and L.get("/freespace.html") == "7.3.1", f"pages shown on Fedora {L}")

# ---- 5. who holds the rpm database
import aptbusy
lk = Path(tempfile.mkdtemp()) / ".rpm.lock"; lk.write_text("")
aptbusy.RPM_LOCKS = {str(lk): "rpm database"}
aptbusy._fedora = lambda: True
HZ = os.sysconf("SC_CLK_TCK")
def make(procs, locks=()):
    p = Path(tempfile.mkdtemp())
    (p / "uptime").write_text("1000.0 0.0\n")
    for pid, x in procs.items():
        dd = p / str(pid); dd.mkdir()
        f = [x.get("state", "S"), x.get("ppid", 1), x.get("pgrp", pid), 1, x.get("tty", 0), x.get("tpgid", -1)] + [0] * 13 + [int(940 * HZ)] + [0] * 5
        (dd / "stat").write_text(f"{pid} ({x['comm']}) " + " ".join(str(v) for v in f) + "\n")
        (dd / "status").write_text("Uid:\t0\t0\t0\t0\n")
        (dd / "cmdline").write_bytes((x["comm"] + "\0").encode())
        (dd / "cgroup").write_text(x.get("cgroup", "0::/user.slice") + "\n")
    st_ = os.stat(lk)
    (p / "locks").write_text("".join(f"1: POSIX  ADVISORY  WRITE {pid} {os.major(st_.st_dev):02x}:{os.minor(st_.st_dev):02x}:{st_.st_ino} 0 EOF\n" for pid in locks))
    aptbusy.PROC = p
    return aptbusy.scan()
pts = (136 << 8) | 3
r = make({1: dict(comm="systemd"), 10: dict(comm="bash", tty=pts, tpgid=11), 11: dict(comm="dnf", ppid=10, tty=pts, tpgid=11, pgrp=11)})
check(len(r) == 1 and r[0]["program"] == "dnf" and r[0]["kind"] == "waiting" and r[0]["tty"] == "pts/3", f"dnf waiting for an answer {r}")
r = make({1: dict(comm="systemd"), 11: dict(comm="dnf5", ppid=1)}, locks=[11])
check(len(r) == 1 and r[0]["kind"] == "installing" and r[0]["locks"] == ["rpm database"], f"dnf holding the rpm lock is installing {r}")
r = make({1: dict(comm="systemd"), 12: dict(comm="dnf-automatic", ppid=1, cgroup="0::/system.slice/dnf-automatic.service")})
check(len(r) == 1 and r[0]["kind"] == "automatic", "dnf-automatic is automatic updates")
r = make({1: dict(comm="systemd"), 13: dict(comm="dnf", ppid=1, cgroup="0::/system.slice/adminpanel-apt-job.service")})
check(r[0]["kind"] == "panel", "the panel's own job")
r = make({1: dict(comm="systemd"), 14: dict(comm="apt", ppid=1)})
check(r == [], "apt is not looked for on Fedora")
import actions
check({"dnf", "dnf5", "rpm"} <= actions.BUSY, "a reboot from another panel waits for dnf too")
osfamily.family = real_family

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
