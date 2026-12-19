"""7.9.48: the Hang guard page. The root helper (adminpanel-hangguard) keeps the journal across restarts, turns earlyoom
on and off, and says how the last boot ended, against stand-ins for journalctl and systemctl; the panel module adds
restarting after a kernel crash (through the Kernel settings helper), an alert after a boot that ended without
shutting down, and the page."""
import json, os, sys, tempfile, time, subprocess
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

# ---- the helper, with its files in a temporary folder and journalctl and systemctl replaced
root = tempfile.mkdtemp()
src = open("packaging/live/sbin/adminpanel-hangguard").read()
ns = {"__name__": "helper"}
exec(compile(src, "adminpanel-hangguard", "exec"), ns)
P = lambda p: os.path.join(root, p.lstrip("/"))
for k in ("JOURNALD_MAIN", "JOURNAL_CONF", "JOURNAL_DIR", "EARLYOOM_DROPIN", "STATE", "MEMINFO", "UPTIME", "WATCHDOG"):
    ns[k] = P(ns[k])
ns["EARLYOOM_BINS"] = (P("/usr/bin/earlyoom"),)
ns["SYSTEM_CONF_DIRS"] = (P("/etc/systemd/system.conf"), P("/etc/systemd/system.conf.d"))
os.makedirs(P("/proc"), exist_ok=True); os.makedirs(P("/dev"), exist_ok=True)
open(ns["MEMINFO"], "w").write("MemTotal:         962000 kB\nSwapTotal:       1048572 kB\n")
open(ns["UPTIME"], "w").write("3600.5 7000.1\n")

now = int(time.time())
J = {"boots": [(-1, "a" * 32), (0, "b" * 32)], "prev_tail": [], "signs": [], "earlyoom": []}
calls = []
def jline(t, m, ident="kernel"):
    return json.dumps({"__REALTIME_TIMESTAMP": str(t * 1_000_000), "MESSAGE": m, "SYSLOG_IDENTIFIER": ident})
def fake_run(*args, timeout=60):
    args = list(args); calls.append(args)
    out, rc = "", 0
    if args[0] == ns["JOURNALCTL"]:
        if "--list-boots" in args:
            out = "\n".join(f"{i:>3} {b} Fri 2026-12-18 08:00:00 UTC Fri 2026-12-18 19:00:00 UTC" for i, b in J["boots"])
        elif "--disk-usage" in args:
            out = "Archived and active journals take up 24.0M in the file system."
        elif any(a.startswith("--grep=") for a in args):
            out = "\n".join(jline(t, m) for t, m in J["signs"])
        elif "-t" in args and "earlyoom" in args:
            out = "\n".join(jline(t, m, "earlyoom") for t, m in J["earlyoom"])
        elif any(a.startswith("--boot=") for a in args):
            out = "\n".join(jline(t, m, i) for t, m, i in J["prev_tail"])
    elif args[0] == ns["SYSTEMCTL"]:
        if args[1] == "is-active":
            out = J.get("active", "inactive")
        elif args[1] == "is-enabled":
            out = J.get("enabled", "disabled")
        elif args[1] in ("enable", "restart") and J.get("fail_start"):
            rc = 1
    return subprocess.CompletedProcess(args, rc, out, "Job failed" if rc else "")
ns["run"] = fake_run
ns["first_time"] = lambda boot: now - 86400

def helper(*argv):
    import io, contextlib
    out, err = io.StringIO(), io.StringIO()
    sys.argv = ["adminpanel-hangguard", *argv]
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            ns["main"]()
        except SystemExit as e:
            code = e.code or 0
    return code, out.getvalue(), err.getvalue().strip()

# a boot that ended by shutting down
J["prev_tail"] = [(now - 4000, "Stopped target Graphical Interface.", "systemd"), (now - 3700, "Journal stopped", "systemd-journald")]
lb = ns["last_boot"]()
check(lb["known"] and lb["clean"] and lb["end"] == now - 3700 and lb["start"] == now - 86400 and lb["boots"] == 2, f"a clean shutdown: {lb}")
# one that stopped: out of memory, then nothing
J["prev_tail"] = [(now - 4000, "nginx: worker started", "nginx"), (now - 3800, "Started session 12 of user admin.", "systemd-logind")]
J["signs"] = [(now - 3900, "Out of memory: Killed process 812 (python3) total-vm:812000kB"), (now - 3850, "watchdog: BUG: soft lockup - CPU#0 stuck for 22s! [kswapd0:41]")]
J["earlyoom"] = [(now - 3950, "low memory! at or below SIGTERM limits: mem 9.8%, swap 9.9%"), (now - 3940, "sending SIGTERM to process 900 uid 1000 \"java\": badness 800")]
lb = ns["last_boot"]()
kinds = [s["kind"] for s in lb["signs"]]
check(lb["known"] and not lb["clean"] and lb["end"] == now - 3800, "stopped without shutting down")
check(kinds == ["memory", "memory", "lockup"] and lb["signs"][0]["u"] == "earlyoom", f"the signs, oldest first, earlyoom's kill but not its warning: {kinds}")
check(any(a[0] == ns["JOURNALCTL"] and f"--boot={'a' * 32}" in a and any(x.startswith("--grep=") for x in a) for a in calls), "it searched that boot's log")
J["boots"] = [(0, "b" * 32)]
check(ns["last_boot"]() == {"known": False, "boots": 1}, "only this boot in the journal: not known")
J["boots"] = [(-1, "a" * 32), (0, "b" * 32)]

# status
J["active"], J["enabled"] = "inactive", "disabled"
c, out, e = helper("status")
s = json.loads(out)
check(c == 0 and s["memory_mb"] == 939 and s["swap_mb"] == 1023 and s["boot"] == int(time.time() - 3600.5) and s["journal"]["kept"] is False
      and s["earlyoom"] == {"installed": False, "active": False, "enabled": False, "ours": False} and s["watchdog"]["device"] is False, f"status: {s}")

# the journal: on makes the folder and the setting, off removes only what it made
c, out, e = helper("journal", "on")
check(c == 0 and os.path.isdir(ns["JOURNAL_DIR"]) and "Storage=persistent" in open(ns["JOURNAL_CONF"]).read()
      and "SystemMaxUse=300M" in open(ns["JOURNAL_CONF"]).read(), f"journal on: {e}")
check(["/usr/bin/systemctl", "restart", "systemd-journald"] in calls and [ns["JOURNALCTL"], "--flush"] in calls, "journald restarted, then the journal moved to disk")
check(json.load(open(ns["STATE"]))["made_dir"] is True and oct(os.stat(ns["STATE"]).st_mode & 0o777) == "0o600", "it remembers it made the folder")
c, out, e = helper("status"); s = json.loads(out)
check(s["journal"]["kept"] and s["journal"]["ours"] and s["journal"]["size"] == "24.0MB" and s["made_dir"], f"status: kept {s['journal']}")
os.makedirs(os.path.join(ns["JOURNAL_DIR"], "b" * 32)); open(os.path.join(ns["JOURNAL_DIR"], "b" * 32, "system.journal"), "w").write("x")
c, out, e = helper("journal", "off")
check(c == 0 and not os.path.exists(ns["JOURNAL_CONF"]) and not os.path.exists(ns["JOURNAL_DIR"]) and "made_dir" not in json.load(open(ns["STATE"])), "off: its folder and setting gone")
os.makedirs(ns["JOURNAL_DIR"])
c, out, e = helper("journal", "on"); c2, out2, e2 = helper("journal", "off")
check(c2 == 0 and os.path.isdir(ns["JOURNAL_DIR"]), "a folder it did not make is left alone")
c, out, e = helper("journal", "off")
check(c == 2 and "its own settings" in e, f"nothing of its own to turn off: {e}")
check(ns["journal_persistent"]() == (True, "auto"), "an existing folder with Storage=auto keeps the journal")

# earlyoom
c, out, e = helper("earlyoom", "on")
check(c == 2 and "not installed" in e and "apt install earlyoom" in e, "earlyoom not installed: says how to install it")
os.makedirs(P("/usr/bin"), exist_ok=True); open(P("/usr/bin/earlyoom"), "w").write("")
calls.clear()
c, out, e = helper("earlyoom", "on")
t = open(ns["EARLYOOM_DROPIN"]).read()
check(c == 0 and "ExecStart=\n" in t and f'ExecStart={P("/usr/bin/earlyoom")} -r 3600 --avoid "' in t, f"earlyoom on: its own start line {t}")
check(all(n in t for n in ("sshd", "systemd", "nginx", "uvicorn", "adminpanel-", "dockerd")), "it never ends SSH, systemd, nginx, the panel or Docker")
check([c[1] for c in calls if c[0] == ns["SYSTEMCTL"]] == ["daemon-reload", "enable", "restart"], f"reload, enable, start: {calls}")
J["fail_start"] = True
c, out, e = helper("earlyoom", "on")
check(c == 1 and "Could not turn earlyoom on" in e, "a failed start is reported")
J["fail_start"] = False
J["active"], J["enabled"] = "active", "enabled"
s = json.loads(helper("status")[1])
check(s["earlyoom"] == {"installed": True, "active": True, "enabled": True, "ours": True}, f"status: on {s['earlyoom']}")
calls.clear()
c, out, e = helper("earlyoom", "off")
check(c == 0 and not os.path.exists(ns["EARLYOOM_DROPIN"]) and [ns["SYSTEMCTL"], "disable", "--now", "earlyoom"] in calls, "earlyoom off")
check(helper("earlyoom", "maybe")[0] == 2 and helper("rm", "-rf")[0] == 2 and helper()[0] == 2, "nothing else is accepted")

# the watchdog
open(ns["WATCHDOG"], "w").write("")
os.makedirs(P("/etc/systemd/system.conf.d")); open(P("/etc/systemd/system.conf.d/w.conf"), "w").write("[Manager]\nRuntimeWatchdogSec=30s\n")
s = json.loads(helper("status")[1])
check(s["watchdog"] == {"device": True, "runtime": "30s"}, f"a watchdog in use: {s['watchdog']}")

# ---- sudo and the Kernel settings helper
sud = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-hangguard").read()
check(sud.count("/usr/local/sbin/adminpanel-hangguard ") == 5 and "*" not in sud, "sudo: exactly the five commands, no wildcard")
sy = {"__name__": "sysctl"}
exec(compile(open("packaging/live/sbin/adminpanel-sysctl").read().replace("\nmain()", "\n"), "adminpanel-sysctl", "exec"), sy)
check(sy["S"]["kernel.panic"][:3] == ("int", (0, 3600), 10) and sy["S"]["kernel.panic_on_oops"][2] == 1 and sy["S"]["kernel.softlockup_panic"][2] == 1,
      "the Kernel settings helper may set the three restart settings")

# ---- the panel module
import hangguard, sysctl
proc = tempfile.mkdtemp()
hangguard.PROC = proc
def kset(k, v):
    p = os.path.join(proc, k.replace(".", "/")); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(f"{v}\n")
for k in hangguard.RESTART:
    kset(k, 0)
J["prev_tail"] = [(now - 4000, "x", "nginx")]
J["boots"] = [(-1, "a" * 32), (0, "b" * 32)]
helper_status = lambda: json.loads(helper("status")[1])
def fake_helper(*a):
    if a == ("status",):
        return subprocess.CompletedProcess(a, 0, json.dumps(helper_status()), "")
    hc, out, err = helper(*a)
    if hc:
        from fastapi import HTTPException
        raise HTTPException(400, err)
    return subprocess.CompletedProcess(a, 0, out, "")
hangguard.run = fake_helper
sys_calls = []
def fake_sysctl(*a):
    sys_calls.append(a)
    if a[0] == "set":
        kset(a[1], a[2])
    return subprocess.CompletedProcess(a, 0, "ok\n", "")
sysctl.run = fake_sysctl

v = hangguard.status(fresh=True)
check(v["restart"]["on"] is False and v["verdict"]["kinds"] == ["memory", "lockup"] and v["verdict"]["end"] == now - 4000, f"the module: {v['verdict']}")
check(v["verdict"]["detail"] == "The log shows that the server ran out of memory, and a processor was stuck in the kernel.", v["verdict"]["detail"])
a = hangguard.alerts()
check(len(a) == 1 and a[0]["kind"] == "hang" and a[0]["severity"] == "warning" and a[0]["link"] == "/hangguard.html" and a[0]["id"] == f"hang-{now - 4000}"
      and a[0]["detail"].startswith("Its last boot ended at about ") and "UTC without shutting down. The log shows" in a[0]["detail"], f"an alert: {a}")
J["signs"], J["earlyoom"] = [], []
v = hangguard.status(fresh=True)
check("no reason" in v["verdict"]["detail"], "no signs: it says so, and what else it can be")
J["prev_tail"] = [(now - 4000, "Journal stopped", "systemd-journald")]
hangguard.status(fresh=True)
check(hangguard.alerts() == [], "a clean shutdown: no alert")
J["prev_tail"] = [(now - 4000, "x", "nginx")]
open(ns["UPTIME"], "w").write(f"{8 * 86400}.0 1\n")
hangguard.status(fresh=True)
check(hangguard.alerts() == [], "a week after the restart: no alert")
open(ns["UPTIME"], "w").write("3600.5 7000.1\n")

from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "eye": {"hash": ph.hash("Eye!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
def login(u, p, ip):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, eye = login("boss", "Boss!pass123", "203.0.113.20"), login("eye", "Eye!pass1234", "203.0.113.21")
r = eye.get("/api/hangguard")
check(r.status_code == 200 and "verdict" in r.json() and "earlyoom" in r.json(), "a viewer may look")
check(eye.post("/api/hangguard/earlyoom", json={"on": True}).status_code == 403, "but not switch")
check(boss.post("/api/hangguard/nothing", json={"on": True}).status_code == 404, "an unknown protection: 404")
r = boss.post("/api/hangguard/restart", json={"on": True})
check(r.status_code == 200 and r.json()["restart"]["on"] is True and r.json()["restart"]["values"] == {"kernel.panic": 10, "kernel.panic_on_oops": 1, "kernel.softlockup_panic": 1},
      f"restart after a crash: on {r.json().get('restart')}")
check(sys_calls == [("set", "kernel.panic", "10"), ("set", "kernel.panic_on_oops", "1"), ("set", "kernel.softlockup_panic", "1")], f"through the Kernel settings helper: {sys_calls}")
sys_calls.clear()
r = boss.post("/api/hangguard/restart", json={"on": False})
check(r.json()["restart"]["on"] is False and sys_calls == [("set", "kernel.panic", "0"), ("forget", "kernel.panic"), ("set", "kernel.panic_on_oops", "0"),
      ("forget", "kernel.panic_on_oops"), ("set", "kernel.softlockup_panic", "0"), ("forget", "kernel.softlockup_panic")], f"off: set and no longer saved {sys_calls}")
os.unlink(os.path.join(proc, "kernel/softlockup_panic")); sys_calls.clear()
boss.post("/api/hangguard/restart", json={"on": True})
check(len(sys_calls) == 2, "a kernel without softlockup_panic: the other two")
r = boss.post("/api/hangguard/earlyoom", json={"on": True})
check(r.status_code == 200 and os.path.exists(ns["EARLYOOM_DROPIN"]), "earlyoom on from the page")
r = boss.post("/api/hangguard/journal", json={"on": True})
check(r.status_code == 200 and r.json()["journal"]["ours"], "the journal from the page")

# ---- the page, the menu, the alert, the package
js, html, shell = open("static/page/hangguard.js").read(), open("static/hangguard.html").read(), open("static/shell.js").read()
check('["Hang guard", "/hangguard.html"' in shell and "earlyoom" in shell, "in the menu, found by searching 'frozen', 'oom' and the like")
check('"/api/hangguard/" + item' in js and "/logs.html?" in js and "Turn on everything recommended" in html and "/swap.html" in js, "the page: switches, the logs of the moment, swap")
check(all('href="/hangguard.html"' in open(f).read() for f in ("static/hardware.html", "static/kernel.html", "static/sysctl.html")), "a tab beside Kernel settings")
check("hang_alerts(cfg)" in open("alerts.py").read() and '"/api/hangguard"' in open("roles.py").read(), "alerts and roles")
b = open("packaging/build.sh").read()
check(" hangguard " in b.split("MODULES=(")[1].split(")")[0] + " " and "systemd-timesyncd, earlyoom" in b, "packaged; Recommends earlyoom")
check("logrotate, earlyoom," in open("packaging/rpm/build-rpm.sh").read() and open("packaging/files/usr/sbin/adminpanel-selfcheck").read().count('"earlyoom:') == 2,
      "the RPM too, and the self-check names it on both families")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
