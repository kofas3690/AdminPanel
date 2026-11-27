"""One phone alert when apt is held too long (6.58.0): mobileevents._sweep_apt() records `apt_held` once, after 30 minutes,
for a program that needs a person, and `apt_free` when it has gone."""
import os, sys, tempfile
os.environ["ADMINPANEL_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.getcwd())
import aptbusy, mobileevents

fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

ROWS = []
aptbusy.scan = lambda me=None: [dict(x) for x in ROWS]
def events():
    return mobileevents.q("SELECT type, severity, title, detail, screen FROM events ORDER BY seq")
def row(pid=103, kind="waiting", sec=600, **k):
    return {"pid": pid, "program": "apt", "command": "apt install ./adminpanel/dist/adminpanel_6.52.0_all.deb", "user": "root",
            "started_by": "kofas", "tty": "pts/2", "seconds": sec, "locks": ["dpkg frontend"], "kind": kind, "stopped": kind == "stopped",
            "hint": "Answer it there, or press Ctrl+C there.", **k}

ROWS[:] = [row(sec=600)]
mobileevents._sweep_apt()
check(events() == [], "10 minutes: nothing yet")
ROWS[:] = [row(sec=1860)]
mobileevents._sweep_apt()
ev = events()
check(len(ev) == 1 and ev[0][0] == "apt_held" and ev[0][1] == "warning" and ev[0][4] == "updates", f"after 30 minutes: one warning that opens Updates: {ev}")
check(ev and ev[0][2] == "apt is waiting for an answer and holding apt (31 min)", f"the title: {ev[0][2] if ev else ''}")
check(ev and "terminal pts/2" in ev[0][3] and "started by kofas" in ev[0][3] and "process 103" in ev[0][3] and "Ctrl+C" in ev[0][3], f"the detail: {ev[0][3] if ev else ''}")
ROWS[:] = [row(sec=2400)]
mobileevents._sweep_apt()
check(len(events()) == 1, "told once, not on every check")
ROWS[:] = [row(sec=2460, kind="installing")]            # answered: now installing. Not free yet
mobileevents._sweep_apt()
check(len(events()) == 1, "answered and now installing: no new event yet")
ROWS[:] = []
mobileevents._sweep_apt()
ev = events()
check(len(ev) == 2 and ev[1][:2] == ("apt_free", "ok") and "pts/2" in ev[1][3], f"gone: one ok event: {ev[-1:]}")
mobileevents._sweep_apt()
check(len(events()) == 2, "free is told once")

# kinds that end by themselves never alert, however long
ROWS[:] = [row(pid=200, kind=k, sec=99999) for k in ("panel", "automatic", "installing", "downloading")] + [row(pid=300, kind="busy", sec=99999, locks=[])]
mobileevents._sweep_apt()
check(len(events()) == 2, "panel, automatic, installing, downloading and a busy one without a lock: no alert")
# paused, and busy holding a lock: alert
ROWS[:] = [row(pid=400, kind="stopped", sec=7300), row(pid=401, kind="busy", sec=1800, program="dpkg", command="dpkg -i x.deb")]
mobileevents._sweep_apt()
ev = events()[2:]
check([e[2] for e in ev] == ["apt is paused and holding apt (2 h 1 min)", "dpkg has held apt's lock for 30 min"], f"paused and a lock holder: {[e[2] for e in ev]}")
# a hidden holder (no age) cannot be timed: no alert
ROWS[:] = ROWS + [{"pid": 4242, "program": "?", "command": "", "kind": "hidden", "seconds": None, "locks": ["dpkg"]}]
mobileevents._sweep_apt()
check(len(events()) == 4, "a hidden holder has no age: no alert")
# a broken scan changes nothing
aptbusy.scan = lambda me=None: (_ for _ in ()).throw(OSError("x"))
mobileevents._sweep_apt()
check(len(events()) == 4 and len(mobileevents.state.get("apt_held")) == 2, "a failed scan changes nothing")
check("_sweep_apt()" in open("mobileevents.py").read().split("def sweep")[1].split("def ")[0], "the sweep runs it")
check("`apt_held`" in open("docs/mobile-api-v1.md").read(), "the contract names the types")
print("\n".join(fails) if fails else "apt held ok")
sys.exit(1 if fails else 0)
