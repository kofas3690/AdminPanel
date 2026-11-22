"""Scheduled copy checks: the helper (one copy a day, results kept, manual Check recorded), the alert, and the phone event."""
import json, os, subprocess, sys, tempfile, shutil, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["ADMINPANEL_DATA"] = tempfile.mkdtemp(); sys.path.insert(0, ROOT)
import backupcheck as B, mobileevents
T0 = 1_800_000_000
def brief(bad, copies, **kw):
    return {"schedule": "daily", "hour": 3, "last": {"t": T0, "ok": True}, "running": False, "config_t": 1, "sizes": [], "now": T0 + 3600,
            "verify": {"copies": copies, "checked": copies, "bad": bad, "last_t": T0, "bad_t": T0 - 7200} if copies is not None else None, **kw}
def ev(b): return B.evaluate(b, T0 + 3600)
a = ev(brief(1, 7))
assert [x["id"] for x in a] == ["backup-copy-damaged"] and a[0]["severity"] == "critical" and a[0]["title"] == "A backup copy is damaged" and a[0]["link"] == "/backups.html"
assert "1 of the 7" in a[0]["detail"] and "(checked 3 hours ago)" in a[0]["detail"], a[0]["detail"]
assert ev(brief(3, 7))[0]["title"] == "Some backup copies are damaged"
assert ev(brief(0, 7)) == [] and ev(brief(None, None)) == [] and ev({k: v for k, v in brief(1, 7).items() if k != "verify"}) == []
for odd in ("x", [], {"bad": "1", "copies": 7}, {"bad": True, "copies": True}, {"bad": 9, "copies": 3}, {"bad": -1, "copies": 3}):
    assert ev(brief(1, 7, verify=odd)) == [], odd
# also with scheduled backups off, with a failed last backup, never while a backup runs
assert [x["id"] for x in ev(brief(1, 7, schedule="off"))] == ["backup-copy-damaged"]
b = brief(1, 7); b["last"] = {"t": T0, "ok": False, "error": "x"}
assert sorted(x["id"] for x in ev(b)) == ["backup-copy-damaged", "backup-failed"]
assert ev({**brief(1, 7), "running": True}) == []
assert mobileevents.classify(a[0])[:2] == ("backup_damaged", "backup") and mobileevents.classify(a[0])[3] == "backups"
# the real helper, with a fake tar that fails for names we mark
T = tempfile.mkdtemp(prefix="bkv"); S = T + "/state"; D = T + "/dest"; os.makedirs(S); os.makedirs(D)
fake_tar = T + "/tar"
open(fake_tar, "w").write(f'''#!/bin/bash
echo "$@" >> {T}/tar.log
f="${{@: -1}}"
if [ -f "{T}/bad_$(basename "$f")" ]; then echo "gzip: stdin: unexpected end of file" >&2; exit 2; fi
echo a; exit 0
''')
os.chmod(fake_tar, 0o755)
src = open(ROOT + "/packaging/live/sbin/adminpanel-backup").read()
for x, y in (('STATE = "/var/lib/adminpanel"', f'STATE = "{S}"'), ('LOCAL_DEST = "/var/backups/adminpanel"', f'LOCAL_DEST = "{D}"'),
             ('TAR = "/usr/bin/tar"', f'TAR = "{fake_tar}"'), ("time.sleep(5)", "time.sleep(0)"), ("#!/usr/bin/python3 -I", "#!/usr/bin/python3")):
    assert x in src, x; src = src.replace(x, y)
H = T + "/helper"; open(H, "w").write(src); os.chmod(H, 0o755)
json.dump({"schedule": "daily", "hour": 0, "keep": 7, "sources": ["/etc"], "dest": "local"}, open(S + "/backup.json", "w"))
def nm(i): return "adminpanel-backup-202611%02d-020000.tar.gz" % i
for i in (1, 2, 3): open(D + "/" + nm(i), "w").write("x")
now = int(time.time())
json.dump([{"t": now - 600, "ok": True, "name": nm(3), "size": 1, "dest": "local"}], open(S + "/backup-history.json", "w"))
def helper(*a): return subprocess.run([sys.executable, H, *a], capture_output=True, text=True)
def vfile(): return json.load(open(S + "/backup-verify.json")) if os.path.exists(S + "/backup-verify.json") else {}
def vs(): return json.loads(helper("brief").stdout)["verify"]
# nothing checked yet
v = vs(); assert v == {"copies": 3, "checked": 0, "bad": 0, "last_t": 0, "bad_t": 0}, v
# the scheduled run (backup is recent, so none is made) checks the newest never-checked copy
r = helper("run-scheduled"); assert r.returncode == 0, r.stderr
assert list(vfile()) == [nm(3)] and vfile()[nm(3)]["ok"] is True, vfile()
# a second run soon after checks nothing more (one check a day)
helper("run-scheduled"); assert list(vfile()) == [nm(3)]
# a day later, the next never-checked copy (the newer one first)
d = vfile(); d[nm(3)]["t"] -= 86400; json.dump(d, open(S + "/backup-verify.json", "w"))
open(T + "/bad_" + nm(2), "w").write("")                                   # this copy is damaged
helper("run-scheduled"); d = vfile(); assert d[nm(2)]["ok"] is False and "unexpected end" in d[nm(2)]["error"], d
v = vs(); assert v["bad"] == 1 and v["checked"] == 2 and v["copies"] == 3 and v["bad_t"] > 0, v
# the status the Backups page reads carries what was found, per copy
st = {a["name"]: a for a in json.loads(helper("status").stdout)["archives"]}
assert st[nm(2)]["checked_ok"] is False and st[nm(3)]["checked_ok"] is True and "checked_t" not in st[nm(1)], st
# a day later: the last never-checked copy; then the one checked longest ago
for n in d: d[n]["t"] -= 86400
json.dump(d, open(S + "/backup-verify.json", "w")); helper("run-scheduled"); assert nm(1) in vfile()
d = vfile()
for n in d: d[n]["t"] -= 86400 * 3
d[nm(3)]["t"] -= 86400                                                     # nm(3) is the one checked longest ago
json.dump(d, open(S + "/backup-verify.json", "w")); before = d[nm(3)]["t"]; helper("run-scheduled"); assert vfile()[nm(3)]["t"] > before
# the manual Check records its result too, and a good check clears the damage
r = helper("verify", nm(2)); assert r.returncode != 0 and "damaged" in (r.stderr + r.stdout), (r.stdout, r.stderr)
assert vfile()[nm(2)]["ok"] is False
os.remove(T + "/bad_" + nm(2)); r = helper("verify", nm(2)); assert r.returncode == 0, r.stderr
assert vfile()[nm(2)]["ok"] is True and vs()["bad"] == 0
# a copy that vanishes while it is read is not called damaged; odd file contents are ignored; a deleted copy leaves the count
open(S + "/backup-verify.json", "w").write("not json"); assert vs()["checked"] == 0
open(S + "/backup-verify.json", "w").write(json.dumps({nm(1): {"t": "x", "ok": True}, "../x": {"t": 1, "ok": False}, nm(2): {"t": 5, "ok": False, "error": "e"}}))
v = vs(); assert v["checked"] == 1 and v["bad"] == 1, v
os.remove(D + "/" + nm(2)); assert vs()["bad"] == 0 and vs()["copies"] == 2
# schedule off: nothing is checked by the scheduled run
json.dump({"schedule": "off", "hour": 0, "keep": 7, "sources": ["/etc"], "dest": "local"}, open(S + "/backup.json", "w"))
os.remove(S + "/backup-verify.json"); helper("run-scheduled"); assert vfile() == {}
shutil.rmtree(T)
print("backup verify ok")
