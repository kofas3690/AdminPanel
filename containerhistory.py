"""Container resource history (7.9.23): CPU, memory and network of each container, once a minute, kept seven days, for
the graphs on a container's details page.

The container alerts already take a sample of every running container once a minute (containerhealth.py); that sample is
also written here, so there is no second `docker stats`. Rows are kept by the container's name, so a recreated container
(a new id after Recreate or an update, or a service's next start) goes on in the same graphs. Gaps are real: while a
container is stopped, or the panel is, nothing is recorded, and the graphs show a break. Network is recorded as the
container's running totals; the graphs show the rate between two samples, and a container that started again (its
totals back to zero) starts a new run instead of a negative rate."""
import re, time
from fastapi import APIRouter, Depends, HTTPException
from auth import current_user
import store

router = APIRouter(prefix="/api/containers/history")

KEEP = 7 * 86400
RANGES = {"1h": 3600, "6h": 6 * 3600, "24h": 86400, "7d": 7 * 86400}
POINTS = 240
STEP = 60
NAME_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}")
UNITS = {"b": 1, "kb": 1e3, "mb": 1e6, "gb": 1e9, "tb": 1e12, "kib": 1024, "mib": 1024 ** 2, "gib": 1024 ** 3, "tib": 1024 ** 4}

with store._lock:
    store._conn.execute("CREATE TABLE IF NOT EXISTS container_metrics (name TEXT NOT NULL, ts INTEGER NOT NULL, cpu REAL, "
                        "mem REAL, mem_limit REAL, rx REAL, tx REAL, PRIMARY KEY (name, ts))")
    store._conn.commit()


def size(text):
    """'648.9MiB' -> bytes; '' or anything odd -> None."""
    m = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*([kKMGT]?i?B)\s*", text or "")
    if not m:
        return None
    return float(m.group(1)) * UNITS.get(m.group(2).lower(), 0) if m.group(2).lower() in UNITS else None


def pair(text):
    """'648.9MiB / 7.6GiB' -> (648.9 MiB, 7.6 GiB) in bytes."""
    a, _, b = (text or "").partition("/")
    return size(a), size(b)


def record(now, containers, stats, ncpu, host_mem=0):
    """One row per running container, from the alerts' sample. Docker and Podman give the whole machine's memory as the
    limit of a container without one: that is kept as no limit."""
    rows = []
    for c in containers:
        st = stats.get(c.get("id")) or {}
        if c.get("status") != "running" or not st or not NAME_RE.fullmatch(c.get("name") or ""):
            continue
        cpu = st.get("cpu")
        mem, lim = pair(st.get("mem", ""))
        if lim and host_mem and lim >= host_mem * 0.97:
            lim = None
        rx, tx = pair(st.get("net", ""))
        rows.append((c["name"], int(now), round(cpu / ncpu, 2) if isinstance(cpu, (int, float)) else None, mem, lim, rx, tx))
    with store._lock:
        if rows:
            store._conn.executemany("INSERT OR REPLACE INTO container_metrics VALUES (?,?,?,?,?,?,?)", rows)
        store._conn.execute("DELETE FROM container_metrics WHERE ts < ?", (int(now) - KEEP,))
        store._conn.commit()


def series(name, seconds, now=None):
    now = int(now or time.time())
    with store._lock:
        raw = store._conn.execute("SELECT ts, cpu, mem, mem_limit, rx, tx FROM container_metrics WHERE name = ? AND ts >= ? ORDER BY ts",
                                  (name, now - seconds - STEP)).fetchall()
    pts, prev = [], None
    for ts, cpu, mem, lim, rx, tx in raw:             # network: the rate since the sample before, when it continues
        rrx = rtx = None
        if prev and 0 < ts - prev[0] <= 3 * STEP and rx is not None and tx is not None and prev[4] is not None and prev[5] is not None \
                and rx >= prev[4] and tx >= prev[5]:
            rrx, rtx = (rx - prev[4]) / (ts - prev[0]), (tx - prev[5]) / (ts - prev[0])
        prev = (ts, cpu, mem, lim, rx, tx)
        if ts >= now - seconds:
            pts.append((ts, cpu, mem, lim, rrx, rtx))
    bucket = max(STEP, (seconds // POINTS) // STEP * STEP)
    out, cur = [], None
    for ts, *vals in pts:                             # averages per bucket, as the Overview graphs
        t = ts // bucket * bucket
        if cur is None or cur[0] != t:
            if cur:
                out.append(cur)
            cur = [t, [[] for _ in vals]]
        for i, v in enumerate(vals):
            if v is not None:
                cur[1][i].append(v)
    if cur:
        out.append(cur)
    avg = lambda xs, n: round(sum(xs) / len(xs), n) if xs else None
    points = [{"t": t, "cpu": avg(v[0], 1), "mem": avg(v[1], 0), "rx": avg(v[3], 0), "tx": avg(v[4], 0)} for t, v in out]
    lims = [x[3] for x in pts if x[3]]
    mems = [x[2] for x in pts if x[2] is not None]
    cpus = [x[1] for x in pts if x[1] is not None]
    return {"step": bucket, "points": points, "mem_limit": lims[-1] if lims else None,
            "peak": {"cpu": max(cpus) if cpus else None, "mem": max(mems) if mems else None}}


@router.get("")
def history(name: str, rng: str = "1h", user: str = Depends(current_user)):
    if rng not in RANGES:
        raise HTTPException(400, "Invalid range")
    if not NAME_RE.fullmatch(name):
        raise HTTPException(400, "Invalid container name")
    return series(name, RANGES[rng])
