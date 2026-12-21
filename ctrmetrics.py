"""Per-container CPU and memory for the Dashboard (7.9.53).

Once a minute, one `docker stats` reading (through the Docker helper, as the Containers page does) is kept for every
running container: its CPU (% of one core, so it can pass 100 on a machine with more) and the memory it uses (bytes).
Kept 30 days, as the other readings are (metrics.KEEP). A machine without Docker or Podman is asked again only every
ten minutes, and a failing helper every five, so the sampler costs nothing where there is nothing to read.

GET /api/metrics/containers?rng= (or start and end, as /api/metrics) gives, for the busiest containers in that time,
their points averaged into the same buckets as /api/metrics: {step, start, end, containers: [{name, cpu: [[t, v]],
mem: [[t, v]]}]}. Every signed-in user may read it, like the other graphs.
"""
import re, shutil, threading, time
from typing import Optional
from fastapi import APIRouter, Depends
from auth import current_user
import metrics, store

router = APIRouter(prefix="/api/metrics/containers")

INTERVAL = 60
NO_ENGINE_WAIT, FAIL_WAIT = 600, 300
MAX_SHOWN = 12
UNITS = {"b": 1, "kb": 1e3, "kib": 1024, "mb": 1e6, "mib": 1024 ** 2, "gb": 1e9, "gib": 1024 ** 3, "tb": 1e12, "tib": 1024 ** 4}
MEM_RE = re.compile(r"\s*([\d.]+)\s*([KMGT]?i?B)\b", re.I)
status = {"last_ok": None, "failures": 0, "engine": None}

with store._lock:
    store._conn.execute("CREATE TABLE IF NOT EXISTS ctr_metrics (ts INTEGER, name TEXT, cpu REAL, mem REAL)")
    store._conn.execute("CREATE INDEX IF NOT EXISTS ctr_metrics_ts ON ctr_metrics (ts)")
    store._conn.commit()


def mem_bytes(usage):
    """'123.4MiB / 1.94GiB' -> 129394278 (the part before the slash), or None."""
    m = MEM_RE.match(str(usage or "").split("/")[0])
    if not m:
        return None
    try:
        return float(m.group(1)) * UNITS[m.group(2).lower()]
    except (ValueError, KeyError):
        return None


def engine():
    return shutil.which("docker") or shutil.which("podman")


def sample(now=None):
    """One reading of every running container: [(name, cpu, mem)]. Raises when the helper fails."""
    import containers
    d = containers._json("stats", timeout=60)
    out = []
    for cid, s in (d.get("stats") or {}).items():
        name = s.get("name") or cid[:12]
        out.append((name, s.get("cpu"), mem_bytes(s.get("mem"))))
    return out


def record(rows, now=None):
    now = int(now or time.time())
    with store._lock:
        store._conn.executemany("INSERT INTO ctr_metrics (ts, name, cpu, mem) VALUES (?,?,?,?)", [(now, n, c, m) for n, c, m in rows])
        store._conn.execute("DELETE FROM ctr_metrics WHERE ts < ?", (now - metrics.KEEP,))
        store._conn.commit()


def series_between(start, end, limit=MAX_SHOWN, focus=None):
    """The busiest containers between start and end, their readings averaged into the same buckets as metrics.series_between.
    7.9.61: focus, a container's name, is always among them (in place of the least busy) when it has readings."""
    bucket = max(INTERVAL, ((end - start) // metrics.POINTS) // INTERVAL * INTERVAL)
    with store._lock:
        top = [r[0] for r in store._conn.execute(
            "SELECT name FROM ctr_metrics WHERE ts >= ? AND ts <= ? GROUP BY name ORDER BY AVG(COALESCE(cpu, 0)) DESC, AVG(COALESCE(mem, 0)) DESC LIMIT ?",
            (int(start), int(end), limit)).fetchall()]
        if focus and focus not in top and store._conn.execute(
                "SELECT 1 FROM ctr_metrics WHERE ts >= ? AND ts <= ? AND name = ? LIMIT 1", (int(start), int(end), focus)).fetchone():
            top = top[:max(0, limit - 1)] + [focus]
        rows = store._conn.execute(
            "SELECT name, (ts / ?) * ? AS t, AVG(cpu), AVG(mem) FROM ctr_metrics WHERE ts >= ? AND ts <= ? GROUP BY name, t ORDER BY t",
            (bucket, bucket, int(start), int(end))).fetchall()
    by = {n: {"name": n, "cpu": [], "mem": []} for n in top}
    for n, t, c, m in rows:
        if n in by:
            if c is not None:
                by[n]["cpu"].append([t, round(c, 1)])
            if m is not None:
                by[n]["mem"].append([t, round(m)])
    return bucket, [by[n] for n in top]


@router.get("")
def history(rng: str = "1h", start: Optional[int] = None, end: Optional[int] = None, focus: Optional[str] = None,
            user: str = Depends(current_user)):
    t0, t1 = metrics.window(rng, start, end)
    step, cs = series_between(t0, t1, focus=(focus or "")[:63] or None)
    return {"step": step, "start": t0, "end": t1, "containers": cs, "engine": bool(status["engine"] or engine())}


def _loop():
    time.sleep(20)
    while True:
        wait = INTERVAL
        try:
            status["engine"] = engine()
            if not status["engine"]:
                wait = NO_ENGINE_WAIT
            else:
                rows = sample()
                if rows:
                    record(rows)
                status["last_ok"] = int(time.time())
        except Exception:                      # never let the sampler die; a failing helper is asked less often
            status["failures"] += 1
            wait = FAIL_WAIT
        time.sleep(wait)


def start():
    threading.Thread(target=_loop, name="ctr-metrics", daemon=True).start()
