"""Performance history for the phone app: GET /api/mobile/v1/metrics/history.

The panel's sampler (metrics.py) already writes one row a minute for seven days. This module only reads it and shapes
the answer the phone needs (docs/mobile-api-v1.md, section 11):
  * ranges are fixed (1h, 6h, 24h, 7d; 30d since 7.9.45), or a window (start, end) of 10 minutes to 30 days for the
    phone's zoom, so the work and the size of the reply are bounded: at most 241 points
  * network (rx, tx: bytes a second, down and up) since 7.9.45; older apps ignore the keys they do not know
  * every timestamp is the panel's own clock (Unix seconds); the envelope's server_time says what "now" is on the panel
  * a metric the machine does not have (no temperature sensor in a VM) or could not read is null, never 0
  * min / average / max come from the raw one-minute samples, so a short spike is not averaged away
  * the reply says how much of the range was actually recorded (coverage) and whether the collector looks stuck,
    so the app can label old data as old instead of presenting it as live
Thresholds are the panel's own alert settings, returned for display only; the phone cannot change them."""
import os, time
from typing import Optional
import psutil
from fastapi import Depends, Query, Request
import alerts, metrics, store, uptime
from auth import current_user
from mobileapi import router, reply, require

RANGES = {k: metrics.RANGES[k] for k in ("1h", "6h", "24h", "7d", "30d")}   # 30d since 7.9.45 (the web since 7.9.43)
POINTS = metrics.POINTS
COLS = {"cpu": "cpu", "mem": "mem", "disk": "disk", "load": "load1", "temp": "temp", "rx": "rx", "tx": "tx", "dr": "dr", "dw": "dw"}   # dr, dw: 7.9.54
DIGITS = {"load": 2, "rx": 0, "tx": 0, "dr": 0, "dw": 0}


def _r(v, n=1):
    if v is None:
        return None
    return round(float(v)) if n == 0 else round(float(v), n)


def history(seconds, now=None, start=None):
    """Everything the performance screen needs for the last `seconds` (or, with start, from start to now), as plain data."""
    now = int(now if now is not None else time.time())
    since = now - seconds if start is None else int(start)
    seconds = now - since
    # whole minutes, rounded UP, so a range never has more than POINTS + 1 buckets (the first and last are partial)
    bucket = max(metrics.INTERVAL, -(-(seconds // POINTS) // metrics.INTERVAL) * metrics.INTERVAL)
    sel = ", ".join(f"AVG({c})" for c in COLS.values())
    with store._lock:
        rows = store._conn.execute(
            f"SELECT (ts / ?) * ? AS t, {sel}, MAX(cpu), group_concat(err) FROM metrics WHERE ts >= ? AND ts <= ? GROUP BY t ORDER BY t",  # nosec B608: column names come from the fixed COLS table; every value is bound
            (bucket, bucket, since, now)).fetchall()
        agg = ", ".join(f"MIN({c}), AVG({c}), MAX({c}), COUNT({c})" for c in COLS.values())
        s = store._conn.execute(f"SELECT COUNT(*), {agg} FROM metrics WHERE ts >= ? AND ts <= ?", (since, now)).fetchone()  # nosec B608: column names come from the fixed COLS table; every value is bound
        last = store._conn.execute(
            "SELECT ts, " + ", ".join(COLS.values()) + " FROM metrics WHERE ts <= ? ORDER BY ts DESC LIMIT 1", (now,)).fetchone()  # nosec B608: column names come from the fixed COLS table; every value is bound
        errs = store._conn.execute("SELECT COUNT(*) FROM metrics WHERE ts >= ? AND ts <= ? AND err IS NOT NULL", (since, now)).fetchone()[0]
    points = []
    for r in rows:
        p = {"t": r[0]}
        for i, k in enumerate(COLS):
            p[k] = _r(r[1 + i], DIGITS.get(k, 1))
        p["cpu_peak"] = _r(r[1 + len(COLS)])
        if r[2 + len(COLS)]:
            p["errors"] = sorted(set(r[2 + len(COLS)].split(",")))
        points.append(p)
    total, summary, available = s[0], {}, {}
    for i, k in enumerate(COLS):
        mn, av, mx, n = s[1 + 4 * i: 5 + 4 * i]
        available[k] = n > 0
        dg = DIGITS.get(k, 1)
        summary[k] = None if n == 0 else {"min": _r(mn, dg), "avg": _r(av, dg), "max": _r(mx, dg), "samples": n}
    expected = max(1, seconds // metrics.INTERVAL)
    cur = None
    if last:
        cur = {"sample_at": last[0], "age_seconds": max(0, now - last[0])}
        for i, k in enumerate(COLS):
            cur[k] = _r(last[1 + i], DIGITS.get(k, 1))
    try:
        l1, l5, l15 = os.getloadavg()
        load_avg = [round(l1, 2), round(l5, 2), round(l15, 2)]
    except (OSError, AttributeError):
        load_avg = None
    cfg = alerts.settings()
    last_ok = metrics.status["last_ok"] or (last[0] if last else None)
    return {
        "from": since, "to": now, "step_seconds": bucket, "points": points, "summary": summary, "available": available,
        "current": cur,
        "host": {"cores": psutil.cpu_count() or None, "uptime_seconds": max(0, int(time.time() - psutil.boot_time())), "load_average": load_avg},
        "thresholds": {"cpu": None, "load": None, "temp": None, "rx": None, "tx": None, "dr": None, "dw": None,
                       "mem": {"warning": cfg["mem_warn"], "critical": None},
                       "disk": {"warning": cfg["disk_warn"], "critical": cfg["disk_crit"]}},
        "coverage": {"samples": total, "expected": expected, "ratio": round(min(1.0, total / expected), 3)},
        "collector": {"interval_seconds": metrics.INTERVAL, "last_sample_at": last_ok,
                      "stale": last_ok is None or now - last_ok > 3 * metrics.INTERVAL,
                      "samples_with_errors": errs, "failures_since_start": metrics.status["failures"],
                      "last_error": metrics.status["last_error"]},
        "retention_seconds": metrics.KEEP,
    }


@router.get("/metrics/history")
def metrics_history(request: Request, user: str = Depends(current_user), range: str = Query("24h", pattern=r"^(1h|6h|24h|7d|30d)$"),
                    start: Optional[int] = None, end: Optional[int] = None):
    """The last 1 hour, 6 hours, 24 hours, 7 days or 30 days of CPU, memory, disk, load average, temperature (where the
    machine has a sensor) and network; or, with start and end, a window of 10 minutes to 30 days (the phone's zoom,
    7.9.45). Allowed for every role: it shows what the Overview graphs already show."""
    require(request, user, "view")
    if start is None and end is None:
        return reply(request, {"range": range, **history(RANGES[range])})
    t0, t1 = metrics.window(None, start, end)
    return reply(request, {"range": "window", **history(t1 - t0, now=t1, start=t0)})


PHONE_CONTAINERS = 8


@router.get("/metrics/containers")
def metrics_containers(request: Request, user: str = Depends(current_user), range: str = Query("24h", pattern=r"^(1h|6h|24h|7d|30d)$"),
                       start: Optional[int] = None, end: Optional[int] = None):
    """7.9.54: each container's CPU (% of one core) and memory (bytes) over the same range or window as /metrics/history,
    the 8 busiest; each point [t, cpu, mem] (either may be null). From the readings the Dashboard uses (ctrmetrics.py)."""
    require(request, user, "view")
    import ctrmetrics
    t0, t1 = metrics.window(range if start is None and end is None else None, start, end)
    step, cs = ctrmetrics.series_between(t0, t1, limit=PHONE_CONTAINERS)
    out = []
    for c in cs:
        pts = {}
        for t, v in c["cpu"]:
            pts.setdefault(t, [t, None, None])[1] = v
        for t, v in c["mem"]:
            pts.setdefault(t, [t, None, None])[2] = v
        out.append({"name": str(c["name"])[:80], "points": [pts[t] for t in sorted(pts)]})
    return reply(request, {"from": t0, "to": t1, "step_seconds": step, "containers": out, "engine": bool(ctrmetrics.status["engine"] or ctrmetrics.engine())})


@router.get("/metrics/monitors")
def metrics_monitors(request: Request, user: str = Depends(current_user), range: str = Query("24h", pattern=r"^(1h|6h|24h|7d|30d)$"),
                     start: Optional[int] = None, end: Optional[int] = None):
    """7.9.45: the response time of every Uptime monitor that has one (website, TCP port, ping) over the same range or
    window as /metrics/history, for the phone's Performance screen. Each point is [t, ok, ms]: ok is the share of checks
    in it that passed (0 to 1), ms their average response time (null when none passed)."""
    require(request, user, "view")
    t0, t1 = metrics.window(range if start is None and end is None else None, start, end)
    out = []
    for mid, m in sorted(uptime.monitors.items(), key=lambda kv: kv[1].get("name", "").lower()):
        if m.get("kind") not in ("http", "tcp", "ping"):
            continue
        h = uptime.history_between(mid, t0, t1)
        with uptime._lock:
            st = (uptime._state.get(mid) or {}).get("status")
        out.append({"id": mid, "name": m.get("name", ""), "kind": m["kind"], "status": "paused" if m.get("paused") else st or "waiting",
                    "points": [[p["t"], p["ok"], p["ms"]] for p in h["points"]]})
    return reply(request, {"from": t0, "to": t1, "step_seconds": max(60, int((t1 - t0) // POINTS)), "monitors": out})
