"""7.9.55: every root helper is packaged. 7.9.48 shipped the Hang guard's sudo rule without its helper (it was not in
packaging/build.sh's HELPERS), so the page said "command not found". These checks would have caught it: every helper a
sudo rule names is built into the package, every helper is in the self-check's list, and every sudo rule is checked by
the self-check and removed by postrm."""
import glob, os, re, sys
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

build = open("packaging/build.sh").read()
helpers = set(re.search(r"HELPERS=\(([^)]*)\)", build).group(1).split())
rules = {os.path.basename(f): open(f).read() for f in glob.glob("packaging/files/usr/share/adminpanel/sudoers/*")}
named = {h for t in rules.values() for h in re.findall(r"/usr/local/sbin/adminpanel-([a-z0-9-]+)", t)}
check(not named - helpers, f"every helper a sudo rule names is built into the package: missing {sorted(named - helpers)}")
check(all(os.path.exists(f"packaging/live/sbin/adminpanel-{h}") for h in helpers), "every listed helper exists")
sc = open("packaging/files/usr/sbin/adminpanel-selfcheck").read()
lists = re.findall(r"^\s*for [nh] in ([^;]+); do", sc, re.M)
rule_list = set(next(l for l in lists if "adminpanel-apt" in l).split())
helper_list = set(next(l for l in lists if l.strip().startswith("apt ")).split())
check(not set(rules) - rule_list, f"the self-check looks for every sudo rule: missing {sorted(set(rules) - rule_list)}")
check(not helpers - helper_list, f"the self-check checks every helper's owner and mode: missing {sorted(helpers - helper_list)}")
postrm = open("packaging/debian/postrm").read()
rm_list = set(re.search(r"for n in ([^;]+); do\s+rm -f \"/etc/sudoers.d/\$n\"", postrm).group(1).split())
check(not set(rules) - rm_list, f"removing the package removes every sudo rule: missing {sorted(set(rules) - rm_list)}")
check("hangguard" in helpers and 'smoke "hang guard helper"' in sc, "the Hang guard helper: packaged and smoke-tested")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
