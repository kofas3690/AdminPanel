"""Clock watch (6.65.0): clockhealth.py on made-up timedatectl, systemctl and chronyc answers; the alert, the phone
event type, the self-check line, the Date & time page and the root helper's new commands."""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.getcwd())
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
import clockhealth as C

fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

def fake(show, svc="chrony", sources=""):
    def run(args, timeout=8):
        if args[0] == C.TIMEDATECTL:
            return (0, show) if show is not None else (None, "")
        if args[0] == C.SYSTEMCTL:
            return 0, ("active\n" if args[2] == svc + ".service" else "inactive\n")
        if args[0] == C.CHRONYC:
            return 0, sources
        return None, ""
    C._run = run
    C._first_unsynced[0] = None

def show(synced="no", ntp="yes", t="Mon 2026-11-30 15:46:07 GMT", rtc="Mon 2026-11-30 20:51:39 GMT", local="no"):
    return f"Timezone=Africa/Accra\nLocalRTC={local}\nCanNTP=yes\nNTP={ntp}\nNTPSynchronized={synced}\nTimeUSec={t}\nRTCTimeUSec={rtc}\n"
BAD = "^,?,1.2.3.4,0,6,377,0,0,0,0\n" * 5
GOOD = "^,*,1.2.3.4,2,6,377,0,0.001,0.001,0.01\n" + "^,?,5.6.7.8,0,6,377,0,0,0,0\n"

# today's case: 5 hours slow, not synchronized, chrony reaches no usable server
fake(show(), sources=BAD)
i = C.info()
check(i["problem"] == "far" and i["rtc_offset"] == -(5 * 3600 + 5 * 60 + 32) and "5.1 hours behind the hardware clock" in i["title"], f"5 hours slow: far: {i}")
check("hwclock --hctosys" in i["hint"] and "Sign-in codes fail" in i["hint"] and i["sources"] == {"usable": 0, "total": 5}, f"the hint: {i['hint']}")
check(C.line(i).startswith("WARN The clock is 5.1 hours behind"), f"the self-check line: {C.line(i)}")
# synchronized: nothing to say, even with a hardware clock that is off
fake(show(synced="yes"), sources=GOOD)
i = C.info()
check(i["problem"] == "" and C.line(i) == "OK the clock is synchronized (chrony)", f"synchronized: fine: {i} {C.line(i)}")
# network time off
fake(show(ntp="no", t="Mon 2026-11-30 20:51:39 GMT"), svc="none")
i = C.info()
check(i["problem"] == "off" and "set-ntp true" in i["hint"], f"network time off: {i}")
# on, not synchronized, close to the hardware clock: only after 30 minutes, with the chrony hint
fake(show(t="Mon 2026-11-30 20:51:40 GMT"), sources=BAD)
i = C.info(now=1000)
check(i["problem"] == "" and C.line(i).startswith("WARN the clock is not synchronized: chrony reaches none of its 5"), f"not yet 30 minutes: no alert, but the self-check warns: {C.line(i)}")
i = C.info(now=1000 + 1799)
check(i["problem"] == "", "29 minutes 59: still nothing")
i = C.info(now=1000 + 1800)
check(i["problem"] == "unsynced" and "TCP port 4460" in i["hint"] and "chronyc sources" in i["hint"], f"30 minutes: unsynced, with the chrony hint: {i}")
fake(show(t="Mon 2026-11-30 20:51:40 GMT"), svc="systemd-timesyncd")
C.info(now=0); i = C.info(now=1800)
check(i["problem"] == "unsynced" and "systemctl restart systemd-timesyncd" in i["hint"], f"with systemd-timesyncd: {i['hint']}")
fake(show(t="Mon 2026-11-30 20:51:40 GMT"), sources=GOOD)
i = C.info(now=1000)
check(C.line(i).startswith("OK network time is on; the clock is not synchronized yet"), "usable servers, not yet synchronized: fine for now")
# a hardware clock kept in local time is not compared
fake(show(local="yes"), sources=BAD)
check(C.info()["rtc_offset"] is None and C.info()["problem"] != "far", "LocalRTC=yes: no comparison")
# no timedatectl (a container)
fake(None)
i = C.info()
check(i["available"] is False and i["problem"] == "" and C.line(i).startswith("SKIP"), f"no timedatectl: nothing: {i}")
check("fastapi" not in open("clockhealth.py").read(), "clockhealth.py uses only the standard library")

# the alert and the phone event type
import alerts, mobileevents
fake(show(), sources=BAD)
a = alerts.clock_alerts({})
check(len(a) == 1 and a[0]["id"] == "clock-far" and a[0]["kind"] == "clock" and a[0]["link"] == "/clock.html", f"the alert: {a}")
check(mobileevents.classify(a[0])[0] == "clock_wrong" and mobileevents.classify({"kind": "clock", "id": "clock-off"})[0] == "clock_ntp_off"
      and mobileevents.classify({"kind": "clock", "id": "clock-unsynced"})[0] == "clock_unsynced", "the phone event types")
fake(show(synced="yes"))
check(alerts.clock_alerts({}) == [], "synchronized: no alert")

# the routes: fixing goes through the root helper, and is refused to viewers as every clock change is
import clock, roles
paths = {(m, r.path) for r in clock.router.routes for m in r.methods}
check(("POST", "/api/clock/resync") in paths and ("POST", "/api/clock/from-rtc") in paths, f"the two routes: {sorted(paths)}")
check(roles.decide("viewer", "POST", "/api/clock/resync") and roles.decide("operator", "POST", "/api/clock/from-rtc") is None, "viewers may not; operators may")
check("clockhealth.info()" in open("clock.py").read(), "the Date & time status carries the health")

# the page, the helper, sudo, the self-check, the package
js = open("static/page/clock.js").read()
check("/api/clock/resync" in js and "/api/clock/from-rtc" in js and "innerHTML" not in js, "the Date & time page has the two buttons, text only")
helper = open("packaging/live/sbin/adminpanel-time").read()
check('if a == ["resync"]' in helper and 'if a == ["from-rtc"]' in helper and "NTPSynchronized=yes" in helper and "2024 <= int(m.group(1)) <= 2100" in helper,
      "the helper: resync, and from-rtc only while not synchronized and to a plausible date")
sud = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-time").read()
check("adminpanel-time resync," in sud and "adminpanel-time from-rtc," in sud, "sudo allows exactly those two")
vis = "/usr/sbin/visudo" if os.path.exists("/usr/sbin/visudo") else None
if vis:
    check(subprocess.run([vis, "-cf", "packaging/files/usr/share/adminpanel/sudoers/adminpanel-time"], capture_output=True).returncode == 0, "the sudo rule parses")
sc = open("packaging/files/usr/sbin/adminpanel-selfcheck").read()
check("python3 -I /opt/adminpanel/clockhealth.py" in sc and "hwclock:" in sc, "the self-check uses it, and names hwclock")
b = open("packaging/build.sh").read()
check("clockhealth" in b.split("MODULES=(")[1].split(")")[0] and "util-linux-extra" in b, "packaged; util-linux-extra recommended (hwclock)")
print("\n".join(fails) if fails else "clock watch ok")
sys.exit(1 if fails else 0)
