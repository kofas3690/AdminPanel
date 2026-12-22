"""7.9.68: the readings behind the Overview page's meters: each filesystem's capacity, one health score, the hottest
temperature sensor, and the bytes the disks have read and written (the page works out the speed from two readings).
Read-only, for any signed-in account, like /api/system. The health score uses the same rules as the phone app, so the
web panel and the app always show the same number."""
import threading, time
import psutil
from fastapi import APIRouter, Depends
from auth import current_user
import fsusage, metrics

router = APIRouter(prefix="/api")

MAX_DISKS = 4          # the meter has room for four; the rest are counted, and Storage lists them all
HEALTH_KEEP = 15       # seconds: the alert scan behind the score is not cheap, and the page asks every few seconds
_lock = threading.Lock()
_cache = {"t": 0.0, "v": None}


def _part(fn):
    try:
        return fn()
    except Exception:
        return None


def score(critical, warning, disk, mem, cpu, reboot, backup, alerts_known=True):
    """The health score (0 to 100) and what lowered it, biggest first. The same rules as the phone app's healthScore().
    backup is 'running', 'ok', 'failed', 'none' (never ran) or None (backups not set up / unknown)."""
    parts = []
    def take(pts, why):
        if pts > 0:
            parts.append((pts, why))
    take(min(critical * 25, 60), "1 critical alert" if critical == 1 else f"{critical} critical alerts")
    take(min(warning * 8, 24), "1 warning" if warning == 1 else f"{warning} warnings")
    if disk is not None:
        take(20 if disk >= 95 else 10 if disk >= 85 else 0, f"Disk {round(disk)}% full")
    if mem is not None:
        take(10 if mem >= 95 else 5 if mem >= 90 else 0, f"Memory {round(mem)}% used")
    if cpu is not None:
        take(5 if cpu >= 95 else 0, f"CPU {round(cpu)}% busy")
    if reboot:
        take(3, "A restart is needed")
    if backup == "failed":
        take(15, "Last backup failed")
    if backup == "none":
        take(5, "No backup yet")
    if not alerts_known:
        take(5, "Alerts could not be read")
    parts.sort(key=lambda p: -p[0])
    total = sum(p[0] for p in parts)
    s = max(0, min(100, 100 - total))
    return {"score": s, "word": "Good" if s >= 85 else "Fair" if s >= 60 else "Poor",
            "reasons": [{"why": w, "points": p} for p, w in parts]}


def _backup_state():
    import backupcheck
    b = backupcheck.brief()
    if not isinstance(b, dict):
        return None
    if b.get("running"):
        return "running"
    last = b.get("last")
    if isinstance(last, dict):
        return "ok" if last.get("ok") else "failed"
    return "none"


def health():
    now = time.time()
    with _lock:
        if _cache["v"] is not None and now - _cache["t"] < HEALTH_KEEP:
            return _cache["v"]
    import alerts, reboot
    sc = _part(alerts.scan)
    act = sc[1] if sc else []
    vm = _part(psutil.virtual_memory)
    du = _part(lambda: psutil.disk_usage("/"))
    r = _part(reboot.info) or {}
    v = score(sum(a["severity"] == "critical" for a in act), sum(a["severity"] == "warning" for a in act),
              du.percent if du else None, vm.percent if vm else None, _part(lambda: psutil.cpu_percent(interval=None)),
              bool(r.get("required")), _part(_backup_state), alerts_known=bool(sc))
    with _lock:
        _cache.update(t=now, v=v)
    return v


def disks():
    """The real filesystems with their capacity, / first, then the biggest. ([up to MAX_DISKS], how many more)."""
    out = []
    for m in _part(fsusage.mounts) or []:
        st, n = fsusage.stat(m["mount"])
        if st != "ok" or not n or not n["total"]:
            continue
        out.append({"mount": m["mount"], "device": m["device"], "used": n["used"], "total": n["used"] + n["free"], "percent": n["percent"]})
    # the same filesystem mounted twice (a bind mount) counts once
    seen, uniq = set(), []
    for d in out:
        if d["device"] in seen:
            continue
        seen.add(d["device"])
        uniq.append(d)
    uniq.sort(key=lambda d: (d["mount"] != "/", -d["total"]))
    return uniq[:MAX_DISKS], max(0, len(uniq) - MAX_DISKS)


def temperature():
    """The hottest sensor: {c, high, critical, label}, or None when the machine has no sensors (most virtual machines)."""
    fn = getattr(psutil, "sensors_temperatures", None)
    if fn is None:
        return None
    best = None
    for name, readings in (_part(fn) or {}).items():
        for t in readings:
            v = getattr(t, "current", None)
            if isinstance(v, (int, float)) and -30 <= v <= 150 and (best is None or v > best["c"]):
                ok = lambda x: float(x) if isinstance(x, (int, float)) and 0 < x <= 150 else None
                best = {"c": float(v), "high": ok(getattr(t, "high", None)), "critical": ok(getattr(t, "critical", None)),
                        "label": (getattr(t, "label", "") or name)[:40]}
    return best


@router.get("/meters")
def meters(user: str = Depends(current_user)):
    shown, more = disks()
    rd, wr = metrics._disk_bytes()
    return {"time": time.time(), "health": health(), "disks": shown, "more_disks": more,
            "temp": temperature(), "io": {"read": rd, "write": wr}}
