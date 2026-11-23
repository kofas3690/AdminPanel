"""Copies that the "keep N" rule should still hold are missing: the rule, the helper's check, and the phone's event label."""
import json, os, subprocess, sys, tempfile, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["ADMINPANEL_DATA"] = tempfile.mkdtemp(); sys.path.insert(0, ROOT)
import backupcheck as B, mobileevents
T0 = 1_800_000_000
def brief(expected, missing, schedule="daily", last_ok=True, **kw):
    last = {"t": T0, "ok": last_ok, "error": "x"} if not last_ok else {"t": T0, "ok": True}
    return {"schedule": schedule, "hour": 3, "last": last, "running": False, "config_t": 1, "sizes": [],
            "kept": {"keep": 7, "expected": expected, "missing": missing, "newest_missing_t": T0 - 86400} if expected is not None else None, **kw}
def ev(b): return B.evaluate(b, T0 + 3600)
# one of the last seven is gone: a warning, in plain words
a = ev(brief(7, 1))
assert [x["id"] for x in a] == ["backup-copies-missing"] and a[0]["severity"] == "warning" and a[0]["title"] == "A backup is missing" and a[0]["link"] == "/backups.html"
assert "1 of the last 7" in a[0]["detail"]
# several gone: plural; all but one or all gone: critical
assert ev(brief(7, 3))[0]["title"] == "Some backups are missing" and ev(brief(7, 3))[0]["severity"] == "warning"
assert ev(brief(7, 6))[0]["severity"] == "critical" and ev(brief(7, 7))[0]["severity"] == "critical"
assert ev(brief(2, 1))[0]["severity"] == "critical"
# also when scheduled backups are off (a recent manual run)
assert [x["id"] for x in ev(brief(5, 2, schedule="off"))] == ["backup-copies-missing"]
# nothing missing, not enough to judge, an older helper, odd data: quiet
assert ev(brief(7, 0)) == [] and ev(brief(None, 0)) == [] and ev(brief(1, 1)) == []
assert ev({k: v for k, v in brief(7, 1).items() if k != "kept"}) == []
for odd in ("x", [], {"missing": "1", "expected": 7}, {"missing": True, "expected": True}, {"missing": 9, "expected": 3}, {"missing": -1, "expected": 3}):
    assert ev(brief(7, 1, kept=odd)) == [], odd
# a failed latest backup (the failure wins), a running backup: no missing-copies alert
assert [x["id"] for x in ev(brief(7, 1, last_ok=False))] == ["backup-failed"]
assert ev({**brief(7, 1), "running": True}) == []
# it can come together with a size jump
b = brief(7, 1); b["sizes"] = [{"t": T0 - 3 * 86400 + i, "size": s} for i, s in enumerate([100 << 20, 100 << 20, 110 << 20, 700 << 20])]; b["last"] = {"t": b["sizes"][-1]["t"], "ok": True}
assert sorted(x["id"] for x in B.evaluate(b, b["last"]["t"] + 3600)) == ["backup-copies-missing", "backup-grew"]
# the phone gets its own event type
assert mobileevents.classify(a[0])[:2] == ("backup_missing", "backup") and mobileevents.classify(a[0])[3] == "backups"
assert mobileevents.classify({"kind": "backup", "id": "backup-failed"})[0] == "backup_failed"
# the real helper: counts the recorded copies of this destination that are gone
T = tempfile.mkdtemp(prefix="bkm"); S = T + "/state"; D = T + "/dest"; os.makedirs(S); os.makedirs(D)
src = open(ROOT + "/packaging/live/sbin/adminpanel-backup").read()
for x, y in (('STATE = "/var/lib/adminpanel"', f'STATE = "{S}"'), ('LOCAL_DEST = "/var/backups/adminpanel"', f'LOCAL_DEST = "{D}"'), ("#!/usr/bin/python3 -I", "#!/usr/bin/python3")):
    assert x in src, x; src = src.replace(x, y)
H = T + "/helper"; open(H, "w").write(src); os.chmod(H, 0o755)
hist_file = [l for l in src.splitlines() if l.startswith("HIST = ")][0]
hp = S + "/" + hist_file.split("STATE")[1].split('"')[1].lstrip("/")
def nm(i): return "adminpanel-backup-202611%02d-020000.tar.gz" % i
def rows(n, dest="local"): return [{"t": 100 + i, "ok": True, "name": nm(i + 1), "size": 5, "dest": dest} for i in range(n)]
def run_brief(history):
    json.dump(history, open(hp, "w"))
    r = subprocess.run([sys.executable, H, "brief"], capture_output=True, text=True); assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["kept"]
# default keep is whatever the helper defaults to; read it so the test follows it
keep = json.loads(subprocess.run([sys.executable, H, "brief"], capture_output=True, text=True).stdout)["kept"]
assert keep is None                                               # no history: cannot say
h = rows(12)
for i in range(1, 13): open(D + "/" + nm(i), "w").write("x")
k = run_brief(h); assert k and k["missing"] == 0 and k["expected"] >= 2 and k["keep"] >= 2, k
os.remove(D + "/" + nm(12)); k2 = run_brief(h); assert k2["missing"] == 1 and k2["newest_missing_t"] == 111, k2      # the newest copy is gone
os.remove(D + "/" + nm(1)); k3 = run_brief(h); assert k3["missing"] == 1, k3                                       # an old one outside the kept ones is normal pruning
# copies recorded for another destination, cancelled and failed runs, and odd names do not count
mixed = rows(6, dest="somewhere") + [{"t": 300, "ok": False, "error": "x"}, {"t": 301, "ok": True, "name": "../etc/passwd", "dest": "local"}, {"t": 302, "ok": True, "name": nm(12), "dest": "local"}]
assert run_brief(mixed) is None                                    # only one usable record: not enough to judge
# a copy deleted on purpose (web page or phone) is not "missing"; one that vanished by itself still is
for i in range(1, 13): open(D + "/" + nm(i), "w").write("x")
json.dump(rows(12), open(hp, "w"))
def kept_now(): return json.loads(subprocess.run([sys.executable, H, "brief"], capture_output=True, text=True).stdout)["kept"]
r = subprocess.run([sys.executable, H, "delete", nm(12)], capture_output=True, text=True)
assert r.returncode == 0 and not os.path.exists(D + "/" + nm(12)), r.stderr
k4 = kept_now(); assert k4 and k4["missing"] == 0, k4
assert [x for x in json.load(open(hp)) if x.get("name") == nm(12)][0]["removed"] is True
os.remove(D + "/" + nm(11)); k5 = kept_now(); assert k5["missing"] == 1, k5
r = subprocess.run([sys.executable, H, "delete", "adminpanel-backup-20990101-020000.tar.gz"], capture_output=True, text=True); assert r.returncode != 0   # still refuses an unknown name
shutil.rmtree(T)
print("backup missing alert ok")
