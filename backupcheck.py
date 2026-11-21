"""Is the backup healthy? Turns the backup helper's short report into alerts.

Three things are worth a message: the last backup failed, backups are switched on but the last good one is older than
the schedule allows (a day and a half for daily, eight days for weekly), and backups are switched on but none has ever
run. Nothing is said while a backup is running. With backups off, only a failed backup you started by hand is reported (for a
week, or until one succeeds), because a manual backup that failed is still a copy you thought you had. The report comes from the root helper
(`adminpanel-backup brief`, which does not connect any share), and is kept for two minutes because the Alerts list is
asked for often.
"""
import json, subprocess, threading, time

HELPER = "/usr/local/sbin/adminpanel-backup"
SUDO = "/usr/bin/sudo"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
KEEP_FOR = 120
MANUAL_FAIL_FOR = 7 * 86400
MAX_AGE = {"daily": 36 * 3600, "weekly": 8 * 86400}
_lock = threading.Lock()
_cache = {"t": 0.0, "data": None}


def brief():
    """The helper's report, or None if it cannot be read (the previous reading is kept for a while)."""
    now = time.time()
    with _lock:
        if _cache["data"] is not None and now - _cache["t"] < KEEP_FOR:
            return _cache["data"]
        try:
            r = subprocess.run([SUDO, "-n", HELPER, "brief"], capture_output=True, text=True, errors="replace",
                               timeout=20, env=ENV, stdin=subprocess.DEVNULL)
            d = json.loads(r.stdout) if r.returncode == 0 else None
            if isinstance(d, dict):
                _cache.update(t=now, data=d)
                return d
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        _cache["t"] = now - KEEP_FOR + 30            # try again in 30 seconds, not on every request
        return _cache["data"]                        # the last good reading, or None if there never was one


def ago(sec):
    if sec < 5400:
        return f"{max(1, round(sec / 60))} minutes"
    if sec < 2 * 86400:
        return f"{round(sec / 3600)} hours"
    return f"{round(sec / 86400)} days"


def evaluate(b, now=None):
    """Alerts for one report."""
    if not b or b.get("running"):
        return []
    now = now or time.time()
    last = b.get("last") if isinstance(b.get("last"), dict) else None
    link = "/backup.html"
    if b.get("schedule") not in MAX_AGE:             # scheduled backups are off: only a recent manual failure matters
        if last and not last.get("ok") and now - int(last.get("t") or 0) <= MANUAL_FAIL_FOR:
            err = str(last.get("error") or "no reason was recorded")[:200]
            return [{"id": "backup-failed", "severity": "critical", "kind": "backup", "title": "The last backup failed",
                     "detail": f"It failed {ago(now - int(last.get('t') or 0))} ago: {err}. No new copy was made.",
                     "link": link}]
        return []
    limit = MAX_AGE[b["schedule"]]
    if last and not last.get("ok"):
        err = str(last.get("error") or "no reason was recorded")[:200]
        t = int(last.get("t") or 0)
        return [{"id": "backup-failed", "severity": "critical", "kind": "backup", "title": "The last backup failed",
                 "detail": f"It failed {ago(now - t)} ago: {err}. Until a backup succeeds, your data is not protected by a new copy.",
                 "link": link}]
    if last and last.get("ok"):
        age = now - int(last.get("t") or 0)
        if age > limit:
            return [{"id": "backup-stale", "severity": "warning", "kind": "backup",
                     "title": f"No backup for {ago(age)}",
                     "detail": f"Backups are set to run {b['schedule']}, but the last good one is {ago(age)} old. Check that the machine is on at the scheduled hour ({int(b.get('hour', 0)):02d}:00) and that the backup destination is available.",
                     "link": link}]
        return []
    ct = b.get("config_t")
    if ct and now - ct > limit:
        return [{"id": "backup-never", "severity": "warning", "kind": "backup", "title": "Backups are on but none has run",
                 "detail": f"Backups are set to run {b['schedule']} at {int(b.get('hour', 0)):02d}:00, but no backup has been recorded. Press Back up now on the Backups page to see what is wrong.",
                 "link": link}]
    return []
