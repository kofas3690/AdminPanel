"""Who is using apt (6.56.0): aptbusy.py on a made-up /proc, the GET /api/updates/busy route, and the self-check line."""
import os, sys, tempfile, json, subprocess
from pathlib import Path
sys.path.insert(0, os.getcwd())
import aptbusy

fails = 0
def check(ok, what):
    global fails
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails += 1

HZ = os.sysconf("SC_CLK_TCK")
root = Path(tempfile.mkdtemp())
lockdir = root / "locks"; lockdir.mkdir()
for n in ("lock-frontend", "lock", "lists-lock", "archives-lock"):
    (lockdir / n).write_text("")
aptbusy.LOCKS = {str(lockdir / "lock-frontend"): "dpkg frontend", str(lockdir / "lock"): "dpkg",
                 str(lockdir / "lists-lock"): "package lists", str(lockdir / "archives-lock"): "downloads"}
USERS = {0: "root", 1000: "kofas", 106: "_apt"}
class FakePwd:
    @staticmethod
    def getpwuid(uid):
        if uid not in USERS:
            raise KeyError(uid)
        return type("P", (), {"pw_name": USERS[uid]})()
aptbusy.pwd = FakePwd

def pts(n):
    return (136 << 8) | n

def make(procs, locks=(), uptime=1000.0):
    """procs: {pid: dict(comm, state, ppid, pgrp, tty, tpgid, age, uid, cmd, cgroup)}; locks: [(pid, lockname)]"""
    p = Path(tempfile.mkdtemp(dir=root))
    (p / "uptime").write_text(f"{uptime} 0.0\n")
    for pid, x in procs.items():
        d = p / str(pid); d.mkdir()
        start = int((uptime - x.get("age", 60)) * HZ)
        f = [x.get("state", "S"), x.get("ppid", 1), x.get("pgrp", pid), 1, x.get("tty", 0), x.get("tpgid", -1)] + [0] * 13 + [start] + [0] * 5
        (d / "stat").write_text(f"{pid} ({x['comm']}) " + " ".join(str(v) for v in f) + "\n")
        (d / "status").write_text(f"Name:\t{x['comm']}\nUid:\t{x.get('uid', 0)}\t{x.get('uid', 0)}\t0\t0\n")
        (d / "cmdline").write_bytes(("\0".join(x.get("cmd", x["comm"]).split()) + "\0").encode())
        (d / "cgroup").write_text(x.get("cgroup", "0::/user.slice/user-1000.slice/session-3.scope") + "\n")
    rows = []
    for i, (pid, name) in enumerate(locks, 1):
        st = os.stat(lockdir / name)
        rows.append(f"{i}: POSIX  ADVISORY  WRITE {pid} {os.major(st.st_dev):02x}:{os.minor(st.st_dev):02x}:{st.st_ino} 0 EOF")
    rows.append(f"{len(rows) + 1}: FLOCK  ADVISORY  WRITE 1 fe:00:1 0 EOF")
    (p / "locks").write_text("\n".join(rows) + "\n")
    aptbusy.PROC = p
    return aptbusy.scan()

base = {1: dict(comm="systemd"), 50: dict(comm="sshd", uid=0, cmd="sshd: kofas@pts/2"),
        100: dict(comm="bash", ppid=50, tty=pts(2), tpgid=101, uid=1000)}

# 1. tonight's case: sudo apt install ./x.deb waiting at "Do you want to continue? [Y/n]" (sudo gave apt pts/5)
procs = dict(base)
procs.update({101: dict(comm="sudo", ppid=100, pgrp=101, tty=pts(2), tpgid=101, uid=0, cmd="sudo apt install ./adminpanel/dist/adminpanel_6.52.0_all.deb"),
              102: dict(comm="sudo", ppid=101, pgrp=102, tty=pts(5), tpgid=103, uid=0),
              103: dict(comm="apt", ppid=102, pgrp=103, tty=pts(5), tpgid=103, uid=0, age=600, cmd="apt install ./adminpanel/dist/adminpanel_6.52.0_all.deb")})
r = make(procs, [(103, "lock-frontend"), (103, "lock"), (103, "archives-lock")])
check(len(r) == 1 and r[0]["pid"] == 103 and r[0]["kind"] == "waiting", f"an apt at its question is 'waiting': {r}")
x = r[0]
check(x["tty"] == "pts/2" and x["started_by"] == "kofas" and x["user"] == "root", f"the terminal is the one typed in (pts/2), started by kofas: {x}")
check(x["locks"] == ["dpkg frontend", "dpkg", "downloads"], f"which locks it holds: {x['locks']}")
check(x["seconds"] == 600 and "Answer it there" in x["hint"] and "pts/2" in x["hint"], f"age and hint: {x}")
check(x["command"].startswith("apt install ./adminpanel/dist/"), "the command line")
ln = aptbusy.line(x)
check("holds the dpkg frontend, dpkg and downloads locks" in ln and "process 103" in ln and "terminal pts/2" in ln and "for 10 min" in ln and "started by kofas" in ln, f"the self-check line: {ln}")

# 2. the same, paused with Ctrl+Z
procs[103] = dict(procs[103], state="T"); procs[102] = dict(procs[102], state="T")
r = make(procs, [(103, "lock-frontend")])
check(len(r) == 1 and r[0]["kind"] == "stopped" and r[0]["stopped"] and "type fg" in r[0]["hint"], f"paused with Ctrl+Z is 'stopped', with fg: {r}")

# 3. installing: dpkg under apt (the lock is held by dpkg too); dpkg is not listed on its own
procs[103] = dict(procs[103], state="S"); procs[102] = dict(procs[102], state="S")
procs.update({104: dict(comm="dpkg", ppid=103, pgrp=103, tty=pts(5), tpgid=103, cmd="/usr/bin/dpkg --status-fd 23 --configure adminpanel"),
              105: dict(comm="sh", ppid=104, pgrp=103, tty=pts(5), tpgid=103)})
r = make(procs, [(103, "lock-frontend"), (104, "lock")])
check(len(r) == 1 and r[0]["pid"] == 103 and r[0]["kind"] == "installing" and "Do not stop it" in r[0]["hint"], f"apt with dpkg under it is 'installing': {r}")
check(r[0]["locks"] == ["dpkg frontend", "dpkg"], f"dpkg's lock counts for its apt: {r[0]['locks']}")

# 4. downloading: an http method under apt
del procs[104], procs[105]
procs[106] = dict(comm="http", ppid=103, pgrp=103, uid=106, cmd="/usr/lib/apt/methods/http")
r = make(procs, [(103, "lock-frontend")])
check(len(r) == 1 and r[0]["kind"] == "downloading", f"apt with an http method is 'downloading': {r}")

# 5. automatic updates and 6. the panel's own job, next to each other
procs = dict(base)
procs.update({200: dict(comm="unattended-upgr", cmd="/usr/bin/python3 /usr/bin/unattended-upgrade", cgroup="0::/system.slice/apt-daily-upgrade.service", age=30),
              300: dict(comm="apt-get", cmd="apt-get -y upgrade", cgroup="0::/system.slice/adminpanel-apt-job.service", age=5)})
r = make(procs, [(200, "lock-frontend")])
kinds = {x["pid"]: x["kind"] for x in r}
check(kinds == {200: "automatic", 300: "panel"}, f"automatic updates and the panel's job: {kinds}")
check(r[0]["pid"] == 200 and r[0]["program"] == "unattended-upgrade" and r[0]["tty"] == "" and r[0]["started_by"] == "", f"the oldest first, the full program name, no terminal: {r[0]}")
check(r[0]["locks"] == ["dpkg frontend"] and r[1]["locks"] == [], "only the holder has a lock")

# 6.64.1: unattended-upgrade-shutdown --wait-for-signal waits all the time; it is not "using apt" unless it holds a lock
procs = dict(base)
procs[1428] = dict(comm="unattended-upgr", cmd="/usr/bin/python3 /usr/share/unattended-upgrades/unattended-upgrade-shutdown --wait-for-signal",
                   cgroup="0::/system.slice/unattended-upgrades.service", age=98760)
check(make(procs) == [], "the shutdown waiter of unattended-upgrades is not reported")
r = make(procs, [(1428, "lock-frontend")])
check(len(r) == 1 and r[0]["kind"] == "automatic", f"unless it holds a lock (it installs at shutdown): {r}")

# 7. a lock holder this user cannot see (hidepid)
r = make(dict(base), [(4242, "lock-frontend")])
check(len(r) == 1 and r[0]["pid"] == 4242 and r[0]["kind"] == "hidden" and "sudo ps" in r[0]["hint"], f"a hidden holder is still named by number: {r}")

# 8. nothing using apt; apt-cache and the like are not apt programs
procs = dict(base); procs[400] = dict(comm="apt-cache", cmd="apt-cache policy adminpanel")
check(make(procs) == [], "nothing using apt gives an empty list")

# 9. the caller's own ancestors are left out (the self-check run from inside an apt)
procs = dict(base)
procs.update({500: dict(comm="apt", ppid=100, tty=pts(2), tpgid=500), 501: dict(comm="dpkg", ppid=500), 502: dict(comm="sh", ppid=501)})
make(procs)
check(aptbusy.scan(me=502) == [] and len(aptbusy.scan()) == 1, "the apt that runs the caller is not reported")

# 10. a background apt (not the terminal's foreground) is 'busy', and a tty that is not a pts
procs = dict(base); procs[600] = dict(comm="apt", ppid=1, tty=(4 << 8) | 1, tpgid=7, cgroup="0::/user.slice")
r = make(procs)
check(r[0]["kind"] == "busy" and r[0]["tty"] == "tty1" and "ps -o" in r[0]["hint"], f"background is 'busy', console tty1: {r}")

# 11. a broken /proc entry is skipped, not fatal
procs = dict(base); procs[700] = dict(comm="apt", ppid=1)
make(procs); (aptbusy.PROC / "700" / "stat").write_text("garbage")
check(aptbusy.scan() == [], "an unreadable stat is skipped")

# the route
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
from fastapi import FastAPI
from fastapi.testclient import TestClient
from auth import current_user
import updates
app = FastAPI(); app.include_router(updates.router); app.dependency_overrides[current_user] = lambda: "eye"
procs = dict(base); procs[103] = dict(comm="apt", ppid=100, tty=pts(2), tpgid=103, uid=0, cmd="apt install btop")
make(procs, [(103, "lock-frontend")])
r = TestClient(app).get("/api/updates/busy")
j = r.json()
check(r.status_code == 200 and j["busy"][0]["kind"] == "waiting" and j["busy"][0]["tty"] == "pts/2" and isinstance(j["checked"], int), f"GET /api/updates/busy: {r.text[:200]}")
import roles
check(roles.decide("viewer", "GET", "/api/updates/busy") is None, "a viewer may look")

# the module runs on its own with plain python3 (the self-check does this) and imports nothing outside the standard library
src = open("aptbusy.py").read()
check("fastapi" not in src and "import auth" not in src, "aptbusy.py uses only the standard library")
out = subprocess.run([sys.executable, "-I", "aptbusy.py"], capture_output=True, text=True, timeout=30)
check(out.returncode == 0, f"python3 -I aptbusy.py runs: {out.stderr[-300:]}")
sc = open("packaging/files/usr/sbin/adminpanel-selfcheck").read()
check("python3 -I /opt/adminpanel/aptbusy.py" in sc and "no other program is using $PKGTOOL" in sc and "PKGTOOL=apt" in sc, "the self-check uses it")
check("aptbusy" in open("packaging/build.sh").read().split("MODULES=(")[1].split(")")[0], "aptbusy is in the package's module list")
js = open("static/page/updates.js").read()
check("/api/updates/busy" in js and "LOCK_RE" in js and "textContent" in js and "innerHTML" not in js, "the Software updates page shows it, as text")
check('id="busy"' in open("static/updates.html").read(), "the page has the box")

print(f"{fails} failed")
sys.exit(1 if fails else 0)
