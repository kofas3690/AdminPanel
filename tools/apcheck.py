#!/usr/bin/env python3
"""AdminPanel real-server check (for panel 7.9.30 or newer). Run as root on a server with the panel installed:

    sudo python3 apcheck.py
    sudo python3 apcheck.py --clean    (only if an earlier check was interrupted: removes what it left)

It tests for real what was built with stand-ins from 7.9.16 to 7.9.30, through the panel's own helper
(/usr/local/sbin/adminpanel-docker) and its own Python code, and writes everything to apcheck-report.txt beside it:

  - a container on a schedule (7.9.24): made, not started, its systemd timer
  - two runs started by hand: one that fails (exit code 3), one that ends well
  - the runs and what each wrote, from the systemd journal (7.9.29), on this server's systemd
  - the failed-run alert in place of the old three (7.9.29), judged by the panel's own code
  - Recreate of a job that waits for its next run (7.9.26), and Change schedule
  - on Podman: a container as a systemd service (7.9.17), stopped and started
  - the History table (7.9.23) in the panel's database (read only)

It uses only containers, a timer and a folder whose names start with "apcheck", made from the small alpine:3.20 image,
and removes them at the end, also when a step fails. It never touches anything else, and it changes no setting of
the panel. It downloads alpine:3.20 (about 4 MB) if the server does not have it. It takes about two minutes.
"""
import json, os, shutil, sqlite3, subprocess, sys, time, traceback

HELPER = "/usr/local/sbin/adminpanel-docker"
PANEL = "/opt/adminpanel"
JOB, SVC, HIST, LIM = "apcheck-job", "apcheck-svc", "apcheck-hist", "apcheck-lim"
DIR = "/srv/apcheck-test"
IMAGE = "alpine:3.20"
REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "apcheck-report.txt")
results, log = [], []
VER = None


def say(text=""):
    print(text, flush=True)
    log.append(text)


def mark(status, what, why=""):
    results.append((status, what, why))
    say(f"{status:5} {what}" + (f": {why}" if why else ""))


def sh(*args, stdin=None, timeout=300, quiet=False):
    """Run a command; log it and (the end of) what it printed."""
    try:
        r = subprocess.run(list(args), input=stdin, capture_output=True, text=True, errors="replace", timeout=timeout)
        out, rc = (r.stdout or "") + (r.stderr or ""), r.returncode
    except subprocess.TimeoutExpired:
        out, rc = "(timed out)", 124
    except FileNotFoundError:
        out, rc = "(no such program)", 127
    if not quiet:
        log.append(f"$ {' '.join(args)}   [exit {rc}]")
        tail = out.strip().splitlines()[-25:]
        log.extend("    " + l[:300] for l in tail)
    return rc, out


def helper(*args, stdin=None, timeout=300):
    return sh(HELPER, *args, stdin=stdin, timeout=timeout)


def helper_json(*args):
    rc, out = helper(*args)
    if rc != 0:
        raise RuntimeError(f"adminpanel-docker {' '.join(args)} failed: {out.strip()[-300:]}")
    return json.loads(out)


def listing():
    return {c["name"]: c for c in helper_json("list").get("containers", [])}


def wait_unit(unit, seconds=150):
    """Until the unit is no longer starting or running; its ActiveState then."""
    end = time.time() + seconds
    st = ""
    while time.time() < end:
        _, st = sh("systemctl", "show", "-p", "ActiveState", "--value", unit, quiet=True)
        st = st.strip()
        if st in ("inactive", "failed"):
            return st
        time.sleep(2)
    return st or "timeout"


def cleanup():
    say("\n== Cleaning up")
    try:
        have = listing()
    except Exception as e:
        have = {}
        say(f"(could not list: {e})")
    for n in (JOB, SVC, HIST, LIM):
        if n in have:
            helper("remove", have[n]["id"], timeout=180)
    for f in (f"/etc/systemd/system/ap-{JOB}.timer", f"/etc/systemd/system/ap-{JOB}.service", f"/etc/systemd/system/ap-{LIM}.timer",
              f"/etc/systemd/system/ap-{LIM}.service"):
        if os.path.exists(f):
            say(f"(left behind, removing: {f})")
            sh("systemctl", "disable", "--now", os.path.basename(f))
            os.unlink(f)
    sh("systemctl", "daemon-reload")
    shutil.rmtree(DIR, ignore_errors=True)
    try:
        now = listing()
    except Exception:
        now = {}
    left = [n for n in (JOB, SVC, HIST, LIM) if n in now]
    mark("PASS" if not left and not os.path.exists(f"/etc/systemd/system/ap-{JOB}.timer") else "FAIL", "everything apcheck made is gone",
         ", ".join(left))


PANEL_SNIPPET = r"""
import json, os, sys, tempfile
t = tempfile.mkdtemp(prefix="apcheck-data-")
os.environ["ADMINPANEL_DATA"] = t
os.environ["PANEL_DB"] = os.path.join(t, "panel.db")
sys.path.insert(0, "/opt/adminpanel")
import containerhealth as ch, alerts
ch.sample()
ids = sorted(f["id"] for f in ch.findings(cfg=dict(ch.DEFAULTS, enabled=True, muted=[])))
try:
    fu = [a.get("unit") for a in alerts.failed_alerts({"muted": []})]
except Exception as e:
    fu = "error: " + str(e)[:200]
print("APCHECK " + json.dumps({"ids": ids, "failed_units": fu}))
"""


def panel_alerts():
    """The panel's own alert code, run by the panel's own Python, with a data folder of its own (the panel's database is
    not written): the alert ids it would show now, and the failed units it would report."""
    py = f"{PANEL}/.venv/bin/python"
    rc, out = sh(py if os.path.exists(py) else "python3", "-c", PANEL_SNIPPET, timeout=180)
    line = next((l for l in out.splitlines() if l.startswith("APCHECK ")), "")
    if not line:
        raise RuntimeError(out.strip()[-300:] or f"exit {rc}")
    return json.loads(line[8:])


def main():
    if os.geteuid() != 0:
        print("Run it as root: sudo python3 apcheck.py")
        return 2
    if "--clean" in sys.argv[1:]:                     # only remove what an earlier, interrupted check left
        say("Removing what an earlier check left (only apcheck-job, apcheck-svc, apcheck-hist, apcheck-lim and /srv/apcheck-test)")
        cleanup()
        return 0
    say(f"AdminPanel real-server check, {time.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    say("\n== This server")
    for f, keys in (("/etc/os-release", ("PRETTY_NAME",)),):
        try:
            for line in open(f):
                if line.split("=", 1)[0] in keys:
                    say(line.strip())
        except OSError:
            pass
    for cmd in (("cat", f"{PANEL}/VERSION"), ("dpkg-query", "-W", "adminpanel"), ("rpm", "-q", "adminpanel"), ("systemctl", "--version"),
                ("docker", "--version"), ("podman", "--version"), ("getenforce",), ("journalctl", "--disk-usage")):
        rc, out = sh(*cmd, quiet=True)
        if rc == 0 and out.strip():
            say(f"{' '.join(cmd)}: {out.strip().splitlines()[0][:200]}")
    if not os.path.exists(HELPER):
        mark("FAIL", "the panel's helper is installed", HELPER + " is missing")
        return 1
    global VER
    try:
        ver = tuple(int(x) for x in open(f"{PANEL}/VERSION").read().strip().split(".")[:3])
    except (OSError, ValueError):
        ver = None
    VER = ver
    if ver is not None and ver < (7, 9, 29):
        mark("FAIL", "the panel is 7.9.29 or newer", ".".join(map(str, ver)) + ": update it first (sudo apt install --only-upgrade adminpanel, "
             "or sudo dnf upgrade adminpanel), then run this again. Nothing was tested or changed.")
        return 1

    say("\n== The helper")
    try:
        have = listing()
        mark("PASS", "list answers", f"{len(have)} containers")
    except Exception as e:
        mark("FAIL", "list answers", str(e))
        return 1
    if JOB in have or SVC in have or HIST in have or LIM in have or os.path.exists(DIR):
        mark("FAIL", "nothing named apcheck is here yet", f"{JOB}, {SVC} or {DIR} is left from an earlier check: run  sudo python3 apcheck.py --clean  then this again")
        return 1
    try:
        h = helper_json("health")
        mark("PASS" if "jobs" in h else "FAIL", "health lists the jobs (7.9.29)", "" if "jobs" in h else "no jobs in its answer: is the panel 7.9.29 or newer?")
    except Exception as e:
        mark("FAIL", "health answers", str(e))
    podman = helper_json("list").get("engine") == "podman"
    say(f"engine: {'Podman' if podman else 'Docker'} (as the helper sees it)")

    try:
        os.makedirs(DIR, exist_ok=True)
        os.chmod(DIR, 0o755)                       # nosec B103: an ordinary folder for the test container to read, removed at the end
        jobs_part(podman)
        if VER and VER >= (7, 9, 34):
            limits_part()
        else:
            mark("SKIP", "time limit and retries (7.9.34)", "the panel is older")
        if podman:
            service_part()
        else:
            mark("SKIP", "a container as a systemd service (7.9.17)", "only with Podman")
        history_part()
    except Exception:
        mark("FAIL", "the check itself stopped", traceback.format_exc().strip().splitlines()[-1])
        log.append(traceback.format_exc())
    finally:
        cleanup()
    return 0


def jobs_part(podman):
    say("\n== A container on a schedule (7.9.24)")
    spec = {"image": IMAGE, "name": JOB, "restart": "no", "by": "apcheck",
            "command": ["sh", "-c", "echo apcheck run starts; ls -la /data; if test -f /data/ok; then echo ended well; else echo failing on purpose; exit 3; fi"],
            "volumes": [{"source": DIR, "target": "/data"}], "schedule": "*-*-* 04:17:00"}
    rc, out = helper("run", stdin=json.dumps(spec), timeout=600)
    mark("PASS" if rc == 0 else "FAIL", "made with a schedule", "" if rc == 0 else out.strip()[-300:])
    if rc != 0:
        return
    c = listing().get(JOB)
    unit, timer = f"ap-{JOB}.service", f"ap-{JOB}.timer"
    s = (c or {}).get("schedule") or {}
    mark("PASS" if c and s.get("calendar") and c.get("state") != "running" else "FAIL", "listed, waiting, with its schedule", json.dumps(s)[:200])
    mark("PASS" if not s.get("last") else "FAIL", "a new job has no last run (7.9.32: not one left by an earlier timer of that name)",
         s.get("last") or "none")
    _, act = sh("systemctl", "is-active", timer)
    mark("PASS" if act.strip() == "active" else "FAIL", "its timer is active", act.strip())
    _, nxt = sh("systemctl", "list-timers", timer, "--no-pager")
    cid = c["id"]

    say("\n== Run 1: fails on purpose (exit code 3)")
    sh("systemctl", "start", "--no-block", unit)
    st = wait_unit(unit)
    mark("PASS" if st == "failed" else "FAIL", "the run ended as failed", st)
    runs = helper_json("runs", cid).get("runs", [])
    r1 = runs[0] if runs else {}
    mark("PASS" if r1.get("status") == "failed" and r1.get("exit_code") == 3 else "FAIL", "Runs: failed with code 3 (7.9.29)", json.dumps(r1)[:300])
    if r1.get("run"):
        lg = helper_json("runlog", cid, r1["run"])
        texts = [l["text"] for l in lg.get("lines", [])]
        own = [l for l in lg.get("lines", []) if l.get("systemd")]
        mark("PASS" if any("failing on purpose" in t for t in texts) else "FAIL", "what the run wrote is in its log", " | ".join(texts[-6:])[:300])
        mark("PASS" if own else "FAIL", "systemd's own lines are told apart", f"{len(own)} of {len(texts)}")
        log.append("    the run's lines: " + json.dumps(lg.get("lines", [])[:40])[:3000])
    j = (helper_json("health").get("jobs") or {}).get(JOB, {})
    mark("PASS" if j.get("last_ok") is False and j.get("exit_code") == 3 else "FAIL", "health: its last run failed, code 3", json.dumps(j)[:300])

    ch = True
    try:
        pa = panel_alerts()
        ids = pa["ids"]
        mark("PASS" if f"ctr-job:{JOB}" in ids and f"ctr-exited:{JOB}" not in ids and f"ctr-svcfailed:{JOB}" not in ids else "FAIL",
             "one alert: The job failed its last run (7.9.29, a run started by hand: 7.9.31)", ", ".join(i for i in ids if JOB in i) or "none")
        fu = pa["failed_units"]
        if isinstance(fu, list):
            mark("PASS" if unit not in fu else "FAIL", "not also a failed systemd unit", ", ".join(u for u in fu if u) or "none")
        else:
            mark("SKIP", "not also a failed systemd unit", str(fu))
    except Exception as e:
        mark("FAIL", "the panel's alert code ran", str(e)[:300])
        ch = None

    say("\n== Recreate while it waits (7.9.26)")
    rc, out = helper("recreate", cid, "apcheck", timeout=600)
    after = listing().get(JOB)
    ok = rc == 0 and after and after.get("state") != "running" and (after.get("schedule") or {}).get("calendar")
    mark("PASS" if ok else "FAIL", "recreated without being started; its schedule stays", out.strip().splitlines()[-1][:200] if out.strip() else "")
    if after:
        cid = after["id"]
    rc, out = helper("schedule", cid, "Mon *-*-* 05:00:00")
    cal = ((listing().get(JOB) or {}).get("schedule") or {}).get("calendar", "")
    mark("PASS" if rc == 0 and "Mon" in cal else "FAIL", "Change schedule", cal or out.strip()[-200:])
    cid = (listing().get(JOB) or {}).get("id", cid)

    say("\n== Run 2: ends well")
    open(os.path.join(DIR, "ok"), "w").write("ok\n")
    sh("systemctl", "start", "--no-block", unit)
    st = wait_unit(unit)
    mark("PASS" if st == "inactive" else "FAIL", "the run ended well", st)
    runs = helper_json("runs", cid).get("runs", [])
    r2 = runs[0] if runs else {}
    mark("PASS" if r2.get("status") == "ok" and len(runs) >= 2 else "FAIL", "Runs: the newest ended well, the older one failed",
         " / ".join(f"{x.get('status')} {x.get('exit_code')}" for x in runs[:3]))
    j = (helper_json("health").get("jobs") or {}).get(JOB, {})
    mark("PASS" if j.get("last_ok") is True else "FAIL", "health: its last run ended well", json.dumps(j)[:300])
    if ch:
        ids = panel_alerts()["ids"]
        mark("PASS" if not [i for i in ids if JOB in i] else "FAIL", "the alert is gone after a good run", ", ".join(i for i in ids if JOB in i) or "none")


def limits_part():
    say("\n== A time limit and a retry (7.9.34): a run of 5 minutes, stopped after 1, tried again once after 1 more")
    spec = {"image": IMAGE, "name": LIM, "restart": "no", "by": "apcheck", "command": ["sh", "-c", "echo long run starts; sleep 300; echo should never get here"],
            "schedule": "*-*-* 04:19:00", "timeout": 1, "retries": 1, "retry_wait": 1}
    rc, out = helper("run", stdin=json.dumps(spec), timeout=600)
    mark("PASS" if rc == 0 else "FAIL", "made with a time limit and a retry", "" if rc == 0 else out.strip()[-300:])
    if rc != 0:
        return
    c = listing().get(LIM) or {}
    s = c.get("schedule") or {}
    mark("PASS" if s.get("timeout") == 1 and s.get("retries") == 1 and s.get("retry_wait") == 1 else "FAIL", "the list shows its limits", json.dumps(s)[:200])
    unit = f"ap-{LIM}.service"
    sh("systemctl", "start", "--no-block", unit)
    st = wait_unit(unit, 150)
    mark("PASS" if st == "failed" else "FAIL", "stopped after its minute", st)
    time.sleep(3)
    cid = (listing().get(LIM) or {}).get("id", c.get("id", ""))
    runs = helper_json("runs", cid).get("runs", [])
    r1 = runs[0] if runs else {}
    mark("PASS" if r1.get("status") == "failed" and r1.get("reason") == "timeout" and 55 <= r1.get("seconds", 0) <= 120 else "FAIL",
         "Runs: Timed out, after about a minute", json.dumps(r1)[:300])
    j = (helper_json("health").get("jobs") or {}).get(LIM, {})
    mark("PASS" if j.get("retry_at") and j.get("timed_out") else "FAIL", "a retry is booked", json.dumps(j)[:300])
    try:
        ids = panel_alerts()["ids"]
        mark("PASS" if f"ctr-job:{LIM}" not in ids else "FAIL", "no alert while a retry is booked", ", ".join(i for i in ids if LIM in i) or "none")
    except Exception as e:
        mark("FAIL", "the panel's alert code ran", str(e)[:300])
    if r1.get("run"):
        texts = [l["text"] for l in helper_json("runlog", cid, r1["run"]).get("lines", [])]
        mark("PASS" if any("Attempt 1 of 2 failed; trying again in 1 minutes" in t for t in texts) and any("time limit of 1 minutes" in t for t in texts) else "FAIL",
             "its log says why and when it tries again", " | ".join(texts[-4:])[:300])
    say("(waiting for the retry: about 2 minutes)")
    end = time.time() + 240
    while time.time() < end:
        runs = helper_json("runs", cid).get("runs", [])
        if len(runs) >= 2 and runs[0].get("status") in ("failed", "ok"):
            break
        time.sleep(5)
    mark("PASS" if len(runs) >= 2 and runs[0].get("reason") == "timeout" else "FAIL", "the retry ran, and was stopped too",
         " / ".join(f"{x.get('status')} {x.get('reason')}" for x in runs[:3]))
    time.sleep(3)
    j = (helper_json("health").get("jobs") or {}).get(LIM, {})
    mark("PASS" if not j.get("retry_at") else "FAIL", "no more tries after the last", json.dumps(j)[:300])
    if runs and runs[0].get("run"):
        texts = [l["text"] for l in helper_json("runlog", cid, runs[0]["run"]).get("lines", [])]
        mark("PASS" if any("Attempt 2 of 2 failed; no more tries" in t for t in texts) else "FAIL", "its log says it gave up", " | ".join(texts[-3:])[:300])
    try:
        ids = panel_alerts()["ids"]
        mark("PASS" if f"ctr-job:{LIM}" in ids else "FAIL", "now the alert comes", ", ".join(i for i in ids if LIM in i) or "none")
    except Exception as e:
        mark("FAIL", "the panel's alert code ran", str(e)[:300])
    rc, out = helper("remove", cid, timeout=180)
    _, ls = sh("ls", f"/etc/systemd/system/ap-{LIM}.service.d", quiet=True)
    mark("PASS" if rc == 0 and not os.path.exists(f"/etc/systemd/system/ap-{LIM}.service.d") else "FAIL", "removed with its drop-in", ls.strip()[:200])


def service_part():
    say("\n== A container as a systemd service (Podman, 7.9.17)")
    spec = {"image": IMAGE, "name": SVC, "restart": "unless-stopped", "by": "apcheck", "command": ["sleep", "900"], "service": True}
    rc, out = helper("run", stdin=json.dumps(spec), timeout=600)
    mark("PASS" if rc == 0 else "FAIL", "made as a service", "" if rc == 0 else out.strip()[-300:])
    if rc != 0:
        return
    unit = f"ap-{SVC}.service"
    time.sleep(3)
    _, a = sh("systemctl", "is-active", unit)
    mark("PASS" if a.strip() == "active" else "FAIL", "its service runs", a.strip())
    c = listing().get(SVC) or {}
    helper("stop", c.get("id", ""), timeout=120)
    time.sleep(2)
    c2 = listing().get(SVC)
    _, a = sh("systemctl", "is-active", unit)
    mark("PASS" if c2 and a.strip() in ("inactive", "failed") else "FAIL", "stopped, and still listed", f"{a.strip()}; listed: {bool(c2)}")
    if c2:
        helper("start", c2["id"], timeout=120)
        time.sleep(3)
        _, a = sh("systemctl", "is-active", unit)
        mark("PASS" if a.strip() == "active" else "FAIL", "started again by its stand-in id", a.strip())
    say("(it keeps running for about a minute, so the History step can see it)")
    time.sleep(75)


def history_part():
    say("\n== History (7.9.23): the panel's own database, read only")
    _, env = sh("systemctl", "show", "-p", "Environment", "--value", "adminpanel", quiet=True)
    data = next((x.split("=", 1)[1] for x in env.split() if x.startswith("ADMINPANEL_DATA=")), f"{PANEL}/data")
    db = os.path.join(data, "panel.db")
    if not os.path.exists(db):
        mark("SKIP", "History rows", f"no database at {db}")
        return
    running = [n for n, c in listing().items() if c.get("state") == "running"]
    if not running:                                   # something must run for a minute or two to be recorded
        spec = {"image": IMAGE, "name": HIST, "restart": "no", "by": "apcheck", "command": ["sleep", "240"]}
        rc, out = helper("run", stdin=json.dumps(spec), timeout=300)
        if rc != 0:
            mark("FAIL", "History rows", "could not start apcheck-hist: " + out.strip()[-200:])
            return
        running = [HIST]
    say("running: " + ", ".join(running) + ". Waiting up to 3 minutes for the panel to record them (once a minute)...")
    rows = []
    end = time.time() + 180
    while time.time() < end:
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=10)
            rows = con.execute("SELECT name, COUNT(*), MAX(ts) FROM container_metrics WHERE ts > ? GROUP BY name", (int(time.time()) - 900,)).fetchall()
            con.close()
        except Exception as e:
            mark("FAIL", "History rows", str(e)[:200])
            return
        if any(n in running for n, _, _ in rows):
            break
        time.sleep(15)
    say("rows in the last 15 minutes: " + (", ".join(f"{n}: {k}" for n, k, _ in rows) or "none"))
    _, up = sh("systemctl", "show", "-p", "ActiveEnterTimestamp", "--value", "adminpanel", quiet=True)
    mark("PASS" if any(n in running for n, _, _ in rows) else "FAIL", "the panel records running containers each minute",
         f"recorded: {', '.join(n for n, _, _ in rows) or 'nothing'}; the panel runs since {up.strip()}")


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    finally:
        n = {s: sum(1 for r in results if r[0] == s) for s in ("PASS", "FAIL", "SKIP")}
        say(f"\n{n['PASS']} passed, {n['FAIL']} failed, {n['SKIP']} skipped")
        with open(REPORT, "w") as f:
            f.write("\n".join(log) + "\n")
        print(f"\nThe full report: {REPORT}  (send it to Claude)")
    sys.exit(code if isinstance(code, int) else 1)
