"""7.9.87: a system service that holds a large share of the memory, or keeps growing (a leak).

On one RHEL 10 server polkitd grew to 6 GB (82% of the memory) over 11 days before anyone noticed; the panel's own
"memory is 90% used" alert comes late and does not say which program it is. This looks at each system service on its
own, every 10 minutes:

  - big:      a service uses at least a quarter of the memory (and 512 MB): warning; half of it: critical.
  - growing:  over the last 24 hours (at least 12 hours of readings) it rose by 256 MB or more and at least doubled,
              rising in most readings (a leak, not a busy moment): warning, with when it would fill the memory.

A service's memory is its anonymous memory from its control group (cgroup v2, /sys/fs/cgroup/system.slice/X.service,
memory.stat "anon": what it holds itself, not the files the system caches for it). Without cgroup v2 the resident
memory of its processes is added up instead (from /proc/PID/cgroup and psutil). Containers have their own alerts
(containerhealth.py) and are left out here, as are user sessions.

The alerts are kind "service-memory" with the unit, so the Alerts page's Mute (by service name) applies, and the phone
gets the event service_memory_high, which opens that service (where it can be restarted)."""
import json, os, re, threading, time
from pathlib import Path
import psutil
from paths import DATA

CGROUP = Path(os.environ.get("ADMINPANEL_CGROUP", "/sys/fs/cgroup"))
FILE = DATA / "service-memory.json"
EVERY = 600                                   # seconds between readings
KEEP = 36 * 3600                              # readings kept
MIN_KEEP = 32 * 1024 ** 2                     # a service below this is not remembered at all (most are)
BIG_SHARE, BIG_CRIT_SHARE, BIG_MIN = 0.25, 0.50, 512 * 1024 ** 2
GROW_WINDOW, GROW_MIN_SPAN, GROW_MIN, GROW_FACTOR, GROW_STEADY = 24 * 3600, 12 * 3600, 256 * 1024 ** 2, 2.0, 0.8
UNIT_RE = re.compile(r"[A-Za-z0-9@:._\\-]{1,200}\.service")
_lock = threading.Lock()
_hist = {"loaded": False, "units": {}}        # unit -> [[t, bytes], ...]


def _anon(stat_file):
    try:
        for line in stat_file.read_text().splitlines():
            k, _, v = line.partition(" ")
            if k == "anon":
                return int(v)
    except (OSError, ValueError):
        pass
    return None


def read_cgroup():
    """{unit: bytes} from cgroup v2, or None when there is no cgroup v2 system.slice to read."""
    base = CGROUP / "system.slice"
    if not (CGROUP / "cgroup.controllers").exists() or not base.is_dir():
        return None
    out = {}
    for d in base.rglob("*.service"):         # services inside other slices of system.slice too
        if d.is_dir() and UNIT_RE.fullmatch(d.name):
            v = _anon(d / "memory.stat")
            if v is not None:
                out[d.name] = out.get(d.name, 0) + v
    return out


def _unit_of(pid):
    try:
        text = Path(f"/proc/{pid}/cgroup").read_text()
    except OSError:
        return None
    for line in text.splitlines():
        path = line.split(":", 2)[-1]
        if "/system.slice/" not in path:
            continue
        for part in reversed(path.split("/")):
            if UNIT_RE.fullmatch(part):
                return part
    return None


def read_procs():
    """{unit: bytes}: the resident memory of each service's processes, added up (without cgroup v2)."""
    out = {}
    for p in psutil.process_iter(["pid", "memory_info"]):
        try:
            mi = p.info.get("memory_info")
            u = _unit_of(p.info["pid"])
        except Exception:
            continue
        if u and mi:
            out[u] = out.get(u, 0) + mi.rss
    return out


def read():
    v = read_cgroup()
    return v if v is not None else read_procs()


def _load():
    if _hist["loaded"]:
        return
    _hist["loaded"] = True
    try:
        d = json.loads(FILE.read_text())
        if isinstance(d, dict):
            _hist["units"] = {u: [[int(t), int(b)] for t, b in pts][-400:] for u, pts in d.items()
                              if UNIT_RE.fullmatch(u) and isinstance(pts, list)}
    except (OSError, ValueError, TypeError):
        pass


def record(now=None, reading=None):
    """Takes a reading and keeps it (with what is in memory now, for the alerts)."""
    now = int(now or time.time())
    reading = read() if reading is None else reading
    with _lock:
        _load()
        units = _hist["units"]
        for u, b in reading.items():
            if b >= MIN_KEEP or u in units:
                units.setdefault(u, []).append([now, int(b)])
        for u in list(units):
            pts = [p for p in units[u] if p[0] >= now - KEEP]
            if u in reading and pts and max(b for _, b in pts) >= MIN_KEEP:
                units[u] = pts
            else:
                del units[u]              # stopped (a restart starts its history again), or small for 36 hours
        try:
            tmp = FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(units))
            tmp.replace(FILE)
        except OSError:
            pass


def size(b):
    return f"{b / 1024 ** 3:.1f} GB" if b >= 1024 ** 3 else f"{b / 1024 ** 2:.0f} MB"


def words_for(seconds):
    h = seconds / 3600
    return f"{max(1, round(h))} hour{'s' if round(h) != 1 else ''}" if h < 36 else f"{round(h / 24)} days"


def growth(pts, now):
    """(first, last, span seconds) when the readings of the last 24 hours show a steady rise worth a warning, else None."""
    pts = [p for p in pts if p[0] >= now - GROW_WINDOW]
    if len(pts) < 4 or pts[-1][0] - pts[0][0] < GROW_MIN_SPAN:
        return None
    first, last = pts[0][1], pts[-1][1]
    if last - first < GROW_MIN or last < first * GROW_FACTOR:
        return None
    ups = sum(1 for a, b in zip(pts, pts[1:]) if b[1] >= a[1])
    if ups < GROW_STEADY * (len(pts) - 1):
        return None
    return first, last, pts[-1][0] - pts[0][0]


def alerts(muted=(), now=None, total=None):
    now = int(now or time.time())
    total = total or psutil.virtual_memory().total
    with _lock:
        _load()
        units = {u: list(p) for u, p in _hist["units"].items()}
    out = []
    for u, pts in sorted(units.items()):
        if not pts or now - pts[-1][0] > 3 * EVERY:      # an old reading (the service stopped, or the reader did)
            continue
        cur = pts[-1][1]
        share = cur / total if total else 0
        base = {"kind": "service-memory", "unit": u, "muted": u in muted, "link": "/units.html#unit=" + u}
        if cur >= BIG_MIN and share >= BIG_SHARE:
            out.append({**base, "id": "svcmem:" + u, "severity": "critical" if share >= BIG_CRIT_SHARE else "warning",
                        "title": f"{u} uses {size(cur)} of memory ({share * 100:.0f}%)",
                        "detail": "One service holds a large share of the memory. If it is not meant to, restart it (it often "
                                  "frees the memory at once) and look for an update that fixes a leak."})
            continue
        g = growth(pts, now)
        if g:
            first, last, span = g
            rate = (last - first) / span
            left = max(0, (total * 0.9 - last) / rate) if rate > 0 else None
            out.append({**base, "id": "svcgrow:" + u, "severity": "warning",
                        "title": f"{u} keeps growing: {size(first)} to {size(last)} in {words_for(span)}",
                        "detail": "Its memory rises steadily, as with a leak." + (
                            f" At this rate it would hold most of the memory in about {words_for(left)}." if left else "") +
                            " Restarting it frees the memory; an update may fix the cause."})
    return out


def current(now=None):
    """[{unit, bytes, share, growing}] of the services remembered, biggest first (for the web's Services page)."""
    now = int(now or time.time())
    total = psutil.virtual_memory().total
    with _lock:
        _load()
        units = {u: list(p) for u, p in _hist["units"].items()}
    out = [{"unit": u, "bytes": p[-1][1], "share": round(p[-1][1] / total, 3), "growing": growth(p, now) is not None}
           for u, p in units.items() if p and now - p[-1][0] <= 3 * EVERY]
    return sorted(out, key=lambda x: -x["bytes"])


def history(unit, now=None):
    """{points, growing, first, last} for one service over the last 24 hours (7.9.88, the Services pages)."""
    now = int(now or time.time())
    with _lock:
        _load()
        pts = [list(p) for p in _hist["units"].get(unit, [])]
    day = [p for p in pts if p[0] >= now - GROW_WINDOW]
    g = growth(pts, now)
    return {"points": day, "growing": g is not None, "first": g[0] if g else None, "last": g[1] if g else None}


def _loop():
    time.sleep(60)
    while True:
        try:
            record()
        except Exception:
            pass                      # never let the reader die; the next look tries again
        time.sleep(EVERY)


def start():
    threading.Thread(target=_loop, name="servicemem", daemon=True).start()
