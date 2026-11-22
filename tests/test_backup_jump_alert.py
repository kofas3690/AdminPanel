"""A backup that suddenly became much bigger raises a warning: the rule, the helper's report, and the phone's event label."""
import json, os, subprocess, sys, tempfile, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["ADMINPANEL_DATA"] = tempfile.mkdtemp(); sys.path.insert(0, ROOT)
import backupcheck as B, mobileevents
MB = 1024 * 1024; T0 = 1_800_000_000
def hist(*mbs): return [{"t": T0 + i * 86400, "ok": True, "name": "n%d" % i, "size": m * MB} for i, m in enumerate(mbs, 1)]
def brief(h, schedule="daily", last_ok=True, **kw):
    last = dict(h[-1]) if h else None
    if last and not last_ok: last["ok"] = False; last["error"] = "x"
    return {"schedule": schedule, "hour": 3, "last": last, "running": False, "config_t": 1, "sizes": [{"t": x["t"], "size": x["size"]} for x in h], **kw}
def ev(b): return B.evaluate(b, ((b.get('last') or {'t': T0})['t']) + 3600)       # an hour after the latest run, so "overdue" never fires
# the case from the test server
a = ev(brief(hist(105, 108, 110, 601)))
assert [x["id"] for x in a] == ["backup-grew"] and a[0]["severity"] == "warning" and a[0]["kind"] == "backup" and a[0]["link"] == "/backups.html"
assert "601 MB" in a[0]["detail"] and "5.6 times" in a[0]["detail"] and "108 MB" in a[0]["detail"] and "What makes a backup big" in a[0]["detail"]
# the same with scheduled backups off (a manual run)
assert [x["id"] for x in ev(brief(hist(105, 108, 110, 601), schedule="off"))] == ["backup-grew"]
# a normal-sized backup after it clears the alert by itself
assert ev(brief(hist(105, 108, 110, 601, 112))) == []
# steady, tiny, too little history, a failed latest run (the failure alert wins), a running backup: no size alert
assert ev(brief(hist(100, 104, 99))) == []
assert ev(brief(hist(1, 1, 5))) == []
assert ev(brief(hist(100, 900))) == []
assert [x["id"] for x in ev(brief(hist(105, 108, 110, 601), last_ok=False))] == ["backup-failed"]
assert ev({**brief(hist(105, 108, 110, 601)), "running": True}) == []
# an older helper (no sizes) and odd data say nothing
assert ev({k: v for k, v in brief(hist(105, 108, 110, 601)).items() if k != "sizes"}) == []
assert ev(brief(hist(105, 108, 110, 601), sizes=[None, "x", {"size": "y"}, {"t": 1, "size": -5}])) == []
# the latest run is not the one that grew (stale sizes): quiet
b = brief(hist(105, 108, 110, 601)); b["last"] = {"t": T0 + 99 * 86400, "ok": True}
assert ev(b) == []
# the rule itself
g = B.growth([{"size": 100 * MB}, {"size": 100 * MB}, {"size": 300 * MB}]); assert g["jumped"] and g["ratio"] == 3.0 and g["typical"] == 100 * MB
assert B.growth([{"size": 100 * MB}, {"size": 100 * MB}, {"size": 199 * MB}])["jumped"] is False        # under twice
assert B.growth([{"size": 1000 * MB}, {"size": 1000 * MB}, {"size": 2040 * MB}])["jumped"] is True
assert B.growth([{"size": 30 * MB}, {"size": 30 * MB}, {"size": 70 * MB}])["jumped"] is False             # twice, but under 50 MB more
# the phone gets its own event type, not "backup failed"
assert mobileevents.classify(a[0])[:2] == ("backup_grew", "backup") and mobileevents.classify(a[0])[3] == "backups"
assert mobileevents.classify({"kind": "backup", "id": "backup-failed"})[0] == "backup_failed" and mobileevents.classify({"kind": "backup", "id": "backup-stale"})[0] == "backup_overdue"
# the real helper reports the sizes of successful runs only, oldest first, at most 12
T = tempfile.mkdtemp(prefix="bkj"); S = T + "/state"; os.makedirs(S)
src = open(ROOT + "/packaging/live/sbin/adminpanel-backup").read()
for x, y in (('STATE = "/var/lib/adminpanel"', f'STATE = "{S}"'), ('LOCAL_DEST = "/var/backups/adminpanel"', f'LOCAL_DEST = "{T}/dest"'), ("#!/usr/bin/python3 -I", "#!/usr/bin/python3")):
    assert x in src, x; src = src.replace(x, y)
H = T + "/helper"; open(H, "w").write(src); os.chmod(H, 0o755)
hist_file = [l for l in src.splitlines() if l.startswith("HIST = ")][0]
name = hist_file.split("STATE")[1].split('"')[1].lstrip("/") if "STATE" in hist_file else None
rows = [{"t": 10 + i, "ok": True, "name": "a%d" % i, "size": (i + 1) * 1000} for i in range(15)] + [{"t": 99, "ok": False, "error": "no"}, {"t": 100, "ok": True, "size": 0}, {"t": 101, "ok": True, "size": True}]
hp = S + "/" + (name or "backup-history.json"); json.dump(rows, open(hp, "w"))
r = subprocess.run([sys.executable, H, "brief"], capture_output=True, text=True); assert r.returncode == 0, r.stderr
j = json.loads(r.stdout); assert len(j["sizes"]) == 12 and j["sizes"][0] == {"t": 13, "size": 4000} and j["sizes"][-1] == {"t": 24, "size": 15000}, j["sizes"]
shutil.rmtree(T)
print("backup jump alert ok")
