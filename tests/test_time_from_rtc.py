"""6.68.1: the panel's service runs with ProtectClock=yes, so the time helper sets the clock from the hardware clock
through systemd-run (outside those limits); and a restart of the panel no longer waits 90 seconds for open pages."""
import os, re, sys, types
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

src = open("packaging/live/sbin/adminpanel-time").read()
assert src.rstrip().endswith("main()")
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-time", "exec"), H)
calls = []
STATE = {"show": "NTP=yes\nNTPSynchronized=no\n", "hw": "2026-11-30 20:51:39.123456+00:00", "systemd": True}
def fake_run(args):
    calls.append(args)
    if args[0] == H["TIMEDATECTL"]:
        return STATE["show"]
    if args == [H["HWCLOCK"], "--get"]:
        return STATE["hw"]
    return ""
H["run"] = fake_run
real_exists, real_isdir = os.path.exists, os.path.isdir
H["os"] = types.SimpleNamespace(path=types.SimpleNamespace(
    exists=lambda p: True if p in (H["HWCLOCK"], H["SYSTEMD_RUN"]) else real_exists(p),
    isdir=lambda p: STATE["systemd"] if p == "/run/systemd/system" else real_isdir(p)), getpid=lambda: 4242)
class Died(Exception):
    pass
def die(msg, code=2):
    raise Died(msg)
H["die"] = die

H["cmd_from_rtc"]()
last = calls[-1]
check(last[:5] == [H["SYSTEMD_RUN"], "--wait", "--pipe", "--quiet", "--collect"] and last[-2:] == [H["HWCLOCK"], "--hctosys"]
      and "--unit=adminpanel-hctosys-4242" in last, f"the clock is set by a systemd job of its own: {last}")
check(sum(1 for c in calls if c[-1] == "--hctosys") == 1, "set once")
STATE["systemd"] = False; calls.clear()
H["cmd_from_rtc"]()
check(calls[-1] == [H["HWCLOCK"], "--hctosys"], f"without systemd (a container): hwclock directly: {calls[-1]}")
STATE["systemd"] = True
for show, hw, why in (("NTPSynchronized=yes\n", STATE["hw"], "synchronized"), (STATE["show"], "1999-01-01 00:00:00", "plausible")):
    calls.clear(); STATE["show"], STATE["hw"] = show, hw
    try:
        H["cmd_from_rtc"](); ok = False
    except Died as e:
        ok = why in str(e)
    check(ok and not any(c[-1] == "--hctosys" for c in calls), f"refused ({why}) before anything runs: {calls}")

unit = open("packaging/files/usr/lib/systemd/system/adminpanel.service").read()
exec_line = [l for l in unit.splitlines() if l.startswith("ExecStart=")][0]
check("--timeout-graceful-shutdown 5" in exec_line and re.search(r"^TimeoutStopSec=20$", unit, re.M) and "ProtectClock=yes" in unit,
      "open pages get 5 seconds, systemd stops it within 20, the clock stays protected")
sc = open("packaging/files/usr/sbin/adminpanel-selfcheck").read()
check("if [ -f /etc/systemd/system/adminpanel.service ]" in sc and "overrides the package's own unit" in sc, "the self-check names a hand-made unit in /etc")
print("\n".join(fails) if fails else "from-rtc and stop timeout ok")
sys.exit(1 if fails else 0)
