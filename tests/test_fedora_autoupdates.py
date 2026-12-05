"""Automatic updates and the Security check on Fedora and the RHEL family (7.5.0): the panel's own daily timer for
`dnf upgrade --security` (fixed unit files, on and off, the journal as the last run, dnf-automatic noticed); the
security check's firewalld, SELinux and automatic-update items; and Debian's paths untouched."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
d = Path(tempfile.mkdtemp()); os.environ["ADMINPANEL_DATA"] = str(d)
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

osr = d / "os-release"; osr.write_text('ID="rocky"\nID_LIKE="rhel centos fedora"\n')
units = d / "units"; units.mkdir()
log = d / "systemctl.log"
enabled = d / "enabled"; enabled.write_text("")
sysctl = d / "systemctl"
sysctl.write_text(f'''#!/bin/sh
echo "$*" >> {log}
case "$1" in
  is-enabled) grep -qx "$2" {enabled} && echo enabled || echo disabled ;;
  enable) echo "$3" >> {enabled} ;;
  disable) grep -vx "$3" {enabled} > {enabled}.n; mv {enabled}.n {enabled} ;;
esac
exit 0
''')
sysctl.chmod(0o755)
jr = d / "journalctl"; jr.write_text("#!/bin/sh\necho '2026-12-05T06:31:02+00:00 rocky dnf[811]: Nothing to do.'\nprintf 'bad\\033[31m\\n'\n"); jr.chmod(0o755)
dnf = d / "dnf"; dnf.write_text("#!/bin/sh\n"); dnf.chmod(0o755)
src = Path("packaging/live/sbin/adminpanel-autoupd").read_text()
h = d / "adminpanel-autoupd"
h.write_text(src.replace('OS_RELEASE = "/etc/os-release"', f'OS_RELEASE = "{osr}"').replace('UNIT_DIR = "/etc/systemd/system"', f'UNIT_DIR = "{units}"')
                .replace('SYSTEMCTL = "/usr/bin/systemctl"', f'SYSTEMCTL = "{sysctl}"').replace('JOURNALCTL = "/usr/bin/journalctl"', f'JOURNALCTL = "{jr}"')
                .replace('DNF = "/usr/bin/dnf"', f'DNF = "{dnf}"'))
def helper(*a):
    r = subprocess.run([sys.executable, "-I", str(h), *a], capture_output=True, text=True, timeout=30)
    return r.returncode, r.stdout, r.stderr

rc, out, err = helper("status")
s = json.loads(out)
check(rc == 0 and s["tool"] == "dnf" and s["installed"] and s["enabled"] is False and s["timer"] == "disabled" and s["also_on"] == [], f"off at first {s}")
check("Nothing to do." in s["log"] and "\x1b" not in s["log"], "the last run comes from the journal, without control characters")
rc, out, err = helper("set", "on")
svc = (units / "adminpanel-autoupdate.service").read_text()
tmr = (units / "adminpanel-autoupdate.timer").read_text()
check(rc == 0 and out.strip() == "ok", f"on: {err}")
check("ExecStart=/usr/bin/dnf -y upgrade --security\n" in svc and "ExecStartPost=-/usr/bin/python3 -I /opt/adminpanel/dnfquery.py mark-reboot" in svc, "the service upgrades security fixes only, then marks a needed restart")
check("OnCalendar=*-*-* 06:00" in tmr and "Persistent=true" in tmr and "RandomizedDelaySec=1h" in tmr, "daily, 6:00 to 7:00, caught up after downtime")
check(oct((units / "adminpanel-autoupdate.service").stat().st_mode & 0o777) == "0o644", "unit files are 644")
L = log.read_text()
check("daemon-reload" in L and "enable --now adminpanel-autoupdate.timer" in L, "systemd reloads and starts the timer")
s = json.loads(helper("status")[1])
check(s["enabled"] and s["timer"] == "enabled", "on")
rc, out, err = helper("set", "off")
s = json.loads(helper("status")[1])
check(rc == 0 and not s["enabled"] and "disable --now adminpanel-autoupdate.timer" in log.read_text(), "off")
enabled.write_text("dnf5-automatic.timer\n")
s = json.loads(helper("status")[1])
check(s["also_on"] == ["dnf5-automatic.timer"], "dnf-automatic's own timer is noticed")
rc, out, err = helper("set", "maybe")
check(rc == 2, "only on and off")
check("SERVICE_TEXT" in src and "%" not in src.split("SERVICE_TEXT = ")[1].split('"""')[1], "nothing from the caller goes into the unit files")
osr.write_text("ID=ubuntu\nID_LIKE=debian\n")
s = json.loads(helper("status")[1])
check(s["tool"] == "apt" and s["program"] == "unattended-upgrades", "Debian: unattended-upgrades, as before")

# ---- the security check
osr.write_text('ID=fedora\n')
ns = {"__name__": "audit"}
code = Path("packaging/live/sbin/adminpanel-audit").read_text().rsplit("\nmain()", 1)[0]
exec(compile(code, "adminpanel-audit", "exec"), ns)
ns["OS_RELEASE"] = str(osr)
answers = {}
def fake_run(*a, timeout=15):
    k = tuple(a)
    rc, out = answers.get(k, (1, ""))
    return subprocess.CompletedProcess(a, rc, out, "")
ns["run"] = fake_run
answers[(ns["FIREWALL_CMD"], "--state")] = (0, "running\n")
check(ns["check_firewall"]()["status"] == "ok" and "firewalld" in ns["check_firewall"]()["detail"], "firewalld running: ok")
answers[(ns["FIREWALL_CMD"], "--state")] = (252, "not running\n")
check(ns["check_firewall"]()["status"] == "fail", "firewalld stopped: fail")
for mode, want in (("Enforcing", "ok"), ("Permissive", "warn"), ("Disabled", "fail")):
    answers[(ns["GETENFORCE"],)] = (0, mode + "\n")
    check(ns["check_selinux"]()["status"] == want, f"SELinux {mode}: {want}")
answers[(ns["SYSTEMCTL"], "is-enabled", "adminpanel-autoupdate.timer")] = (0, "enabled\n")
check(ns["check_autoupdates"]()["status"] == "ok", "the panel's timer on: ok")
answers[(ns["SYSTEMCTL"], "is-enabled", "adminpanel-autoupdate.timer")] = (1, "disabled\n")
check(ns["check_autoupdates"]()["status"] == "warn", "off: warn")
answers[(ns["SYSTEMCTL"], "is-enabled", "dnf-automatic-install.timer")] = (0, "enabled\n")
check(ns["check_autoupdates"]()["status"] == "ok" and "automatic.conf" in ns["check_autoupdates"]()["detail"], "dnf-automatic counts too")
check(ns["check_selinux"] in ns["CHECKS"], "SELinux is in the list")
osr.write_text("ID=ubuntu\nID_LIKE=debian\n")
check(ns["check_selinux"]() is None, "and left out on Debian")
answers[(ns["UFW"], "status")] = (0, "Status: active\n")
check(ns["check_firewall"]()["detail"] == "The firewall is on.", "Debian's firewall check as before")

import osfamily, aptbusy
check(not {"/autoupdates.html", "/seccheck.html"} & set(osfamily.later("fedora")), "both pages shown on Fedora")
check('"adminpanel-autoupdate" in cgroup' in Path("aptbusy.py").read_text(), "the busy detector calls the timer's run automatic updates")
pre = Path("packaging/rpm/preun.sh").read_text()
check("disable --now adminpanel-autoupdate.timer" in pre and "rm -f /etc/systemd/system/adminpanel-autoupdate.timer" in pre, "removing the .rpm removes the timer")

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
