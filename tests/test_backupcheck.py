import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backupcheck as B
now = 1_800_000_000
fail = {"ok": False, "t": now - 3600, "error": "less than 500 MB free in /var/backups/adminpanel"}
good = {"ok": True, "t": now - 3600}
# scheduled backups on: unchanged behaviour
a = B.evaluate({"schedule": "daily", "hour": 3, "last": fail}, now); assert a[0]["id"] == "backup-failed" and "500 MB" in a[0]["detail"]
assert B.evaluate({"schedule": "daily", "hour": 3, "last": good}, now) == []
assert B.evaluate({"schedule": "daily", "hour": 3, "last": {**good, "t": now - 40 * 3600}}, now)[0]["id"] == "backup-stale"
# schedule off: a recent manual failure is reported, a success or an old failure or nothing is not
a = B.evaluate({"schedule": "off", "last": fail}, now); assert a and a[0]["id"] == "backup-failed" and a[0]["severity"] == "critical" and "500 MB" in a[0]["detail"]
assert B.evaluate({"schedule": "off", "last": good}, now) == []
assert B.evaluate({"schedule": "off", "last": {**fail, "t": now - 8 * 86400}}, now) == []
assert B.evaluate({"schedule": "off", "last": None}, now) == []
assert B.evaluate({"schedule": "off", "last": fail, "running": True}, now) == []
# the phone's health line
import mobilebackups as M
h = M._health({"schedule": "off"}, fail, False, [], True, now); assert h["level"] == "critical" and "failed" in h["title"], h
assert M._health({"schedule": "off"}, good, False, [], True, now)["level"] == "off"
print("backupcheck ok")
