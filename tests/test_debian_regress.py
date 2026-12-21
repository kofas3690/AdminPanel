"""7.9.6, from a regression round on Ubuntu 24.04 (a minimal install, without IPv6): the list age without Ubuntu's
update-notifier stamp, the apt plan's size, setup's hint when another site listens on [::], and systemd-networkd's
"netdev could not be created" in the VPN's error."""
import io, json, os, subprocess, sys, tempfile, time
from pathlib import Path
d = Path(tempfile.mkdtemp()); os.environ["ADMINPANEL_DATA"] = str(d)
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

# 1. the package lists' age, with only the panel's own apt hook (Debian, minimal Ubuntu)
hook = Path("packaging/files/etc/apt/apt.conf.d/15adminpanel-update-stamp").read_text()
check('APT::Update::Post-Invoke-Success {"umask 022; touch /var/lib/adminpanel/apt-update-stamp' in hook and "chmod 644" in hook,
      "the .deb ships an apt hook that stamps a successful update, root-writable only")
post = Path("packaging/debian/postinst").read_text()
check('if [ -n "$2" ]; then' in post and "adminpanel: updated. To check it:  sudo adminpanel-selfcheck" in post,
      "an upgrade of the .deb does not say to run setup again")
build = Path("packaging/build.sh").read_text()
check('"$PKG/etc/apt/apt.conf.d/15adminpanel-update-stamp"' in build and "/etc/apt/apt.conf.d/15adminpanel-update-stamp" in [l for l in build.splitlines() if 'DEBIAN/conffiles"' in l][0],
      "installed, and kept as a conffile")
check('rm -rf "$TREE/etc/apt"' in Path("packaging/rpm/build-rpm.sh").read_text(), "not in the .rpm")
import updates
ubuntu, ours = d / "update-success-stamp", d / "apt-update-stamp"
updates.STAMPS = (ubuntu, ours)
updates.tool = lambda: "apt"
real_run = subprocess.run
def fake_list(args, **kw):
    if args[:2] == ["/usr/bin/apt", "list"]:
        return subprocess.CompletedProcess(args, 0, "Listing...\n", "")
    return real_run(args, **kw)
updates.subprocess.run = fake_list
check(updates.upgradable()[1] is None, "no stamp at all: the age is unknown, as before")
ours.write_text(""); os.utime(ours, (time.time() - 120, time.time() - 120))
check(110 <= updates.upgradable()[1] <= 130, f"only the panel's stamp (Debian): its age {updates.upgradable()[1]}")
ubuntu.write_text(""); os.utime(ubuntu, (time.time() - 3600, time.time() - 3600))
check(110 <= updates.upgradable()[1] <= 130, "both: the newer one counts")
updates.subprocess.run = real_run

# 2. the apt plan's size: apt-get -s never prints it, --assume-no does
import packages
SIM = ("NOTE: This is only a simulation!\nInst libnl-3-200 (3.7.0-0.3build1.1 Ubuntu:24.04/noble [amd64])\n"
       "Inst htop (3.3.0-4build1 Ubuntu:24.04/noble [amd64])\nConf htop (3.3.0-4build1 Ubuntu:24.04/noble [amd64])\n")
ASK = "Need to get 172 kB of archives.\nAfter this operation, 449 kB of additional disk space will be used.\nAbort.\n"
asked = []
def fake_run(args, timeout=60):
    asked.append(args)
    if "-s" in args:
        return subprocess.CompletedProcess(args, 0, SIM, "")
    if "--assume-no" in args:
        return subprocess.CompletedProcess(args, 1, ASK, "")
    return subprocess.CompletedProcess(args, 0, "", "")
packages.run = fake_run
packages.updates.tool = lambda: "apt"
p = packages.plan("install", "htop", user="boss")
check(p.get("add") == ["libnl-3-200", "htop"] and p.get("size") == "After this operation, 449 kB of additional disk space will be used.",
      f"the plan has the packages and the size {p}")
ask = [a for a in asked if "--assume-no" in a]
check(ask and "-o" in ask[0] and "Debug::NoLocking=1" in ask[0] and ask[0][-2:] == ["--", "htop"], f"read with --assume-no, without the lock {ask}")

# 3. setup: a server without IPv6, where another site listens on [::]
setup = Path("packaging/files/usr/sbin/adminpanel-setup").read_text()
part = setup[setup.index("# 7.9.6: a server without IPv6"):setup.index('die "the web server rejected the configuration')]
check("Address family not supported" in part and "/proc/net/if_inet6" in part and "listens on an IPv6 address" in part,
      "setup names the site that listens on [::] when the server has no IPv6")
check("|| true); v6=${v6% }" in part, "and survives set -e and pipefail when a folder has no files")
root = d / "nginx"; (root / "sites-enabled").mkdir(parents=True); (root / "conf.d").mkdir()
(root / "sites-enabled" / "default").write_text("server {\n\tlisten 80 default_server;\n\tlisten [::]:80 default_server;\n}\n")
(root / "sites-enabled" / "other").write_text("server { listen 81; }\n")
line = [l for l in part.splitlines() if "v6=$(grep" in l][0].strip().replace("/etc/nginx", str(root))
out = subprocess.run(["bash", "-c", "set -euo pipefail; " + line + '; echo "[$v6]"'], capture_output=True, text=True)
check(out.stdout.strip() == f"[{root}/sites-enabled/default]", f"finds exactly the file with [::], with no stray space {out.stdout!r} {out.stderr!r}")

# 4. the VPN: systemd-networkd's "netdev could not be created" is quoted, and the module is still named
def load(path):
    ns = {"__name__": "helper"}
    exec(compile(Path(path).read_text().rsplit("\nmain()", 1)[0], path, "exec"), ns)
    return ns
net = load("packaging/live/sbin/adminpanel-net")
net["run"] = lambda *a: subprocess.CompletedProcess(a, 0, "adminvpn: netdev could not be created: Operation not supported\n", "")
why = net["networkd_reason"]({"adminvpn"})
check(why == "adminvpn: netdev could not be created: Operation not supported", f"Ubuntu's networkd words are found {why!r}")
src = Path("packaging/live/sbin/adminpanel-net").read_text()
check('if wgmiss and (not why or "not supported" in why.lower()) else ""' in src, "with 'not supported', the module hint is added too")

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
