"""7.9.60: needrestart leaves the panel alone. After an install apt runs needrestart, which restarted adminpanel.service
at once and closed the panel's Terminal page while the apt run in it was still going. The package's own restart, after
apt has finished (7.9.56), is the one that counts. The rule is read here with perl, as needrestart reads it."""
import os, shutil, subprocess
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

CONF = "packaging/files/etc/needrestart/conf.d/adminpanel.conf"
check(os.path.exists(CONF), "the rule is in the package's files")
if shutil.which("perl"):
    # needrestart: it loads conf.d files with do, then matches each service against the keys of override_rc
    code = ('%nrconf=(); $nrconf{override_rc}={qr(^dbus)=>0}; do $ARGV[0]; die $@ if $@;'
            'for my $u (@ARGV[1..$#ARGV]) { my $r = 1; for my $re (keys %{$nrconf{override_rc}}) { if ($u =~ /$re/) { $r = $nrconf{override_rc}{$re}; last } } print "$u=$r\\n" }')
    out = subprocess.run(["perl", "-e", code, "./" + CONF, "adminpanel.service", "adminpanel-ctrstats.service", "nginx.service", "dbus.service"],
                         capture_output=True, text=True)
    got = dict(l.split("=") for l in out.stdout.split())
    check(out.returncode == 0, f"perl reads it: {out.stderr.strip()}")
    check(got.get("adminpanel.service") == "0", "needrestart does not restart the panel")
    check(got.get("adminpanel-ctrstats.service") == "1" and got.get("nginx.service") == "1", "and still restarts everything else")
    check(got.get("dbus.service") == "0", "needrestart's own rules stay")
build = open("packaging/build.sh").read()
check('install -D -m 644 "$FILES/etc/needrestart/conf.d/adminpanel.conf" "$PKG/etc/needrestart/conf.d/adminpanel.conf"' in build, "the .deb installs it")
check("/etc/needrestart/conf.d/adminpanel.conf" in build.split("DEBIAN/conffiles")[0].splitlines()[-1], "a conffile: a change you make to it is kept")
check('rm -rf "$TREE/etc/needrestart"' in open("packaging/rpm/build-rpm.sh").read(), "not in the RPM (Fedora has no needrestart)")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
